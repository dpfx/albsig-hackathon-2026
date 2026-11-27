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


@dataclass
class ChangeFinding:
    kind: Literal["mean_shift", "spread_increase", "rework_increase"]
    group: str
    metric: str
    severity: Severity
    params: dict[str, float | int | None] = field(default_factory=dict)
    zone: str | None = None  # torque/angle: zone between the limits (services/zones.py)


@dataclass
class Onset:
    started: date
    detected: date
    periods: int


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


def _trailing_run(
    buckets: Sequence[Any],
    direction: Callable[[Any], int],
    min_bucket_n: int,
    cases: Callable[[Any], int] = lambda bucket: bucket.stats.n,
) -> Onset | None:
    """The current run of periods that deviate in the same direction (+1/-1; 0 = normal).

    A period with fewer than `min_bucket_n` cases ends the run; at the end of the series such
    periods are skipped (no evidence either way). None if the latest period with enough cases is
    normal.
    """
    end = len(buckets) - 1
    while end >= 0 and cases(buckets[end]) < min_bucket_n:
        end -= 1
    if end < 0 or direction(buckets[end]) == 0:
        return None
    trend = direction(buckets[end])
    start = end
    while start > 0 and cases(buckets[start - 1]) >= min_bucket_n and direction(buckets[start - 1]) == trend:
        start -= 1
    return Onset(
        started=buckets[start].period_start,
        detected=buckets[end].period_start,
        periods=end - start + 1,
    )


def estimate_onset(
    buckets: Sequence[Bucket], reference: Stats, *, min_effect_sd: float = 1.0, min_bucket_n: int = 5
) -> Onset | None:
    """Since when does the mean shift last? (TASK.md V15) Periods whose mean deviates from the
    reference by at least `min_effect_sd` reference standard deviations, in the same direction."""
    if not reference.stddev or reference.mean is None:
        return None

    def direction(bucket: Bucket) -> int:
        if bucket.stats.mean is None:
            return 0
        delta_sd = (bucket.stats.mean - reference.mean) / reference.stddev
        return 1 if delta_sd >= min_effect_sd else -1 if delta_sd <= -min_effect_sd else 0

    return _trailing_run(buckets, direction, min_bucket_n)


def estimate_spread_onset(
    buckets: Sequence[Bucket], reference: Stats, *, min_ratio: float = 1.5, min_bucket_n: int = 5
) -> Onset | None:
    """Since when does the spread increase last? Periods whose standard deviation is at least
    `min_ratio` times the reference standard deviation."""
    if not reference.stddev:
        return None

    def direction(bucket: Bucket) -> int:
        stddev = bucket.stats.stddev
        return 1 if stddev is not None and stddev / reference.stddev >= min_ratio else 0

    return _trailing_run(buckets, direction, min_bucket_n)


@dataclass
class RateBucket:
    period_start: date
    events: int  # e.g. reworked cases
    n: int  # all cases


def detect_rework_increase(
    *,
    group: str,
    reference_events: int,
    reference_n: int,
    days: Sequence[RateBucket],
    z: float = 3.0,
    min_reference_n: int = 30,
    min_day_n: int = 30,
    min_day_events: int = 3,
    critical_factor: float = 3.0,
) -> tuple[ChangeFinding, Onset] | None:
    """Rising rework rate of one screw point: a p-chart (Shewhart control chart for proportions).

    A day deviates when its rate is above the upper control limit p0 + z * sqrt(p0 (1 - p0) / n)
    (p0 = reference rate, n = cases of the day) and it has at least `min_day_events` reworked
    cases, so a single case at a point without rework in August is no alarm. Days with fewer than
    `min_day_n` cases are no evidence. Like the other findings it only counts while the latest day
    still deviates. Critical from `critical_factor` times the reference rate since the onset.
    All thresholds are team assumptions (TASK.md question 13).
    """
    if reference_n < min_reference_n:
        return None
    p0 = reference_events / reference_n

    def direction(day: RateBucket) -> int:
        limit = p0 + z * math.sqrt(p0 * (1 - p0) / day.n)
        return 1 if day.events / day.n > limit and day.events >= min_day_events else 0

    onset = _trailing_run(days, direction, min_day_n, cases=lambda day: day.n)
    if onset is None:
        return None
    run = [d for d in days if onset.started <= d.period_start <= onset.detected and d.n >= min_day_n]
    events, n = sum(d.events for d in run), sum(d.n for d in run)
    rate = events / n
    factor = rate / p0 if p0 else None
    critical = factor is None or factor >= critical_factor
    return (
        ChangeFinding(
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
        ),
        onset,
    )


def estimate_level_onset(
    buckets: Sequence[Bucket],
    reference: Stats,
    zone_direction: Callable[[float], int],
    *,
    min_effect_sd: float = 1.0,
    min_bucket_n: int = 5,
) -> Onset | None:
    """Current run of days whose level deviates: the daily mean is at least `min_effect_sd`
    reference standard deviations away, or the daily median lies at least in the info zone
    (`zone_direction(median)` returns +1/-1, 0 for normal). Statistics finds real changes,
    the zones find changes that matter for the tolerance."""

    def direction(bucket: Bucket) -> int:
        stats = bucket.stats
        if stats.mean is None:
            return 0
        if reference.stddev and reference.mean is not None:
            delta_sd = (stats.mean - reference.mean) / reference.stddev
            if abs(delta_sd) >= min_effect_sd:
                return 1 if delta_sd > 0 else -1
        return zone_direction(stats.median)

    return _trailing_run(buckets, direction, min_bucket_n)
