"""Change detection against a reference (Lernleitfaden 05-07, docs/TASK.md M7/M8).

Effects are measured in multiples of the reference standard deviation (s), not in percent of
the mean: the screw points spread very differently (angle at A-FS-9 about 0.25°, torque at A-FS-9
about 12 Nm), so one percentage threshold would miss real drifts at one point and raise false
alarms at another. All thresholds are team assumptions (TASK.md open question 13) and are
parameters, so they can be changed in one place.

A finding is an observation, never a confirmed cause (TASK.md K2). Findings are structured
(`kind` + `params`); the frontend builds the German sentence (backend/CLAUDE.md).
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from app.services.timeseries import Bucket, Stats

Severity = Literal["info", "warning", "critical"]


FindingKind = Literal[
    "mean_shift", "spread_increase", "rework_increase", "program_change", "carrier_anomaly", "contradictory_ok", "ok_outside_limits"
]


@dataclass
class ChangeFinding:
    kind: FindingKind
    group: str
    metric: str
    severity: Severity
    params: dict[str, float | int | None] = field(default_factory=dict)
    zone: str | None = None  # torque/angle: zone between the limits (services/zones.py)
    # What it was compared with: "reference" (the August data of the same program) or
    # "program_start" (the first days of a program that August did not run).
    reference_kind: str = "reference"
    # Which part of the line it concerns beyond the screw point, e.g. {"fixture_carrier": "230"}.
    context: dict[str, str] = field(default_factory=dict)
    product_ids: list[str] = field(default_factory=list)  # products to check (contradictory_ok)
    groups: list[dict] = field(default_factory=list)  # conspicuous carriers/variants (services/carriers.py)


@dataclass
class Onset:
    """One episode: a run of deviating periods in the same direction."""

    started: date
    detected: date  # the latest deviating period of the episode
    periods: int  # deviating periods in the episode
    ongoing: bool = True  # the latest period with enough cases still deviates
    direction: int = 1  # +1 rising, -1 falling


def _comparable(reference: Stats, current: Stats, min_n: int) -> bool:
    return (
        reference.n >= min_n
        and current.n >= min_n
        and reference.mean is not None
        and current.mean is not None
        and bool(reference.stddev)
    )


def detect_mean_shift(
    *,
    group: str,
    metric: str,
    reference: Stats,
    current: Stats,
    min_n: int = 30,
    min_effect_sd: float = 1.0,
    critical_effect_sd: float = 2.0,
) -> ChangeFinding | None:
    if not _comparable(reference, current, min_n):
        return None
    delta = current.mean - reference.mean
    delta_sd = delta / reference.stddev
    if abs(delta_sd) < min_effect_sd:
        return None
    return ChangeFinding(
        kind="mean_shift",
        group=group,
        metric=metric,
        severity="critical" if abs(delta_sd) >= critical_effect_sd else "warning",
        params={
            "delta": delta,
            "delta_pct": delta / reference.mean * 100 if reference.mean else None,
            "delta_sd": delta_sd,
            "reference_mean": reference.mean,
            "reference_n": reference.n,
            "current_mean": current.mean,
            "current_n": current.n,
        },
    )


def detect_spread_increase(
    *,
    group: str,
    metric: str,
    reference: Stats,
    current: Stats,
    min_n: int = 30,
    min_ratio: float = 1.5,
    critical_ratio: float = 2.0,
) -> ChangeFinding | None:
    """Spread can grow while the mean stays put (Lernleitfaden 05-06)."""
    if not _comparable(reference, current, min_n) or current.stddev is None:
        return None
    ratio = current.stddev / reference.stddev
    if ratio < min_ratio:
        return None
    return ChangeFinding(
        kind="spread_increase",
        group=group,
        metric=metric,
        severity="critical" if ratio >= critical_ratio else "warning",
        params={
            "ratio": ratio,
            "reference_stddev": reference.stddev,
            "reference_n": reference.n,
            "current_stddev": current.stddev,
            "current_n": current.n,
        },
    )


def episodes(
    buckets: Sequence[Any],
    direction: Callable[[Any], int],
    min_bucket_n: int = 5,
    cases: Callable[[Any], int] = lambda bucket: bucket.stats.n,
    max_gap: int = 0,
) -> list[Onset]:
    """Every run of periods that deviate in the same direction (+1/-1; 0 = normal), oldest first.

    Up to `max_gap` normal periods inside a run do not end it (one event with a short dip stays one
    event); a period with the other direction always starts a new run. A period with fewer than
    `min_bucket_n` cases counts as normal; at the end of the series such periods are skipped (no
    evidence either way). A run is `ongoing` when the latest period with enough cases belongs to it.
    """
    found: list[Onset] = []
    current: Onset | None = None
    gap = 0
    last_evidence = None
    for bucket in buckets:
        enough = cases(bucket) >= min_bucket_n
        if enough:
            last_evidence = bucket.period_start
        trend = direction(bucket) if enough else 0
        if current is not None and trend == current.direction:
            current.detected, current.periods, gap = bucket.period_start, current.periods + 1, 0
            continue
        if current is not None and trend == 0 and gap < max_gap:
            gap += 1
            continue
        if current is not None:
            found.append(current)
            current = None
        if trend != 0:
            current, gap = Onset(bucket.period_start, bucket.period_start, 1, direction=trend), 0
    if current is not None:
        found.append(current)
    for onset in found:
        onset.ongoing = onset.detected == last_evidence
    return found


def _trailing_run(
    buckets: Sequence[Any],
    direction: Callable[[Any], int],
    min_bucket_n: int,
    cases: Callable[[Any], int] = lambda bucket: bucket.stats.n,
) -> Onset | None:
    """The current run of periods that deviate in the same direction, or None if the latest
    period with enough cases is normal (no gaps allowed: a normal day ends the run)."""
    found = episodes(buckets, direction, min_bucket_n, cases)
    return found[-1] if found and found[-1].ongoing else None


def mean_direction(reference: Stats, min_effect_sd: float = 1.0) -> Callable[[Bucket], int]:
    """+1/-1 when the period mean is at least `min_effect_sd` reference standard deviations away."""

    def direction(bucket: Bucket) -> int:
        if bucket.stats.mean is None or not reference.stddev or reference.mean is None:
            return 0
        delta_sd = (bucket.stats.mean - reference.mean) / reference.stddev
        return 1 if delta_sd >= min_effect_sd else -1 if delta_sd <= -min_effect_sd else 0

    return direction


def spread_direction(reference: Stats, min_ratio: float = 1.5) -> Callable[[Bucket], int]:
    """+1 when the period spreads at least `min_ratio` times as much as the reference."""

    def direction(bucket: Bucket) -> int:
        stddev = bucket.stats.stddev
        return 1 if reference.stddev and stddev is not None and stddev / reference.stddev >= min_ratio else 0

    return direction


def level_direction(
    reference: Stats, zone_direction: Callable[[float], int], min_effect_sd: float = 1.0
) -> Callable[[Bucket], int]:
    """Level deviates: the period mean is at least `min_effect_sd` reference standard deviations
    away, or the period median lies at least in the info zone (`zone_direction(median)` returns
    +1/-1, 0 for normal). Statistics finds real changes, the zones find changes that matter for the
    tolerance."""
    by_mean = mean_direction(reference, min_effect_sd)

    def direction(bucket: Bucket) -> int:
        if bucket.stats.mean is None:
            return 0
        return by_mean(bucket) or zone_direction(bucket.stats.median)

    return direction


def estimate_onset(
    buckets: Sequence[Bucket], reference: Stats, *, min_effect_sd: float = 1.0, min_bucket_n: int = 5
) -> Onset | None:
    """Since when does the mean shift last? (TASK.md V15) Periods whose mean deviates from the
    reference by at least `min_effect_sd` reference standard deviations, in the same direction."""
    if not reference.stddev or reference.mean is None:
        return None
    return _trailing_run(buckets, mean_direction(reference, min_effect_sd), min_bucket_n)


def estimate_spread_onset(
    buckets: Sequence[Bucket], reference: Stats, *, min_ratio: float = 1.5, min_bucket_n: int = 5
) -> Onset | None:
    """Since when does the spread increase last? Periods whose standard deviation is at least
    `min_ratio` times the reference standard deviation."""
    if not reference.stddev:
        return None
    return _trailing_run(buckets, spread_direction(reference, min_ratio), min_bucket_n)


@dataclass
class RateBucket:
    period_start: date
    events: int  # e.g. reworked cases
    n: int  # all cases


REWORK_Z = 3.0
REWORK_MIN_DAY_N = 30
REWORK_MIN_DAY_EVENTS = 3
REWORK_CRITICAL_FACTOR = 3.0


def rework_direction(p0: float, z: float = REWORK_Z, min_day_events: int = REWORK_MIN_DAY_EVENTS):
    """+1 when a day's rate is above the p-chart limit p0 + z * sqrt(p0 (1 - p0) / n) and it has at
    least `min_day_events` reworked cases (one case at a point without August rework is no alarm)."""

    def direction(day: RateBucket) -> int:
        limit = p0 + z * math.sqrt(p0 * (1 - p0) / day.n)
        return 1 if day.events / day.n > limit and day.events >= min_day_events else 0

    return direction


def _rework_finding(
    group: str, reference_events: int, reference_n: int, days: Sequence[RateBucket], onset: Onset, min_day_n: int
) -> ChangeFinding:
    """The numbers of one rework episode: rate over its days, factor against the reference."""
    p0 = reference_events / reference_n
    run = [d for d in days if onset.started <= d.period_start <= onset.detected and d.n >= min_day_n]
    events, n = sum(d.events for d in run), sum(d.n for d in run)
    rate = events / n
    factor = rate / p0 if p0 else None
    critical = factor is None or factor >= REWORK_CRITICAL_FACTOR
    return ChangeFinding(
        kind="rework_increase",
        group=group,
        metric="rework",
        severity="critical" if critical else "warning",
        params={
            "reference_rate": p0,
            "reference_events": reference_events,
            "reference_n": reference_n,
            "current_rate": rate,
            "current_events": events,
            "current_n": n,
            "factor": factor,
        },
    )


def rework_episodes(
    *,
    group: str,
    reference_events: int,
    reference_n: int,
    days: Sequence[RateBucket],
    min_reference_n: int = 30,
    min_day_n: int = REWORK_MIN_DAY_N,
    max_gap: int = 0,
) -> list[tuple[ChangeFinding, Onset]]:
    """Every episode of a rising rework rate at one screw point (p-chart per day), oldest first.
    Critical from 3 times the reference rate over the episode. Thresholds: TASK.md question 13."""
    if reference_n < min_reference_n:
        return []
    direction = rework_direction(reference_events / reference_n)
    found = episodes(days, direction, min_day_n, cases=lambda day: day.n, max_gap=max_gap)
    return [(_rework_finding(group, reference_events, reference_n, days, o, min_day_n), o) for o in found]


def detect_rework_increase(
    *,
    group: str,
    reference_events: int,
    reference_n: int,
    days: Sequence[RateBucket],
    min_reference_n: int = 30,
    min_day_n: int = REWORK_MIN_DAY_N,
) -> tuple[ChangeFinding, Onset] | None:
    """Rising rework rate of one screw point that is still going on: a p-chart (Shewhart control
    chart for proportions), see rework_direction. Days with fewer than `min_day_n` cases are no
    evidence. Only counts while the latest day still deviates."""
    found = rework_episodes(
        group=group, reference_events=reference_events, reference_n=reference_n, days=days,
        min_reference_n=min_reference_n, min_day_n=min_day_n,
    )
    return found[-1] if found and found[-1][1].ongoing else None


def estimate_level_onset(
    buckets: Sequence[Bucket],
    reference: Stats,
    zone_direction: Callable[[float], int],
    *,
    min_effect_sd: float = 1.0,
    min_bucket_n: int = 5,
) -> Onset | None:
    """Current run of days whose level deviates (see level_direction)."""
    return _trailing_run(buckets, level_direction(reference, zone_direction, min_effect_sd), min_bucket_n)
