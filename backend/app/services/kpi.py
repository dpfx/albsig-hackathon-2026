"""Quality KPIs for screw tasks (Schraubfälle): FTTQ, Nacharbeitsquote, finale NOK-Rate.

Definitions (docs/TASK.md "KPI-Definitionen" + "Offene Fragen" #1):
- FTTQ = Status 10 mit attempt_count == 1 / alle Schraubfälle
- Nacharbeitsquote = Status 10 mit attempt_count > 1 / alle Schraubfälle
- Finale NOK-Rate = Schraubfälle, deren Status-00-Zeile (finales Ergebnis) eine Fehler-Kennung
  trägt (siehe `is_final_nok`) / alle Schraubfälle. Team decision 27.11., not confirmed by the
  organisers. Independent of attempt_count, so it works for 2, 3 or more attempts; computed on
  every API call from the delivered columns, nothing extra is stored.
All three share the denominator "all considered Schraubfälle"; undefined (None), not 0, when
there are none.

FTTQ and finale NOK can overlap: in August 19 of the 20 final-NOK cases have attempt_count == 1
(A-FS-7, angle_status 01, B9). The data description counts them as first-time OK, the flag says
NOK. We keep both definitions as given and report the overlap (docs/TASK.md, Offene Frage 7).
"""

from dataclasses import dataclass


@dataclass
class QualityKpis:
    n: int
    fttq: float | None
    rework_rate: float | None
    final_nok_rate: float | None


def is_final_nok(*, plc_status: str, torque_status: str, angle_status: str) -> bool:
    """NOK rule for the final (status 00) row: any failure flag counts (team decision 27.11.)."""
    return plc_status == "N" or torque_status == "01" or angle_status == "01"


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
