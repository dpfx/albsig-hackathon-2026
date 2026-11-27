"""Quality KPIs for screw tasks (Schraubfälle): FTTQ, Nacharbeitsquote, finale NOK-Rate.

Definitions (docs/TASK.md "KPI-Definitionen" + "Offene Fragen" #1):
- FTTQ = Status 10 mit attempt_count == 1 / alle Schraubfälle
- Nacharbeitsquote = Status 10 mit attempt_count > 1 / alle Schraubfälle
- Finale NOK-Rate = Schraubfälle, deren letzte Status-00-Zeile selbst noch eine Fehler-Kennung
  trägt (`plc_status=N` oder `torque_status`/`angle_status=01`) / alle Schraubfälle. **Team-
  Annahme, nicht von den Organisatoren bestätigt** (docs/TASK.md, Offene Frage 1). Bewusst nicht
  an attempt_count == 2 festgemacht: dieselbe Zählung muss auch bei 3 oder 4 Versuchen gelten,
  ohne dass die CSV eine eigene NOK-Spalte oder -Zeile braucht — der Wert wird bei jedem API-
  Aufruf live aus den vorhandenen Spalten berechnet, nicht gespeichert.
All drei teilen denselben Nenner (alle betrachteten Schraubfälle); er ist undefiniert, nicht 0,
wenn es keine Fälle gibt. `final_nok_count` ist immer eine Teilmenge von `reworked_count` (ein
beim Erstversuch erfolgreicher Fall kann nicht final NOK sein).
"""

from dataclasses import dataclass


@dataclass
class QualityKpis:
    n: int
    fttq: float | None
    rework_rate: float | None
    final_nok_rate: float | None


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
