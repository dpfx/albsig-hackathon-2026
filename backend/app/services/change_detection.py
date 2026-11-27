"""Veränderungserkennung gegen eine Referenz (Lernleitfaden Abschnitt 06-07, docs/TASK.md M7/M8).

Vergleicht den aktuellen Mittelwert einer Gruppe (Schraubstelle/Variante/Werkstückträger) mit
einem historischen Referenzmittelwert (z. B. August) und markiert eine Auffälligkeit nur, wenn
sowohl Referenz als auch aktueller Zeitraum eine Mindestfallzahl haben und der Effekt eine
Mindestabweichung überschreitet ("Fehlalarme vermeiden", Lernleitfaden Abschnitt 07).

`min_n`, `min_effect_pct` und `critical_effect_pct` sind **Team-Annahmen**, nicht von den
Organisatoren vorgegeben (docs/TASK.md, Offene Frage 13) — deshalb Parameter mit Default statt
fest codiert, leicht austauschbar sobald eine verbindliche Schwelle feststeht.

Ein Treffer ist immer nur eine Auffälligkeit, keine bestätigte Ursache: "Korrelation ist ein
Hinweis, aber nicht automatisch ein Beweis für die technische Ursache" (docs/TASK.md, K2).
"""

from dataclasses import dataclass

from app.services.timeseries import Stats


@dataclass
class ChangeFinding:
    group: str
    metric: str
    reference: Stats
    current: Stats
    effect_abs: float
    effect_pct: float
    severity: str  # "warning" oder "critical" (Team-Annahme, siehe Moduldoc)


def detect_change(
    *,
    group: str,
    metric: str,
    reference: Stats,
    current: Stats,
    min_n: int = 30,
    min_effect_pct: float = 10.0,
    critical_effect_pct: float = 25.0,
) -> ChangeFinding | None:
    if reference.mean is None or reference.mean == 0:
        return None
    if reference.n < min_n or current.n < min_n:
        return None
    if current.mean is None:
        return None

    effect_abs = current.mean - reference.mean
    effect_pct = effect_abs / reference.mean * 100
    if abs(effect_pct) < min_effect_pct:
        return None

    severity = "critical" if abs(effect_pct) >= critical_effect_pct else "warning"
    return ChangeFinding(
        group=group,
        metric=metric,
        reference=reference,
        current=current,
        effect_abs=effect_abs,
        effect_pct=effect_pct,
        severity=severity,
    )


def describe_finding(finding: ChangeFinding) -> dict[str, str]:
    """Beobachtung und Interpretation getrennt, wie von M14 gefordert (DG §12).

    "Mögliche Einflussfaktoren" wird hier bewusst nicht automatisch erzeugt: die Kurve selbst
    (Eindrehen/Kopfanlage/Anziehen) liegt nicht vor, nur Endwerte. Eine erfundene Ursache wäre ein
    Verstoß gegen "Niemals Fachfakten erfinden" — das Feld bleibt frei für eine von Menschen
    eingetragene Beobachtung (z. B. ein bekannter Stammdatenwechsel wie in B13).
    """
    direction = "gestiegen" if finding.effect_abs > 0 else "gesunken"
    beobachtung = (
        f"{finding.group}: {finding.metric} im Mittel von {finding.reference.mean:g} auf "
        f"{finding.current.mean:g} {direction} ({finding.effect_pct:+.1f} %), "
        f"Referenz n={finding.reference.n}, aktuell n={finding.current.n}."
    )
    interpretation = (
        "Auffällige Abweichung von der Referenz; technische Ursache nicht bestätigt. "
        "Korrelation ist ein Hinweis, kein Beweis für eine technische Ursache."
    )
    return {"beobachtung": beobachtung, "interpretation": interpretation}
