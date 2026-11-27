"""Loads screw cases and measurements from screw_results for the analysis endpoints.

The rules themselves (what counts as FTTQ, NOK or a valid measurement) live in kpi.py and
timeseries.py; this module only selects rows and hands them over, so each rule exists once.
"""

import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal

from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import ScrewResult, ZoneSetting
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
    detect_spread_increase,
    RateBucket,
    detect_rework_increase,
    estimate_level_onset,
    estimate_spread_onset,
)
from app.services.zones import (
    DEFAULT_INFO_PCT,
    DEFAULT_WARNING_PCT,
    ZoneConfig,
    default_center,
    position_pct,
    zone_of,
)
from app.services.timeseries import (
    Stats,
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


Program = tuple[float, float, float, float]  # torque_min, torque_max, angle_min, angle_max
PROGRAM_COLUMNS = (
    ScrewResult.torque_min_nm,
    ScrewResult.torque_max_nm,
    ScrewResult.angle_min_deg,
    ScrewResult.angle_max_deg,
)


@dataclass
class Measurement:
    timestamp: datetime
    value: float
    program: Program  # the limit set of the row, our stand-in for the screw program


def load_measurements_by_point(
    db: Session,
    filters: Filters,
    metric: Metric,
    *,
    batch: str | None = None,
    exclude_batch: str | None = None,
    screw_point_ids: Iterable[str] | None = None,
) -> dict[str, list[Measurement]]:
    """Valid process measurements (see is_process_measurement) per screw point, with their limits."""
    value = ScrewResult.torque_actual_nm if metric == "torque" else ScrewResult.angle_actual_deg
    query = _filtered(
        select(
            ScrewResult.screw_point_id,
            ScrewResult.production_timestamp,
            ScrewResult.status,
            ScrewResult.plc_status,
            value,
            *PROGRAM_COLUMNS,
        ),
        filters,
        batch,
        exclude_batch,
    )
    if screw_point_ids is not None:
        query = query.where(ScrewResult.screw_point_id.in_(list(screw_point_ids)))
    points: dict[str, list[Measurement]] = defaultdict(list)
    for point, timestamp, status, plc_status, measured, *program in db.execute(query):
        if is_process_measurement(status=status, plc_status=plc_status):
            points[point].append(Measurement(timestamp, measured, tuple(program)))
    return points


def reference_program(measurements: Iterable[Measurement]) -> Program | None:
    """The most common limit set: the program the reference ran with (one per point in August, B12)."""
    counts = Counter(m.program for m in measurements)
    return counts.most_common(1)[0][0] if counts else None


def split_by_program(
    measurements: Iterable[Measurement], program: Program | None
) -> tuple[list[tuple[datetime, float]], list[Measurement]]:
    """(time, value) of the measurements with `program`, and the others.

    Only the same program is compared with the reference (Lernleitfaden 05: same screw point, same
    program). Without a reference program everything counts as the same program.
    """
    same, other = [], []
    for m in measurements:
        if program is None or m.program == program:
            same.append((m.timestamp, m.value))
        else:
            other.append(m)
    return same, other


def summarize_programs(measurements: Iterable[Measurement]) -> list[dict]:
    """Per limit set: n and period, for measurements that were left out of the comparison."""
    grouped: dict[Program, list[datetime]] = defaultdict(list)
    for m in measurements:
        grouped[m.program].append(m.timestamp)
    return [
        {
            "torque_min": program[0],
            "torque_max": program[1],
            "angle_min": program[2],
            "angle_max": program[3],
            "n": len(times),
            "period_from": min(times),
            "period_to": max(times),
        }
        for program, times in sorted(grouped.items())
    ]


def zone_settings(db: Session) -> dict[tuple[str, str], ZoneSetting]:
    return {(z.screw_point_id, z.metric): z for z in db.scalars(select(ZoneSetting))}


def zone_config(
    metric: Metric, program: Program, reference_values: list[float], setting: ZoneSetting | None
) -> tuple[ZoneConfig, str]:
    """The zones of one screw point and metric: limits from its program, centre and percentages
    from the default or an own setting. Returns (config, centre source)."""
    low, high = program[:2] if metric == "torque" else program[2:]
    median = statistics.median(reference_values) if reference_values else None
    center, source = default_center(metric, low=low, high=high, reference_median=median)
    if setting is not None and setting.center is not None:
        center, source = setting.center, "custom"
    return (
        ZoneConfig(
            center=center,
            low=low,
            high=high,
            info_pct=setting.info_pct if setting else DEFAULT_INFO_PCT,
            warning_pct=setting.warning_pct if setting else DEFAULT_WARNING_PCT,
        ),
        source,
    )


SEVERITY_OF_ZONE: dict[str, str] = {"normal": "info", "info": "info", "warning": "warning", "critical": "critical"}


def _zone_params(value: float, config: ZoneConfig) -> dict:
    zone, _ = zone_of(value, config)
    return {
        "zone": zone,
        "position_pct": position_pct(value, config),
        "center": config.center,
        "limit_low": config.low,
        "limit_high": config.high,
    }


def _level_finding(point: str, metric: str, ref: Stats, run: Stats, config: ZoneConfig, min_n: int = 30):
    """Level change over the run: severity from the zone of the run median (normal/info -> info)."""
    if ref.n < min_n or run.n < min_n or ref.mean is None or run.median is None:
        return None
    delta = run.mean - ref.mean
    zone_params = _zone_params(run.median, config)
    return ChangeFinding(
        kind="mean_shift",
        group=point,
        metric=metric,
        severity=SEVERITY_OF_ZONE[zone_params["zone"]],
        params={
            "delta": delta,
            "delta_pct": delta / ref.mean * 100 if ref.mean else None,
            "delta_sd": delta / ref.stddev if ref.stddev else None,
            "reference_mean": ref.mean,
            "reference_n": ref.n,
            "current_mean": run.mean,
            "current_median": run.median,
            "current_n": run.n,
            **zone_params,
        },
    )


def find_changes(
    db: Session, filters: Filters, reference: Filters
) -> list[tuple[ChangeFinding, Onset | None]]:
    """Level and spread changes per screw point and metric, plus rising rework rates.

    Only measurements with the reference program are compared. Without a date filter the new data
    waves are searched (everything outside the reference batch). Each finding is decided on the
    current run of deviating days and its numbers describe exactly that run.
    Severity (team decision 27.11.) comes from the zones between the limits (services/zones.py):
    level = zone of the run median; spread = the worse zone of median +- 3 s (where 99.7 % of the
    values reach). Normal and info zone both give severity "info" (shown, no alarm). Critical first.
    """
    exclude = REFERENCE_BATCH if filters.date_from is None and filters.date_to is None else None
    settings = zone_settings(db)
    results: list[tuple[ChangeFinding, Onset | None]] = []
    for metric in ("torque", "angle"):
        reference_points = load_measurements_by_point(db, reference, metric, batch=REFERENCE_BATCH)
        current_points = load_measurements_by_point(db, filters, metric, exclude_batch=exclude)
        for point, measurements in current_points.items():
            program = reference_program(reference_points.get(point, [])) or reference_program(measurements)
            ref_values, _ = split_by_program(reference_points.get(point, []), program)
            current, _ = split_by_program(measurements, program)
            ref = descriptive_stats([v for _, v in ref_values])
            config, _ = zone_config(metric, program, [v for _, v in ref_values], settings.get((point, metric)))
            days = bucket_stats(current, "day")

            def run_stats(onset: Onset) -> Stats:
                return descriptive_stats([v for t, v in current if onset.started <= t.date() <= onset.detected])

            onset = estimate_level_onset(days, ref, lambda median: zone_of(median, config)[1])
            if onset:
                level = _level_finding(point, metric, ref, run_stats(onset), config)
                if level:
                    results.append((level, onset))

            onset = estimate_spread_onset(days, ref)
            if onset:
                run = run_stats(onset)
                spread = detect_spread_increase(group=point, metric=metric, reference=ref, current=run)
                if spread:
                    low, high = run.median - 3 * run.stddev, run.median + 3 * run.stddev
                    worst = max((zone_of(low, config)[0], zone_of(high, config)[0]), key=ZONE_ORDER.index)
                    spread.severity = SEVERITY_OF_ZONE[worst]
                    spread.params.update(
                        zone=worst, range_low=low, range_high=high, limit_low=config.low, limit_high=config.high
                    )
                    results.append((spread, onset))
    results.extend(find_rework_increases(db, filters, reference, exclude))
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(results, key=lambda r: (order[r[0].severity], natural_key(r[0].group), r[0].metric))


ZONE_ORDER = ["normal", "info", "warning", "critical"]


def find_rework_increases(
    db: Session, filters: Filters, reference: Filters, exclude: str | None
) -> list[tuple[ChangeFinding, Onset]]:
    """Rising rework rate per screw point against its reference rate (p-chart per day).

    The params also count the rework reasons of the cases since the onset ("reason_<code>").
    """
    reference_cases = load_cases(db, reference, batch=REFERENCE_BATCH)
    current_cases = load_cases(db, filters, exclude_batch=exclude)
    reference_by_point: dict[str, list[Case]] = defaultdict(list)
    for case in reference_cases:
        reference_by_point[case.screw_point_id].append(case)
    current_by_point: dict[str, list[Case]] = defaultdict(list)
    for case in current_cases:
        current_by_point[case.screw_point_id].append(case)

    results = []
    for point, cases in current_by_point.items():
        per_day: dict[date, list[Case]] = defaultdict(list)
        for case in cases:
            per_day[case.timestamp.date()].append(case)
        days = [
            RateBucket(period_start=day, events=sum(c.attempt_count > 1 for c in per_day[day]), n=len(per_day[day]))
            for day in sorted(per_day)
        ]
        ref = reference_by_point.get(point, [])
        found = detect_rework_increase(
            group=point,
            reference_events=sum(c.attempt_count > 1 for c in ref),
            reference_n=len(ref),
            days=days,
        )
        if found:
            finding, onset = found
            since_onset = [c for c in cases if onset.started <= c.timestamp.date() <= onset.detected]
            for reason, count in reason_counts(since_onset, "rework_reasons").items():
                finding.params[f"reason_{reason}"] = count
            results.append((finding, onset))
    return results


def other_programs(db: Session, screw_point_ids: list[str], reference: Filters) -> list[dict]:
    """Measurements in the new data whose limits differ from the reference program, per screw point."""
    result = []
    reference_points = load_measurements_by_point(
        db, reference, "torque", batch=REFERENCE_BATCH, screw_point_ids=screw_point_ids
    )
    current_points = load_measurements_by_point(
        db, Filters(), "torque", exclude_batch=REFERENCE_BATCH, screw_point_ids=screw_point_ids
    )
    for point in sorted(current_points, key=natural_key):
        program = reference_program(reference_points.get(point, []))
        _, other = split_by_program(current_points[point], program)
        result.extend({"screw_point_id": point, **entry} for entry in summarize_programs(other))
    return result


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


def filter_options(db: Session) -> dict:
    """Values for the frontend filters, from the data. n = screw cases (status-10 rows)."""
    first = ScrewResult.status == "10"

    def counted(column) -> list[dict]:
        rows = db.execute(select(column, func.count()).where(first).group_by(column)).all()
        return [{"value": value, "n": n} for value, n in sorted(rows, key=lambda r: natural_key(r[0]))]

    def period(where) -> dict | None:
        start, end = db.execute(
            select(func.min(ScrewResult.production_timestamp), func.max(ScrewResult.production_timestamp)).where(where)
        ).one()
        return {"period_from": start, "period_to": end} if start else None

    latest = (
        select(ScrewResult.screw_point_id, ScrewResult.station, ScrewResult.description)
        .where(first)
        .ext(distinct_on(ScrewResult.screw_point_id))  # latest row per screw point
        .order_by(ScrewResult.screw_point_id, ScrewResult.production_timestamp.desc())
    )
    counts = dict(db.execute(select(ScrewResult.screw_point_id, func.count()).where(first).group_by(ScrewResult.screw_point_id)).all())
    screw_points = [
        {"screw_point_id": point, "station": station, "description": description, "n": counts[point]}
        for point, station, description in db.execute(latest)
    ]
    batches = db.execute(
        select(
            ScrewResult.ingestion_batch,
            func.count(),
            func.min(ScrewResult.production_timestamp),
            func.max(ScrewResult.production_timestamp),
        )
        .where(first)
        .group_by(ScrewResult.ingestion_batch)
        .order_by(func.min(ScrewResult.production_timestamp))
    ).all()
    return {
        "screw_points": sorted(screw_points, key=lambda p: natural_key(p["screw_point_id"])),
        "stations": sorted({p["station"] for p in screw_points}, key=natural_key),
        "product_variants": counted(ScrewResult.product_variant),
        "fixture_carriers": counted(ScrewResult.fixture_carrier),
        "period": period(first),
        "reference_period": period(first & (ScrewResult.ingestion_batch == REFERENCE_BATCH)),
        "batches": [
            {"ingestion_batch": b, "n": n, "period_from": start, "period_to": end} for b, n, start, end in batches
        ],
    }


def zone_lines(config: ZoneConfig, source: str) -> dict:
    """Absolute zone lines of one config (for charts and the settings page)."""
    return {
        "center": config.center,
        "center_source": source,
        "info_pct": config.info_pct,
        "warning_pct": config.warning_pct,
        "info_low": config.line(config.info_pct, -1),
        "info_high": config.line(config.info_pct, 1),
        "warning_low": config.line(config.warning_pct, -1),
        "warning_high": config.line(config.warning_pct, 1),
        "limit_low": config.low,
        "limit_high": config.high,
    }


def all_zone_settings(db: Session) -> list[dict]:
    """Zones of every screw point and metric with limits from its reference program."""
    settings = zone_settings(db)
    result = []
    for metric in ("torque", "angle"):
        reference_points = load_measurements_by_point(db, Filters(), metric, batch=REFERENCE_BATCH)
        current_points = load_measurements_by_point(db, Filters(), metric, exclude_batch=REFERENCE_BATCH)
        for point in set(reference_points) | set(current_points):
            program = reference_program(reference_points.get(point, [])) or reference_program(current_points[point])
            values = [v for _, v in split_by_program(reference_points.get(point, []), program)[0]]
            own = settings.get((point, metric))
            config, source = zone_config(metric, program, values, own)
            default, _ = zone_config(metric, program, values, None)
            result.append(
                {
                    "screw_point_id": point,
                    "metric": metric,
                    "custom": own is not None,
                    "default_center": default.center,
                    **zone_lines(config, source),
                }
            )
    return sorted(result, key=lambda z: (natural_key(z["screw_point_id"]), z["metric"] != "torque"))
