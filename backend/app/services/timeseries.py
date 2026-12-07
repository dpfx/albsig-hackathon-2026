"""Location, spread and time series of process values (torque, angle) — Lernleitfaden 05-06.

The mean reacts more to outliers than the median; an outlier can be a real process fault and is
not removed automatically. All values are None (undefined, not 0) without data; the sample
standard deviation is also None for n < 2 (it divides by n-1).
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal

import numpy as np
import pandas as pd


@dataclass
class Stats:
    n: int
    mean: float | None
    median: float | None
    stddev: float | None


@dataclass
class Bucket:
    period_start: date
    stats: Stats


def descriptive_stats(values: Sequence[float]) -> Stats:
    """n, mean, median and sample standard deviation (numpy: fast for 100,000 values)."""
    array = np.asarray(values, dtype=float)
    n = len(array)
    if n == 0:
        return Stats(n=0, mean=None, median=None, stddev=None)
    return Stats(
        n=n,
        mean=float(array.mean()),
        median=float(np.median(array)),
        stddev=float(array.std(ddof=1)) if n >= 2 else None,
    )


def is_process_measurement(*, status: str, plc_status: str) -> bool:
    """Rows used for process statistics (team decision 27.11.).

    Only first attempts (status "10"), so every screw case counts once and first and repeat
    attempts are not mixed (Lernleitfaden 05). Only plc_status "I" (OK) is a confirmed
    measurement: "N" (NIO) rows often carry placeholders such as 999.99° (TASK.md B11), and
    V/X/M (not transmitted, not used, manual) are not confirmed values. Such cases still count as
    NOK in the rates; only their numbers stay out of mean and spread.
    """
    return status == "10" and plc_status == "I"


def process_values(rows: Iterable[Mapping[str, Any]], field: str) -> list[float]:
    return [
        row[field]
        for row in rows
        if is_process_measurement(status=row["status"], plc_status=row["plc_status"])
    ]


Granularity = Literal["day", "week"]


def period_start(timestamp: datetime, granularity: Granularity) -> date:
    """Calendar day, or the Monday of the ISO week."""
    day = timestamp.date()
    return day - timedelta(days=day.weekday()) if granularity == "week" else day


def period_starts(days: pd.Series, granularity: Granularity) -> pd.Series:
    """Like period_start for a whole column of days (datetime64, midnight)."""
    if granularity == "week":
        return days - pd.to_timedelta(days.dt.day_of_week, unit="D")
    return days


def frame_buckets(days: pd.Series, values: pd.Series, granularity: Granularity) -> list[Bucket]:
    """Stats per calendar day or ISO week for a column of values (same result as bucket_stats)."""
    if len(values) == 0:
        return []
    grouped = pd.Series(values.to_numpy(dtype=float), index=period_starts(days, granularity).to_numpy()).groupby(level=0)
    table = grouped.agg(["count", "mean", "median", "std"])
    return [
        Bucket(
            period_start=start.date(),
            stats=Stats(
                n=int(row["count"]),
                mean=float(row["mean"]),
                median=float(row["median"]),
                stddev=None if row["count"] < 2 else float(row["std"]),
            ),
        )
        for start, row in table.iterrows()
    ]


def bucket_stats(points: Iterable[tuple[datetime, float]], granularity: Granularity) -> list[Bucket]:
    """Stats per calendar day or ISO week, sorted by period."""
    grouped: dict[date, list[float]] = defaultdict(list)
    for timestamp, value in points:
        grouped[period_start(timestamp, granularity)].append(value)
    return [Bucket(period_start=start, stats=descriptive_stats(grouped[start])) for start in sorted(grouped)]
