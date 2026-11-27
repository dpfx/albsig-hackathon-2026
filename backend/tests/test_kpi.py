"""FTTQ, Nacharbeitsquote and finale NOK-Rate (docs/TASK.md "KPI-Definitionen" + Offene Frage 1).

final_nok_count = Schraubfälle, deren letzte (abschließende) Status-00-Zeile selbst noch eine
Fehler-Kennung trägt (`plc_status=N` oder `torque_status`/`angle_status=01`) — Team-Annahme,
nicht von den Organisatoren bestätigt. Bewusst nicht aus attempt_count == 2 abgeleitet: die Logik
muss für 2, 3 oder mehr Versuche gleich funktionieren, ohne dass die CSV eine eigene NOK-Spalte
oder -Zeile bräuchte.
"""

from app.services.kpi import compute_quality_kpis


def test_fttq_rework_and_final_nok_rate_from_lernleitfaden_mini_case_study():
    # Hackathon_Lernleitfaden_Schraubprozesse.pdf, Abschnitt 04 (W001-W004): 2 sofort OK (FTTQ),
    # 2 nachgearbeitet, davon 1 bleibt NOK. Musterlösung: FTTQ 50 %, Nacharbeitsquote 50 %,
    # finale NOK-Rate 25 %.
    result = compute_quality_kpis(first_time_ok_count=2, reworked_count=2, final_nok_count=1)

    assert result.n == 4
    assert result.fttq == 0.5
    assert result.rework_rate == 0.5
    assert result.final_nok_rate == 0.25


def test_fttq_rework_and_final_nok_rate_from_lernleitfaden_wissen_pruefen():
    # Abschnitt 09: 200 abgeschlossene Aufgaben, 190 direkt OK, 10 nachgearbeitet (8 davon OK,
    # 2 bleiben NOK). Musterlösung: FTTQ 95 %, Nacharbeitsquote 5 %, finale NOK-Rate 1 %.
    result = compute_quality_kpis(first_time_ok_count=190, reworked_count=10, final_nok_count=2)

    assert result.n == 200
    assert result.fttq == 0.95
    assert result.rework_rate == 0.05
    assert result.final_nok_rate == 0.01


def test_fttq_and_rework_rate_match_august_reference_from_task_md():
    # docs/TASK.md "Schraubstellen"-Tabelle: Gesamt 624 Nacharbeitsfälle von 29.260 = 2,13 %,
    # FTTQ 97,87 %. B7: im August ist Status 00 immer plc_status=I -> finale NOK-Rate 0 %
    # (jede Nacharbeit wurde im historischen Datensatz erfolgreich behoben, nicht 0 % als Bug).
    result = compute_quality_kpis(first_time_ok_count=29260 - 624, reworked_count=624, final_nok_count=0)

    assert result.n == 29260
    assert round(result.fttq * 100, 2) == 97.87
    assert round(result.rework_rate * 100, 2) == 2.13
    assert result.final_nok_rate == 0.0


def test_quality_kpis_are_undefined_for_zero_cases():
    result = compute_quality_kpis(first_time_ok_count=0, reworked_count=0, final_nok_count=0)

    assert result.n == 0
    assert result.fttq is None
    assert result.rework_rate is None
    assert result.final_nok_rate is None
