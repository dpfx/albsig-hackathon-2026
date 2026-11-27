"""Loads screw cases and measurements from screw_results for the analysis endpoints.

The rules themselves (what counts as FTTQ, NOK or a valid measurement) live in kpi.py and
timeseries.py; this module only selects rows and hands them over, so each rule exists once.
"""

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models import ScrewResult
from app.services.kpi import (
    GroupComparison,
    QualityKpis,
    compare_group_rates,
    compute_quality_kpis,
    is_final_nok,
)
from app.services.timeseries import Granularity, is_process_measurement, period_start

# Reference = the historical August delivery (TASK.md: "August ist die historische Referenz").
# Whether the ramp-up should be left out is open (TASK.md question 9): callers can narrow it by date.
REFERENCE_BATCH = "historical_2026_08"


@dataclass
class Filters:
    date_from: date | None = None
    date_to: date | None = None  # inclusive: the whole day counts
    screw_point_id: str | None = None
    product_variant: str | None = None
    fixture_carrier: str | None = None


@dataclass
class Case:
    """One screw case (product_id + screw_point_id) with its first attempt and final result."""

    product_id: str
    screw_point_id: str
    timestamp: datetime
    product_variant: str
    fixture_carrier: str
    station: str
    attempt_count: int
    final_nok: bool


def _filtered(query: Select, filters: Filters, batch: str | None, exclude_batch: str | None) -> Select:
    if filters.date_from:
        query = query.where(ScrewResult.production_timestamp >= filters.date_from)
    if filters.date_to:
        query = query.where(ScrewResult.production_timestamp < filters.date_to + timedelta(days=1))
    for column, value in (
        (ScrewResult.screw_point_id, filters.screw_point_id),
        (ScrewResult.product_variant, filters.product_variant),
        (ScrewResult.fixture_carrier, filters.fixture_carrier),
        (ScrewResult.ingestion_batch, batch),
    ):
        if value is not None:
            query = query.where(column == value)
    if exclude_batch is not None:
        query = query.where(ScrewResult.ingestion_batch != exclude_batch)
    return query


def load_cases(
    db: Session, filters: Filters, *, batch: str | None = None, exclude_batch: str | None = None
) -> list[Case]:
    """Completed screw cases: both the status-10 and the status-00 row exist.

    A case without its final row is an open task and is not counted (Lernleitfaden 04: rates refer
    to completed tasks).
    """
    query = _filtered(
        select(
            ScrewResult.product_id,
            ScrewResult.screw_point_id,
            ScrewResult.status,
            ScrewResult.production_timestamp,
            ScrewResult.product_variant,
            ScrewResult.fixture_carrier,
            ScrewResult.station,
            ScrewResult.attempt_count,
            ScrewResult.plc_status,
            ScrewResult.torque_status,
            ScrewResult.angle_status,
        ),
        filters,
        batch,
        exclude_batch,
    )
    first: dict[tuple[str, str], dict] = {}
    final: dict[tuple[str, str], bool] = {}
    for row in db.execute(query).mappings():
        key = (row["product_id"], row["screw_point_id"])
        if row["status"] == "10":
            first[key] = row
        else:
            final[key] = is_final_nok(
                plc_status=row["plc_status"],
                torque_status=row["torque_status"],
                angle_status=row["angle_status"],
            )
    return [
        Case(
            product_id=row["product_id"],
            screw_point_id=row["screw_point_id"],
            timestamp=row["production_timestamp"],
            product_variant=row["product_variant"],
            fixture_carrier=row["fixture_carrier"],
            station=row["station"],
            attempt_count=row["attempt_count"],
            final_nok=final[key],
        )
        for key, row in first.items()
        if key in final
    ]


def kpis_of(cases: Iterable[Case]) -> QualityKpis:
    cases = list(cases)
    return compute_quality_kpis(
        first_time_ok_count=sum(1 for c in cases if c.attempt_count == 1),
        reworked_count=sum(1 for c in cases if c.attempt_count > 1),
        final_nok_count=sum(1 for c in cases if c.final_nok),
    )


def load_measurements(
    db: Session,
    filters: Filters,
    metric: str,
    *,
    batch: str | None = None,
    exclude_batch: str | None = None,
) -> list[tuple[datetime, float]]:
    """(timestamp, value) of the valid process measurements, metric "torque" or "angle"."""
    column = ScrewResult.torque_actual_nm if metric == "torque" else ScrewResult.angle_actual_deg
    query = _filtered(
        select(ScrewResult.production_timestamp, ScrewResult.status, ScrewResult.plc_status, column),
        filters,
        batch,
        exclude_batch,
    )
    return [
        (timestamp, value)
        for timestamp, status, plc_status, value in db.execute(query)
        if is_process_measurement(status=status, plc_status=plc_status)
    ]


GroupBy = Literal["screw_point_id", "product_variant", "fixture_carrier", "station"]
RateMetric = Literal["fttq", "rework", "final_nok"]


def kpis_by_period(cases: Iterable[Case], granularity: Granularity) -> list[tuple[date, QualityKpis]]:
    grouped: dict[date, list[Case]] = defaultdict(list)
    for case in cases:
        grouped[period_start(case.timestamp, granularity)].append(case)
    return [(start, kpis_of(grouped[start])) for start in sorted(grouped)]


def _is_event(case: Case, metric: RateMetric) -> bool:
    if metric == "fttq":
        return case.attempt_count == 1
    if metric == "rework":
        return case.attempt_count > 1
    return case.final_nok


def group_rates(cases: Iterable[Case], by: GroupBy, metric: RateMetric) -> GroupComparison:
    """Rate of `metric` per group, groups in natural order (A-FS-7 before A-FS-10).

    `station` is offered as one reading of "Prozessgruppe" (TASK.md question 3 is still open).
    """
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for case in cases:
        entry = counts[getattr(case, by)]
        entry[0] += _is_event(case, metric)
        entry[1] += 1
    ordered = sorted(counts.items(), key=lambda item: _natural_key(item[0]))
    return compare_group_rates({group: (e, n) for group, (e, n) in ordered})


def _natural_key(text: str) -> list:
    """"A-FS-7" before "A-FS-10": numbers compare as numbers."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]
