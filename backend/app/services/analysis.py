"""Selects screw cases and measurements for the analysis endpoints and evaluates them.

Data comes from the in-memory tables of services/dataset.py (one load per data state), so every
analysis is vectorised pandas. The rules themselves (what counts as FTTQ, NOK or a valid
measurement) live in kpi.py and timeseries.py, so each rule exists once.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ZoneSetting
from app.services.kpi import (
    GroupComparison,
    QualityKpis,
    compare_group_rates,
    compute_quality_kpis,
)
from app.services.change_detection import (
    ChangeFinding,
    Onset,
    RateBucket,
    detect_spread_increase,
    episodes,
    level_direction,
    rework_episodes,
    spread_direction,
)
from app.services.zones import (
    DEFAULT_INFO_PCT,
    DEFAULT_WARNING_PCT,
    ZoneConfig,
    default_center,
    position_pct,
    zone_of,
)
from app.services.carriers import conspicuous_groups, group_episodes
from app.services.dataset import get_dataset, to_float
from app.services.timeseries import (
    Stats,
    Granularity,
    descriptive_stats,
    frame_buckets,
    period_starts,
    process_measurement_mask,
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


def select_rows(frame: pd.DataFrame, filters: Filters, batch: str | None = None, exclude_batch: str | None = None) -> pd.DataFrame:
    """The rows of `frame` that match the filters (date_to is inclusive: the whole day counts)."""
    mask = np.ones(len(frame), dtype=bool)
    timestamps = frame["production_timestamp"]
    if filters.date_from:
        mask &= (timestamps >= pd.Timestamp(filters.date_from)).to_numpy()
    if filters.date_to:
        mask &= (timestamps < pd.Timestamp(filters.date_to + timedelta(days=1))).to_numpy()
    for column, value in (
        ("screw_point_id", filters.screw_point_id),
        ("product_variant", filters.product_variant),
        ("fixture_carrier", filters.fixture_carrier),
        ("ingestion_batch", batch),
    ):
        if value is not None:
            mask &= (frame[column] == value).to_numpy()
    if exclude_batch is not None:
        mask &= (frame["ingestion_batch"] != exclude_batch).to_numpy()
    return frame[mask]


def load_cases(
    db: Session, filters: Filters, *, batch: str | None = None, exclude_batch: str | None = None
) -> pd.DataFrame:
    """Completed screw cases (both the status-10 and the status-00 row exist), one row each.

    A case without its final row is an open task and is not counted (Lernleitfaden 04: rates refer
    to completed tasks). Columns: the status-10 row plus final_nok_reasons, final_nok and
    rework_reasons (services/dataset.py).
    """
    return select_rows(get_dataset(db).cases, filters, batch, exclude_batch)


def reason_counts(cases: pd.DataFrame, which: Literal["final_nok_reasons", "rework_reasons"]) -> dict[str, int]:
    """Cases per reason. A case with several reasons counts once per reason."""
    counts = cases[which].explode().dropna().value_counts()
    return {str(reason): int(n) for reason, n in sorted(counts.items())}


def kpis_of(cases: pd.DataFrame) -> QualityKpis:
    attempts = cases["attempt_count"]
    return compute_quality_kpis(
        first_time_ok_count=int((attempts == 1).sum()),
        reworked_count=int((attempts > 1).sum()),
        final_nok_count=int(cases["final_nok"].sum()),
    )


Metric = Literal["torque", "angle"]
UNITS: dict[str, str] = {"torque": "Nm", "angle": "°"}


Program = tuple[float, float, float, float]  # torque_min, torque_max, angle_min, angle_max
PROGRAM_COLUMNS = ["torque_min_nm", "torque_max_nm", "angle_min_deg", "angle_max_deg"]
VALUE_COLUMN: dict[str, str] = {"torque": "torque_actual_nm", "angle": "angle_actual_deg"}


def load_measurements(
    db: Session,
    filters: Filters,
    metric: Metric,
    *,
    batch: str | None = None,
    exclude_batch: str | None = None,
    screw_point_ids: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Valid process measurements (timeseries.is_process_measurement) with their limits.
    Columns: screw_point_id, production_timestamp, day, value, the 4 limits."""
    first = get_dataset(db).first
    frame = select_rows(first[process_measurement_mask(first)], filters, batch, exclude_batch)
    if screw_point_ids is not None:
        frame = frame[frame["screw_point_id"].isin(list(screw_point_ids)).to_numpy()]
    frame = frame[["screw_point_id", "production_timestamp", "day", VALUE_COLUMN[metric], *PROGRAM_COLUMNS]]
    return frame.rename(columns={VALUE_COLUMN[metric]: "value"})


def by_point(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Split a frame per screw point (only points that occur)."""
    return {str(point): part for point, part in frame.groupby("screw_point_id", observed=True)}


def reference_program(measurements: pd.DataFrame) -> Program | None:
    """The most common limit set: the program the reference ran with (one per point in August, B12)."""
    if measurements.empty:
        return None
    counts = measurements.groupby(PROGRAM_COLUMNS).size()
    return tuple(float(x) for x in counts.idxmax())


def program_mask(measurements: pd.DataFrame, program: Program | None) -> np.ndarray:
    if program is None:
        return np.ones(len(measurements), dtype=bool)
    mask = np.ones(len(measurements), dtype=bool)
    for column, limit in zip(PROGRAM_COLUMNS, program, strict=True):
        mask &= (measurements[column] == limit).to_numpy()
    return mask


def split_by_program(measurements: pd.DataFrame, program: Program | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The measurements with `program`, and the others.

    Only the same program is compared with the reference (Lernleitfaden 05: same screw point, same
    program). Without a reference program everything counts as the same program.
    """
    mask = program_mask(measurements, program)
    return measurements[mask], measurements[~mask]


def summarize_programs(measurements: pd.DataFrame) -> list[dict]:
    """Per limit set: n and period, for measurements that were left out of the comparison."""
    if measurements.empty:
        return []
    table = measurements.groupby(PROGRAM_COLUMNS)["production_timestamp"].agg(["size", "min", "max"])
    return [
        {
            "torque_min": float(program[0]),
            "torque_max": float(program[1]),
            "angle_min": float(program[2]),
            "angle_max": float(program[3]),
            "n": int(row["size"]),
            "period_from": row["min"].to_pydatetime(),
            "period_to": row["max"].to_pydatetime(),
        }
        for program, row in table.iterrows()
    ]


def zone_settings(db: Session) -> dict[tuple[str, str], ZoneSetting]:
    return {(z.screw_point_id, z.metric): z for z in db.scalars(select(ZoneSetting))}


def zone_config(
    metric: Metric, program: Program, reference_values, setting: ZoneSetting | None
) -> tuple[ZoneConfig, str]:
    """The zones of one screw point and metric: limits from its program, centre and percentages
    from the default or an own setting. Returns (config, centre source)."""
    low, high = program[:2] if metric == "torque" else program[2:]
    median = float(np.median(reference_values)) if len(reference_values) else None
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
    return {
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
    zone, _ = zone_of(run.median, config)
    return ChangeFinding(
        kind="mean_shift",
        group=point,
        metric=metric,
        severity=SEVERITY_OF_ZONE[zone],
        zone=zone,
        params={
            "delta": delta,
            "delta_pct": delta / ref.mean * 100 if ref.mean else None,
            "delta_sd": delta / ref.stddev if ref.stddev else None,
            "reference_mean": ref.mean,
            "reference_n": ref.n,
            "current_mean": run.mean,
            "current_median": run.median,
            "current_n": run.n,
            **_zone_params(run.median, config),
        },
    )


MAX_GAP_DAYS = 2  # normal days inside an episode that do not end it (one event stays one event)


def find_changes(
    db: Session, filters: Filters, reference: Filters
) -> list[tuple[ChangeFinding, Onset]]:
    """Level and spread changes per screw point and metric, plus rising rework rates.

    Only measurements with the reference program are compared. Without a date filter the new data
    waves are searched (everything outside the reference batch). Every episode of deviating days
    in that period is a finding (onset.ongoing: still going on at the latest day); its numbers
    describe exactly that episode. Ongoing findings come first.
    Severity (team decision 27.11.) comes from the zones between the limits (services/zones.py):
    level = zone of the run median; spread = the worse zone of median +- 3 s (where 99.7 % of the
    values reach). Normal and info zone both give severity "info" (shown, no alarm). Critical first.
    """
    exclude = REFERENCE_BATCH if filters.date_from is None and filters.date_to is None else None
    settings = zone_settings(db)
    results: list[tuple[ChangeFinding, Onset]] = []
    for metric in ("torque", "angle"):
        reference_points = by_point(load_measurements(db, reference, metric, batch=REFERENCE_BATCH))
        current_points = by_point(load_measurements(db, filters, metric, exclude_batch=exclude))
        for point, measurements in current_points.items():
            reference_all = reference_points.get(point, measurements.iloc[0:0])
            last_day = measurements["day"].max().date()
            for program, part in measurements.groupby(PROGRAM_COLUMNS):
                program = tuple(float(x) for x in program)
                august = split_by_program(reference_all, program)[0]
                if len(august) >= MIN_REFERENCE_N:
                    ref_values, current, reference_kind = august["value"].to_numpy(), part, "reference"
                else:
                    start, current = split_start_reference(part)
                    if start is None:
                        continue  # too few measurements of this program to know its normal state
                    ref_values, reference_kind = start["value"].to_numpy(), "program_start"
                config, _ = zone_config(metric, program, ref_values, settings.get((point, metric)))
                for finding, onset in _measurement_findings(point, metric, ref_values, current, config):
                    finding.reference_kind = reference_kind
                    onset.ongoing = onset.ongoing and onset.detected >= last_day  # a replaced program is over
                    results.append((finding, onset))
    results.extend(find_program_changes(db, filters, reference, exclude))
    results.extend(find_rework_increases(db, filters, reference, exclude))
    results.extend(find_carrier_anomalies(db, filters, exclude))
    results.extend(find_contradictory_oks(db, filters, exclude))
    results.extend(find_ok_outside_limits(db, filters, exclude))
    results = [(finding, onset) for finding, onset in results if worth_reporting(finding, onset)]
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(
        results,
        key=lambda r: (not r[1].ongoing, order[r[0].severity], natural_key(r[0].group), r[0].metric, r[1].started),
    )


MIN_REFERENCE_N = 30  # a reference needs at least this many measurements (TASK.md question 13)
START_REFERENCE_DAYS = 7  # start reference of a new program: its first 7 production days ...


def split_start_reference(measurements: pd.DataFrame) -> tuple[pd.DataFrame | None, pd.DataFrame]:
    """(start reference, rest) of a program that the reference period did not have.

    Start reference = the first START_REFERENCE_DAYS production days of the program, extended
    until it holds MIN_REFERENCE_N measurements (team decision 07.12.). None if there are not
    enough measurements yet; then the program is not monitored.
    """
    if len(measurements) < MIN_REFERENCE_N:
        return None, measurements.iloc[0:0]
    ordered = measurements.sort_values("production_timestamp")
    days = ordered["day"].drop_duplicates()
    end = max(days.iloc[min(START_REFERENCE_DAYS, len(days)) - 1], ordered["day"].iloc[MIN_REFERENCE_N - 1])
    inside = (ordered["day"] <= end).to_numpy()
    return ordered[inside], ordered[~inside]


@dataclass
class ProgramSegment:
    """Days in a row on which one program ran most: its limits, zones and reference."""

    period_from: date
    period_to: date
    program: Program
    reference: Stats
    reference_kind: str  # "reference" (August, same program) or "program_start"
    zones: ZoneConfig
    zone_source: str


def program_segments(
    measurements: pd.DataFrame, reference_measurements: pd.DataFrame, metric: Metric, setting: ZoneSetting | None
) -> tuple[pd.DataFrame, list[ProgramSegment]]:
    """(measurements of the program that ran most each day, segments of days with the same program).

    So the chart of a screw point continues after a program change (A-FS-7/8 on 06./07.10.) with
    the new limits and the new program's own reference, while a program that only runs on a few
    products beside the main one (station 120) does not interrupt the line.
    """
    if measurements.empty:
        return measurements, []
    counts = measurements.groupby(["day", *PROGRAM_COLUMNS], observed=True).size().reset_index(name="count")
    main = counts.sort_values(["day", "count"], ascending=[True, False]).drop_duplicates("day")
    shown = measurements.merge(main[["day", *PROGRAM_COLUMNS]], on=["day", *PROGRAM_COLUMNS])

    segments: list[ProgramSegment] = []
    programs = [tuple(float(x) for x in row) for row in main[PROGRAM_COLUMNS].itertuples(index=False)]
    days = [d.date() for d in main["day"]]
    start = 0
    for i in range(1, len(days) + 1):
        if i < len(days) and programs[i] == programs[start]:
            continue
        program = programs[start]
        august = split_by_program(reference_measurements, program)[0]
        if len(august) >= MIN_REFERENCE_N:
            values, kind = august["value"].to_numpy(), "reference"
        else:
            all_of_program = split_by_program(measurements, program)[0]
            start_reference, _ = split_start_reference(all_of_program)
            values = (start_reference if start_reference is not None else all_of_program)["value"].to_numpy()
            kind = "program_start"
        config, source = zone_config(metric, program, values, setting)
        segments.append(
            ProgramSegment(days[start], days[i - 1], program, descriptive_stats(values), kind, config, source)
        )
        start = i
    return shown, segments


def _measurement_findings(
    point: str, metric: str, ref_values: np.ndarray, current: pd.DataFrame, config: ZoneConfig
) -> list[tuple[ChangeFinding, Onset]]:
    """Level and spread episodes of one screw point, metric and program against its reference."""
    results = []
    ref = descriptive_stats(ref_values)
    days = frame_buckets(current["day"], current["value"], "day")
    current_days = current["day"].dt.date
    values = current["value"].to_numpy()

    def run_stats(onset: Onset) -> Stats:
        inside = ((current_days >= onset.started) & (current_days <= onset.detected)).to_numpy()
        return descriptive_stats(values[inside])

    # A zone only counts when it is worse than the reference's own zone: a program that always
    # runs off-centre (station 120: 120 Nm in 110-145 Nm = info zone) has not changed.
    reference_zone = ZONE_ORDER.index(zone_of(ref.median, config)[0]) if ref.median is not None else 0

    def zone_direction(median: float) -> int:
        zone, direction = zone_of(median, config)
        return direction if ZONE_ORDER.index(zone) > reference_zone else 0

    for onset in episodes(days, level_direction(ref, zone_direction), max_gap=MAX_GAP_DAYS):
        level = _level_finding(point, metric, ref, run_stats(onset), config)
        if level:
            results.append((level, onset))

    for onset in episodes(days, spread_direction(ref), max_gap=MAX_GAP_DAYS):
        run = run_stats(onset)
        spread = detect_spread_increase(group=point, metric=metric, reference=ref, current=run)
        if spread:
            low, high = run.median - 3 * run.stddev, run.median + 3 * run.stddev
            worst = max((zone_of(low, config)[0], zone_of(high, config)[0]), key=ZONE_ORDER.index)
            spread.severity, spread.zone = SEVERITY_OF_ZONE[worst], worst
            spread.params.update(range_low=low, range_high=high, limit_low=config.low, limit_high=config.high)
            results.append((spread, onset))
    return results


def find_program_changes(
    db: Session, filters: Filters, reference: Filters, exclude: str | None
) -> list[tuple[ChangeFinding, Onset]]:
    """New limit sets (our stand-in for the screw program) per screw point: an event, not a fault.

    Per program that the reference did not run, with at least MIN_REFERENCE_N first attempts:
    from its first to its latest day. `replaces` = 1 when the reference program (almost) no longer
    runs after the change (A-FS-7/8 in October), 0 when both run side by side (e.g. limits that
    belong to certain variants, station 120). Severity info: shown, no alarm.
    """
    first = get_dataset(db).first
    current = by_point(select_rows(first, filters, exclude_batch=exclude))
    references = by_point(select_rows(first, reference, batch=REFERENCE_BATCH))
    results = []
    for point, rows in current.items():
        reference_rows = references.get(point)
        old = reference_program(reference_rows) if reference_rows is not None else None
        if old is None:
            continue
        last_day = rows["day"].max()
        for program, part in rows.groupby(PROGRAM_COLUMNS):
            program = tuple(float(x) for x in program)
            if program == old or len(part) < MIN_REFERENCE_N:
                continue
            started = part["day"].min()
            after = rows[(rows["day"] >= started).to_numpy()]
            old_share = program_mask(after, old).mean()
            finding = ChangeFinding(
                kind="program_change",
                group=point,
                metric="program",
                severity="info",
                params={
                    **dict(zip(("torque_min", "torque_max", "angle_min", "angle_max"), program, strict=True)),
                    **dict(zip(("previous_torque_min", "previous_torque_max", "previous_angle_min", "previous_angle_max"), old, strict=True)),
                    "n": len(part),
                    "share": len(part) / len(after),
                    "replaces": int(old_share < 0.05),
                },
            )
            onset = Onset(
                started=started.date(),
                detected=part["day"].max().date(),
                periods=int(part["day"].nunique()),
                ongoing=bool(part["day"].max() == last_day),
            )
            results.append((finding, onset))
    return results


def worth_reporting(finding: ChangeFinding, onset: Onset) -> bool:
    """Ongoing findings always count (a critical one alarms on day 1). A past episode of a single
    day is a spike that is already over, not an event (real data: one-day rework spikes at A-FS-8).
    A contradictory OK or an OK outside the limits counts once: every such product is worth a look."""
    return finding.kind in ("contradictory_ok", "ok_outside_limits") or onset.ongoing or onset.periods >= 2


ZONE_ORDER = ["normal", "info", "warning", "critical"]


def find_rework_increases(
    db: Session, filters: Filters, reference: Filters, exclude: str | None
) -> list[tuple[ChangeFinding, Onset]]:
    """Episodes of a rising rework rate per screw point against its reference rate (p-chart per day).

    The params also count the rework reasons of the cases since the onset ("reason_<code>").
    """
    reference_cases = load_cases(db, reference, batch=REFERENCE_BATCH)
    current_cases = load_cases(db, filters, exclude_batch=exclude)
    reference_by_point = by_point(reference_cases)

    results = []
    for point, cases in by_point(current_cases).items():
        reworked = cases["attempt_count"] > 1
        per_day = reworked.groupby(cases["day"].to_numpy()).agg(["sum", "size"])
        days = [
            RateBucket(period_start=day.date(), events=int(row["sum"]), n=int(row["size"]))
            for day, row in per_day.iterrows()
        ]
        ref = reference_by_point.get(point)
        for finding, onset in rework_episodes(
            group=point,
            reference_events=int((ref["attempt_count"] > 1).sum()) if ref is not None else 0,
            reference_n=len(ref) if ref is not None else 0,
            days=days,
            max_gap=MAX_GAP_DAYS,
        ):
            case_days = cases["day"].dt.date
            since_onset = cases[((case_days >= onset.started) & (case_days <= onset.detected)).to_numpy()]
            for reason, count in reason_counts(since_onset, "rework_reasons").items():
                finding.params[f"reason_{reason}"] = count
            finding.groups = conspicuous_groups(since_onset)
            results.append((finding, onset))
    return results


def find_carrier_anomalies(db: Session, filters: Filters, exclude: str | None) -> list[tuple[ChangeFinding, Onset]]:
    """Carriers with clearly more reworked cases than the other carriers of the same days
    (services/carriers.py). The params also count the rework reasons ("reason_<code>")."""
    results = []
    for finding, onset, reworked in group_episodes(load_cases(db, filters, exclude_batch=exclude)):
        for reason, count in reason_counts(reworked, "rework_reasons").items():
            finding.params[f"reason_{reason}"] = count
        results.append((finding, onset))
    return results


def find_contradictory_oks(db: Session, filters: Filters, exclude: str | None) -> list[tuple[ChangeFinding, Onset]]:
    """Final results the controller passed ("I") although torque AND angle flag say NOK (01), per
    screw point over the whole period (real data from 21.09.: 0 Nm / 0 deg, never in August).

    They already count as final NOK (the values contradict the OK); the finding says where, how
    often, when and which products, so they can be checked. Severity info: shown, no alarm.
    Ongoing: the latest one is at most MAX_GAP_DAYS before the latest day of the screw point.
    """
    rows = select_rows(get_dataset(db).rows, filters, exclude_batch=exclude)
    final = rows[(rows["status"] == "00").to_numpy()]
    contradicts = (
        (final["plc_status"] == "I") & (final["torque_status"] == "01") & (final["angle_status"] == "01")
    ).to_numpy()
    results = []
    for point, events in final[contradicts].groupby("screw_point_id", observed=True):
        if events.empty:
            continue
        point_final = final[(final["screw_point_id"] == point).to_numpy()]
        days = events["day"].dt.date
        zero = (events["torque_actual_nm"] == 0) & (events["angle_actual_deg"] == 0)
        last_day = point_final["day"].max().date()
        finding = ChangeFinding(
            kind="contradictory_ok",
            group=str(point),
            metric="measurement",
            severity="info",
            params={"events": len(events), "n": len(point_final), "zero_values": int(zero.sum())},
            product_ids=sorted(events["product_id"].unique().tolist()),
        )
        onset = Onset(
            started=days.min(),
            detected=days.max(),
            periods=int(days.nunique()),
            ongoing=bool((last_day - days.max()).days <= MAX_GAP_DAYS),
        )
        results.append((finding, onset))
    return results


LIMIT_COLUMNS = {"torque": ("torque_actual_nm", "torque_min_nm", "torque_max_nm", "torque_status"),
                 "angle": ("angle_actual_deg", "angle_min_deg", "angle_max_deg", "angle_status")}


def find_ok_outside_limits(db: Session, filters: Filters, exclude: str | None) -> list[tuple[ChangeFinding, Onset]]:
    """OK rows (plc "I", flag of the metric "00") whose value lies outside the row's own limits, per
    screw point and metric, first attempts and final results (real data: A-FS-23 24.11., 155.97 Nm
    at 85-115 Nm, flagged OK). The flag contradicts the value; a value with flag 01 is no finding,
    there the flag was right. Severity info; params: events (screw cases), n (screw cases of the
    point), the most extreme value with its limits; product_ids to check.
    """
    rows = select_rows(get_dataset(db).rows, filters, exclude_batch=exclude)
    results = []
    for metric, (value, low, high, flag) in LIMIT_COLUMNS.items():
        ok = (rows["plc_status"] == "I") & (rows[flag] == "00")
        hit = (ok & ((rows[value] < rows[low]) | (rows[value] > rows[high]))).to_numpy()
        for point, events in rows[hit].groupby("screw_point_id", observed=True):
            if events.empty:
                continue
            point_final = rows[((rows["screw_point_id"] == point) & (rows["status"] == "00")).to_numpy()]
            width = events[high] - events[low]
            excess = ((events[value] - events[high]).clip(lower=0) + (events[low] - events[value]).clip(lower=0)) / width
            worst = events.loc[excess.idxmax()]
            days = events["day"].dt.date
            last_day = point_final["day"].max().date()
            finding = ChangeFinding(
                kind="ok_outside_limits",
                group=str(point),
                metric=metric,
                severity="info",
                params={
                    "events": int(events["product_id"].nunique()),
                    "n": len(point_final),
                    "value": float(worst[value]),
                    "min": float(worst[low]),
                    "max": float(worst[high]),
                },
                product_ids=sorted(events["product_id"].unique().tolist()),
            )
            onset = Onset(
                started=days.min(),
                detected=days.max(),
                periods=int(days.nunique()),
                ongoing=bool((last_day - days.max()).days <= MAX_GAP_DAYS),
            )
            results.append((finding, onset))
    return results


def other_programs(db: Session, screw_point_ids: list[str], reference: Filters) -> list[dict]:
    """Measurements in the new data whose limits differ from the reference program, per screw point."""
    result = []
    reference_points = by_point(
        load_measurements(db, reference, "torque", batch=REFERENCE_BATCH, screw_point_ids=screw_point_ids)
    )
    current_points = by_point(
        load_measurements(db, Filters(), "torque", exclude_batch=REFERENCE_BATCH, screw_point_ids=screw_point_ids)
    )
    for point in sorted(current_points, key=natural_key):
        reference_all = reference_points.get(point)
        program = reference_program(reference_all) if reference_all is not None else None
        _, other = split_by_program(current_points[point], program)
        result.extend({"screw_point_id": point, **entry} for entry in summarize_programs(other))
    return result


GroupBy = Literal["screw_point_id", "product_variant", "fixture_carrier", "station"]
RateMetric = Literal["fttq", "rework", "final_nok"]


def kpis_by_period(cases: pd.DataFrame, granularity: Granularity) -> list[tuple[date, QualityKpis]]:
    starts = period_starts(cases["day"], granularity).to_numpy()
    return [(start.date(), kpis_of(part)) for start, part in cases.groupby(starts)]


def _events(cases: pd.DataFrame, metric: RateMetric) -> pd.Series:
    if metric == "fttq":
        return cases["attempt_count"] == 1
    if metric == "rework":
        return cases["attempt_count"] > 1
    return cases["final_nok"]


def group_rates(cases: pd.DataFrame, by: GroupBy, metric: RateMetric) -> GroupComparison:
    """Rate of `metric` per group, groups in natural order (A-FS-7 before A-FS-10).

    `station` is offered as one reading of "Prozessgruppe" (TASK.md question 3 is still open).
    """
    table = _events(cases, metric).groupby(cases[by].astype(str).to_numpy()).agg(["sum", "size"])
    ordered = sorted(table.iterrows(), key=lambda item: natural_key(item[0]))
    return compare_group_rates({group: (int(row["sum"]), int(row["size"])) for group, row in ordered})


def natural_key(text: str) -> list:
    """"A-FS-7" before "A-FS-10": numbers compare as numbers."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def filter_options(db: Session) -> dict:
    """Values for the frontend filters, from the data. n = screw cases (status-10 rows)."""
    first = get_dataset(db).first

    def counted(column: str) -> list[dict]:
        counts = first[column].astype(str).value_counts()
        return [{"value": value, "n": int(n)} for value, n in sorted(counts.items(), key=lambda r: natural_key(r[0]))]

    def period(frame: pd.DataFrame) -> dict | None:
        if frame.empty:
            return None
        times = frame["production_timestamp"]
        return {"period_from": times.min().to_pydatetime(), "period_to": times.max().to_pydatetime()}

    latest = first.sort_values("production_timestamp").groupby("screw_point_id", observed=True).tail(1)
    counts = first["screw_point_id"].astype(str).value_counts()
    screw_points = [
        {"screw_point_id": str(p), "station": str(st), "description": str(desc), "n": int(counts[str(p)])}
        for p, st, desc in latest[["screw_point_id", "station", "description"]].itertuples(index=False)
    ]
    batches = (
        first.groupby("ingestion_batch", observed=True)["production_timestamp"].agg(["size", "min", "max"]).sort_values("min")
    )
    return {
        "screw_points": sorted(screw_points, key=lambda p: natural_key(p["screw_point_id"])),
        "stations": sorted({p["station"] for p in screw_points}, key=natural_key),
        "product_variants": counted("product_variant"),
        "fixture_carriers": counted("fixture_carrier"),
        "period": period(first),
        "reference_period": period(first[(first["ingestion_batch"] == REFERENCE_BATCH).to_numpy()]),
        "batches": [
            {"ingestion_batch": str(b), "n": int(r["size"]), "period_from": r["min"].to_pydatetime(), "period_to": r["max"].to_pydatetime()}
            for b, r in batches.iterrows()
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
        reference_points = by_point(load_measurements(db, Filters(), metric, batch=REFERENCE_BATCH))
        current_points = by_point(load_measurements(db, Filters(), metric, exclude_batch=REFERENCE_BATCH))
        for point in set(reference_points) | set(current_points):
            reference_all = reference_points.get(point)
            program = (reference_program(reference_all) if reference_all is not None else None) or reference_program(
                current_points[point]
            )
            values = split_by_program(reference_all, program)[0]["value"].to_numpy() if reference_all is not None else []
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
