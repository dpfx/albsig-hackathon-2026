"""Carriers (Werkstückträger) with clearly more NIO first attempts than all other carriers.

Why: a damaged or dirty carrier hits one screw point on every product it carries, while all other
carriers stay normal (real data: carrier 230 at A-FS-13, 08.-14.09., 33 % against 1.3 %). A
problem of the station (e.g. the rework wave at station 120) hits all carriers alike; comparing a
carrier with the OTHER carriers of the SAME days removes it.

Rule (team decision 07.12., TASK.md question 13):
- per screw point, carrier and day: reworked cases (= NIO first attempt) and all cases;
- a sliding window of WINDOW_DAYS calendar days: carrier against all other carriers in the window;
- exact binomial test: how likely are at least k of n cases if the carrier were as good as the
  others? A window is conspicuous when this is below ALPHA (about 40,000 windows are tested, so
  1e-6 keeps chance findings near zero), with at least MIN_EVENTS cases and at least MIN_FACTOR
  times the rate of the others;
- conspicuous windows in a row are one episode, from the first to the last NIO case of the carrier
  inside them. Severity: critical from CRITICAL_FACTOR times the rate of the others, else warning.

A finding is a hint where to look (the carrier), not a confirmed cause.
"""

import math

import pandas as pd

from app.services.change_detection import ChangeFinding, Onset

WINDOW_DAYS = 7
ALPHA = 1e-6
MIN_EVENTS = 4
MIN_FACTOR = 3.0
CRITICAL_FACTOR = 10.0

# Conspicuous groups over a whole period (rework finding, alarm detail): same test, other fields.
GROUP_FIELDS = ("fixture_carrier", "product_variant")
GROUP_FACTOR = 2.0  # real data: carrier 230 in the rework wave at station 120 = 2.1 times the rest
MAX_GROUPS = 5


def binomial_tail(k: int, n: int, p: float) -> float:
    """P(X >= k) for X ~ Binomial(n, p), summed in log space (no overflow for n in the thousands)."""
    if k <= 0:
        return 1.0
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    log_p, log_q = math.log(p), math.log1p(-p)
    terms = [
        math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * log_p + (n - j) * log_q
        for j in range(k, n + 1)
    ]
    top = max(terms)
    return min(1.0, math.exp(top) * sum(math.exp(t - top) for t in terms))


def conspicuous_groups(cases: pd.DataFrame, fields: tuple[str, ...] = GROUP_FIELDS) -> list[dict]:
    """Carriers or variants with clearly more reworked cases than all other cases of `cases` (one
    period, the screw points of a finding or alarm): exact binomial test, p < ALPHA, at least
    MIN_EVENTS reworked cases and GROUP_FACTOR times the rate of the others. Most significant first.
    A hint where to look, not a cause."""
    reworked = (cases["attempt_count"] > 1).to_numpy()
    total_events, total = int(reworked.sum()), len(cases)
    found = []
    for field in fields:
        per_value = pd.DataFrame({"events": reworked, "value": cases[field].astype(str).to_numpy()})
        for value, row in per_value.groupby("value")["events"].agg(["sum", "size"]).iterrows():
            events, n = int(row["sum"]), int(row["size"])
            others_events, others_n = total_events - events, total - n
            if events < MIN_EVENTS or others_n == 0:
                continue
            others_rate = others_events / others_n
            if events / n < GROUP_FACTOR * others_rate:
                continue
            p_value = binomial_tail(events, n, _null_rate(others_events, others_n))
            if p_value < ALPHA:
                found.append((p_value, {
                    "field": field,
                    "value": str(value),
                    "events": events,
                    "n": n,
                    "rate": events / n,
                    "others_events": others_events,
                    "others_n": others_n,
                    "others_rate": others_rate,
                }))
    return [group for _, group in sorted(found, key=lambda item: item[0])[:MAX_GROUPS]]


def _daily(cases: pd.DataFrame, column: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per calendar day (rows) and group (columns): reworked cases and all cases."""
    reworked = (cases["attempt_count"] > 1).astype(int).to_numpy()
    keys = pd.MultiIndex.from_arrays([cases["day"].to_numpy(), cases[column].astype(str).to_numpy()])
    per_day = pd.DataFrame({"events": reworked, "n": 1}, index=keys).groupby(level=[0, 1]).sum()
    days = pd.date_range(cases["day"].min(), cases["day"].max(), freq="D")
    events = per_day["events"].unstack(fill_value=0).reindex(days, fill_value=0)
    n = per_day["n"].unstack(fill_value=0).reindex(days, fill_value=0)
    return events, n


def _null_rate(k_other: float, n_other: float) -> float:
    """Rate of the other carriers; without any NIO there, half a case keeps the test meaningful."""
    return max(k_other / n_other, 0.5 / n_other) if n_other > 0 else 0.5


def group_episodes(cases: pd.DataFrame, column: str = "fixture_carrier") -> list[tuple[ChangeFinding, Onset, pd.DataFrame]]:
    """Episodes per screw point and group (carrier) with clearly more NIO first attempts than the
    other groups of the same days. Returns (finding, onset, the group's reworked cases of the
    episode) so the caller can add the reasons."""
    results = []
    cases = cases[["screw_point_id", "day", column, "attempt_count", "rework_reasons"]]  # less to copy per point
    for point, point_cases in cases.groupby("screw_point_id", observed=True):
        if point_cases.empty:
            continue
        events_day, n_day = _daily(point_cases, column)
        # Sliding windows: row = last day of the window, column = carrier.
        k = events_day.rolling(WINDOW_DAYS, min_periods=1).sum()
        n = n_day.rolling(WINDOW_DAYS, min_periods=1).sum()
        k_other = k.rsub(k.sum(axis=1), axis=0)  # all other carriers of the same window
        n_other = n.rsub(n.sum(axis=1), axis=0)
        rate = k / n.where(n > 0)
        rate_other = (k_other / n_other.where(n_other > 0)).fillna(0)
        # Cheap pre-selection for all carriers at once; the exact test only for these candidates.
        candidates = (k >= MIN_EVENTS) & (rate >= MIN_FACTOR * rate_other)
        if not candidates.to_numpy().any():
            continue
        p_values = pd.DataFrame(1.0, index=k.index, columns=k.columns)
        for day, group in candidates.stack().loc[lambda c: c].index:
            p_values.loc[day, group] = binomial_tail(
                int(k.loc[day, group]), int(n.loc[day, group]), _null_rate(k_other.loc[day, group], n_other.loc[day, group])
            )
        flagged = p_values < ALPHA
        for group in flagged.columns[flagged.any().to_numpy()]:
            for run in _runs(flagged[group]):
                results.append(_episode(point, point_cases, column, group, run, events_day, n_day, p_values[group]))
    return results


def _episode(point, point_cases, column, group, run, events_day, n_day, p_values) -> tuple[ChangeFinding, Onset, pd.DataFrame]:
    """One run of conspicuous windows: from the first to the last NIO case of the carrier inside
    them; its numbers (carrier and others) count exactly these days."""
    window_start = run[0] - pd.Timedelta(days=WINDOW_DAYS - 1)
    days = events_day.index
    inside = (days >= window_start) & (days <= run[-1])
    event_days = days[inside & (events_day[group] > 0).to_numpy()]
    started, detected = event_days.min(), event_days.max()
    span = (days >= started) & (days <= detected)
    events, total = int(events_day.loc[span, group].sum()), int(n_day.loc[span, group].sum())
    others_events = int(events_day.loc[span].to_numpy().sum()) - events
    others_n = int(n_day.loc[span].to_numpy().sum()) - total
    rate = events / total
    others_rate = others_events / others_n if others_n else None
    factor = rate / others_rate if others_rate else None
    finding = ChangeFinding(
        kind="carrier_anomaly",
        group=str(point),
        metric="rework",
        severity="critical" if factor is None or factor >= CRITICAL_FACTOR else "warning",
        params={
            "events": events,
            "n": total,
            "rate": rate,
            "others_events": others_events,
            "others_n": others_n,
            "others_rate": others_rate,
            "factor": factor,
            "p_value": float(p_values.loc[run].min()),
            "window_days": WINDOW_DAYS,
        },
        context={column: str(group)},
    )
    onset = Onset(
        started=started.date(),
        detected=detected.date(),
        periods=int(len(event_days)),
        ongoing=bool(run[-1] == days[-1]),
    )
    case_days = point_cases["day"].to_numpy()
    reworked = point_cases[
        (point_cases[column].astype(str) == group).to_numpy()
        & (case_days >= started.to_datetime64())
        & (case_days <= detected.to_datetime64())
        & (point_cases["attempt_count"] > 1).to_numpy()
    ]
    return finding, onset, reworked


def _runs(flagged: pd.Series) -> list[list[pd.Timestamp]]:
    """Consecutive True days as lists of days."""
    runs, current = [], []
    for day, value in flagged.items():
        if value:
            current.append(day)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs

