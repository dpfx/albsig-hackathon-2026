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
    REASON_COLUMNS,
    attempt_reasons,
    compute_quality_kpis,
    rework_reasons,
)
from app.services.change_detection import (
    ChangeFinding,
    Onset,
    detect_mean_shift,
    detect_spread_increase,
    estimate_onset,
)
from app.services.timeseries import (
    Granularity,
    bucket_stats,
    descriptive_stats,
    is_process_measurement,
    period_start,
)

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


def reference_filters(filters: Filters, reference_from: date | None, reference_to: date | None) -> Filters:
    """The reference keeps the content filters (same screw point, variant, carrier) but not the time."""
    return Filters(
        reference_from,
        reference_to,
        filters.screw_point_id,
        filters.product_variant,
        filters.fixture_carrier,
    )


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
    final_nok_reasons: list[str]  # empty = final result OK
    rework_reasons: list[str]  # why the first attempt failed; empty if not reworked

    @property
    def final_nok(self) -> bool:
        return bool(self.final_nok_reasons)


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
            *(getattr(ScrewResult, column) for column in REASON_COLUMNS),
        ),
        filters,
        batch,
        exclude_batch,
    )
    first: dict[tuple[str, str], dict] = {}
    final: dict[tuple[str, str], list[str]] = {}
    for row in db.execute(query).mappings():
        key = (row["product_id"], row["screw_point_id"])
        if row["status"] == "10":
            first[key] = row
        else:
            final[key] = attempt_reasons(row)
    return [
        Case(
            product_id=row["product_id"],
            screw_point_id=row["screw_point_id"],
            timestamp=row["production_timestamp"],
            product_variant=row["product_variant"],
            fixture_carrier=row["fixture_carrier"],
            station=row["station"],
            attempt_count=row["attempt_count"],
            final_nok_reasons=final[key],
            rework_reasons=rework_reasons(row) if row["attempt_count"] > 1 else [],
        )
        for key, row in first.items()
        if key in final
    ]


def reason_counts(cases: Iterable[Case], which: Literal["final_nok_reasons", "rework_reasons"]) -> dict[str, int]:
    """Cases per reason. A case with several reasons counts once per reason."""
    counts: dict[str, int] = defaultdict(int)
    for case in cases:
        for reason in getattr(case, which):
            counts[reason] += 1
    return dict(sorted(counts.items()))


def kpis_of(cases: Iterable[Case]) -> QualityKpis:
    cases = list(cases)
    return compute_quality_kpis(
        first_time_ok_count=sum(1 for c in cases if c.attempt_count == 1),
        reworked_count=sum(1 for c in cases if c.attempt_count > 1),
        final_nok_count=sum(1 for c in cases if c.final_nok),
    )


Metric = Literal["torque", "angle"]
UNITS: dict[str, str] = {"torque": "Nm", "angle": "°"}


def _value_columns(metric: Metric):
    if metric == "torque":
        return ScrewResult.torque_actual_nm, ScrewResult.torque_min_nm, ScrewResult.torque_max_nm
    return ScrewResult.angle_actual_deg, ScrewResult.angle_min_deg, ScrewResult.angle_max_deg


def load_measurements_by_point(
    db: Session,
    filters: Filters,
    metric: Metric,
    *,
    batch: str | None = None,
    exclude_batch: str | None = None,
) -> dict[str, list[tuple[datetime, float]]]:
    """Valid process measurements (see is_process_measurement) per screw point, as (time, value)."""
    value, _, _ = _value_columns(metric)
    query = _filtered(
        select(
            ScrewResult.screw_point_id,
            ScrewResult.production_timestamp,
            ScrewResult.status,
            ScrewResult.plc_status,
            value,
        ),
        filters,
        batch,
        exclude_batch,
    )
    points: dict[str, list[tuple[datetime, float]]] = defaultdict(list)
    for point, timestamp, status, plc_status, measured in db.execute(query):
        if is_process_measurement(status=status, plc_status=plc_status):
            points[point].append((timestamp, measured))
    return points


def load_limits(db: Session, screw_point_id: str, metric: Metric) -> tuple[float, float] | None:
    """Technical min/max of a screw point (constant per screw point in August, B12); latest row wins."""
    _, low, high = _value_columns(metric)
    row = db.execute(
        select(low, high)
        .where(ScrewResult.screw_point_id == screw_point_id)
        .order_by(ScrewResult.production_timestamp.desc())
        .limit(1)
    ).first()
    return (row[0], row[1]) if row else None


def find_changes(
    db: Session, filters: Filters, reference: Filters
) -> list[tuple[ChangeFinding, Onset | None]]:
    """Mean shifts and spread increases per screw point and metric against the reference.

    Without a date filter the current period is everything outside the reference batch, i.e. the
    new data waves. The onset is estimated from daily means (mean shifts only). Critical first.
    """
    exclude = REFERENCE_BATCH if filters.date_from is None and filters.date_to is None else None
    results: list[tuple[ChangeFinding, Onset | None]] = []
    for metric in ("torque", "angle"):
        reference_points = load_measurements_by_point(db, reference, metric, batch=REFERENCE_BATCH)
        current_points = load_measurements_by_point(db, filters, metric, exclude_batch=exclude)
        for point, measurements in current_points.items():
            ref = descriptive_stats([v for _, v in reference_points.get(point, [])])
            cur = descriptive_stats([v for _, v in measurements])
            shift = detect_mean_shift(group=point, metric=metric, reference=ref, current=cur)
            if shift:
                results.append((shift, estimate_onset(bucket_stats(measurements, "day"), ref)))
            spread = detect_spread_increase(group=point, metric=metric, reference=ref, current=cur)
            if spread:
                results.append((spread, None))
    order = {"critical": 0, "warning": 1}
    return sorted(results, key=lambda r: (order[r[0].severity], natural_key(r[0].group), r[0].metric))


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
    ordered = sorted(counts.items(), key=lambda item: natural_key(item[0]))
    return compare_group_rates({group: (e, n) for group, (e, n) in ordered})


def natural_key(text: str) -> list:
    """"A-FS-7" before "A-FS-10": numbers compare as numbers."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]
