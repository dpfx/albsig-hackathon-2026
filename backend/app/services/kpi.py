"""Quality KPIs for screw tasks (Schraubfälle): FTTQ, Nacharbeitsquote, finale NOK-Rate.

Definitions (docs/TASK.md "KPI-Definitionen" + "Offene Fragen" #1):
- FTTQ = Status 10 mit attempt_count == 1 / alle Schraubfälle
- Nacharbeitsquote = Status 10 mit attempt_count > 1 / alle Schraubfälle
- Finale NOK-Rate = Schraubfälle, deren Status-00-Zeile (finales Ergebnis) eine Fehler-Kennung
  trägt (siehe `attempt_reasons`) / alle Schraubfälle. Team decision 27.11., not confirmed by the
  organisers. Independent of attempt_count, so it works for 2, 3 or more attempts; computed on
  every API call from the delivered columns, nothing extra is stored.
All three share the denominator "all considered Schraubfälle"; undefined (None), not 0, when
there are none.

FTTQ and finale NOK can overlap: in August 19 of the 20 final-NOK cases have attempt_count == 1
(A-FS-7, angle_status 01, B9). The data description counts them as first-time OK, the flag says
NOK. We keep both definitions as given and report the overlap (docs/TASK.md, Offene Frage 7).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass
class QualityKpis:
    n: int
    fttq: float | None
    rework_rate: float | None
    final_nok_rate: float | None


# PLC legend (TASK.md question 4): C = Nachgearbeitet, I = OK, M = Manuell, N = NIO,
# V = Nicht übertragen, X = Nicht benutzt.
PLC_OK = {"I", "C"}  # C: OK after rework (team decision 27.11.); the rework counts via attempt_count


ANGLE_PLACEHOLDER = 999.99  # no measured angle (TASK.md B11)

# Columns a status row needs for attempt_reasons (all of them are in screw_results).
REASON_COLUMNS = (
    "plc_status",
    "torque_status",
    "angle_status",
    "torque_actual_nm",
    "torque_min_nm",
    "torque_max_nm",
    "angle_actual_deg",
    "angle_min_deg",
    "angle_max_deg",
)


def _direction(value: float, low: float, high: float, prefix: str) -> str:
    if value < low:
        return f"{prefix}_low"
    if value > high:
        return f"{prefix}_high"
    return f"{prefix}_flag"  # the flag says NOK although the value is inside the limits (B10)


def attempt_reasons(row: Mapping[str, Any]) -> list[str]:
    """Why a status row is not OK; empty list = OK (team decision 27.11.).

    Whether the row is NOK comes from the delivered status only (PLC code and the two flags);
    the values only say in which direction it failed. We never turn a delivered OK into NOK
    (Lernleitfaden 03). Reasons, a row can have several:
    - plc_nio: PLC N (NIO); plc_unconfirmed: no OK from the PLC (V, X, M or unknown code)
    - torque_low / torque_high / torque_flag: torque_status 01 with the value below, above or
      inside the limits
    - angle_no_value (placeholder 999.99°) / angle_low / angle_high / angle_flag: same for the angle
    """
    reasons = []
    if row["plc_status"] == "N":
        reasons.append("plc_nio")
    elif row["plc_status"] not in PLC_OK:
        reasons.append("plc_unconfirmed")
    if row["torque_status"] == "01":
        reasons.append(_direction(row["torque_actual_nm"], row["torque_min_nm"], row["torque_max_nm"], "torque"))
    if row["angle_status"] == "01":
        if row["angle_actual_deg"] == ANGLE_PLACEHOLDER:
            reasons.append("angle_no_value")
        else:
            reasons.append(_direction(row["angle_actual_deg"], row["angle_min_deg"], row["angle_max_deg"], "angle"))
    return reasons


def is_final_nok(final_row: Mapping[str, Any]) -> bool:
    return bool(attempt_reasons(final_row))


def rework_reasons(first_row: Mapping[str, Any]) -> list[str]:
    """Why a reworked case needed another attempt, read from its first attempt (status 10).

    "unexplained" when the first attempt carries no NOK sign at all (B8).
    """
    return attempt_reasons(first_row) or ["unexplained"]


def compute_quality_kpis(
    *, first_time_ok_count: int, reworked_count: int, final_nok_count: int
) -> QualityKpis:
    n = first_time_ok_count + reworked_count
    if n == 0:
        return QualityKpis(n=0, fttq=None, rework_rate=None, final_nok_rate=None)
    return QualityKpis(
        n=n,
        fttq=first_time_ok_count / n,
        rework_rate=reworked_count / n,
        final_nok_rate=final_nok_count / n,
    )


@dataclass
class GroupRate:
    group: str
    events: int
    n: int
    rate: float | None
    sufficient: bool  # n >= min_n: enough cases to compare (team assumption, TASK.md question 13)


@dataclass
class GroupComparison:
    events: int
    n: int
    rate: float | None  # weighted: all events / all cases, not the mean of the group rates
    groups: list[GroupRate]


def compare_group_rates(groups: dict[str, tuple[int, int]], *, min_n: int = 30) -> GroupComparison:
    """Compare groups (screw point, variant, carrier, ...) by rate with n (Lernleitfaden 07).

    `groups` maps a group name to (events, n), e.g. reworked cases and all cases.
    """
    rows = [
        GroupRate(group=g, events=e, n=n, rate=e / n if n else None, sufficient=n >= min_n)
        for g, (e, n) in groups.items()
    ]
    events = sum(r.events for r in rows)
    n = sum(r.n for r in rows)
    return GroupComparison(events=events, n=n, rate=events / n if n else None, groups=rows)
