"""Veränderungserkennung gegen eine Referenz (Lernleitfaden Abschnitt 06-07, docs/TASK.md M7/M8).

Schwellen (min_n, min_effect_pct, critical_effect_pct) sind Team-Annahmen: der Lernleitfaden und
docs/TASK.md (Offene Frage 13) legen bewusst keine Werte fest. Deshalb Parameter mit Default,
nicht hartkodiert, und hier klar als Annahme markiert statt als Vorgabe behandelt.
"""

import pytest

from app.services.change_detection import describe_finding, detect_change
from app.services.timeseries import Stats


def test_detect_change_flags_the_lernleitfaden_alarm_example():
    # Lernleitfaden Abschnitt 07 "Welche Evidenz begründet einen Alarm?": Referenz Mittelwert 45°
    # n=2.000, aktuell Mittelwert 60° n=200, Effekt +15° / +33,3 %.
    reference = Stats(n=2000, mean=45, median=45, stddev=1.0)
    current = Stats(n=200, mean=60, median=60, stddev=1.0)

    finding = detect_change(group="A17", metric="angle", reference=reference, current=current)

    assert finding is not None
    assert finding.effect_abs == 15
    assert finding.effect_pct == pytest.approx(33.33, abs=0.01)
    assert finding.severity == "critical"


def test_detect_change_suppresses_alarm_for_too_small_a_sample():
    # docs/TASK.md / Lernleitfaden Abschnitt 07 "Gruppenvergleich": WT-04 hat nur n=10 -
    # zu wenig Fallzahl für eine belastbare Aussage, selbst bei großem Effekt.
    reference = Stats(n=2000, mean=45, median=45, stddev=1.0)
    current = Stats(n=10, mean=60, median=60, stddev=1.0)

    finding = detect_change(group="A17", metric="angle", reference=reference, current=current)

    assert finding is None


def test_detect_change_suppresses_alarm_for_a_negligible_effect():
    reference = Stats(n=500, mean=100, median=100, stddev=2.0)
    current = Stats(n=500, mean=102, median=102, stddev=2.0)

    finding = detect_change(group="A-FS-9", metric="torque", reference=reference, current=current)

    assert finding is None


def test_detect_change_uses_warning_below_the_critical_threshold():
    reference = Stats(n=1000, mean=50, median=50, stddev=2.0)
    current = Stats(n=1000, mean=56, median=56, stddev=2.0)

    finding = detect_change(group="A-FS-13", metric="torque", reference=reference, current=current)

    assert finding is not None
    assert finding.effect_pct == pytest.approx(12.0, abs=0.01)
    assert finding.severity == "warning"


def test_detect_change_needs_a_defined_reference_mean():
    reference = Stats(n=0, mean=None, median=None, stddev=None)
    current = Stats(n=200, mean=60, median=60, stddev=1.0)

    finding = detect_change(group="A17", metric="angle", reference=reference, current=current)

    assert finding is None


def test_describe_finding_separates_observation_from_interpretation():
    reference = Stats(n=2000, mean=45, median=45, stddev=1.0)
    current = Stats(n=200, mean=60, median=60, stddev=1.0)
    finding = detect_change(group="A17", metric="angle", reference=reference, current=current)

    description = describe_finding(finding)

    assert "A17" in description["beobachtung"]
    assert "45" in description["beobachtung"]
    assert "60" in description["beobachtung"]
    assert "n=2000" in description["beobachtung"]
    assert "n=200" in description["beobachtung"]
    assert "nicht bestätigt" in description["interpretation"]
