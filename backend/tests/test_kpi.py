"""FTTQ, Nacharbeitsquote and finale NOK-Rate (docs/TASK.md "KPI-Definitionen" + Offene Frage 1).

final_nok_count = Schraubfälle, deren letzte (abschließende) Status-00-Zeile selbst noch eine
Fehler-Kennung trägt (`plc_status=N` oder `torque_status`/`angle_status=01`) — Team-Annahme,
nicht von den Organisatoren bestätigt. Bewusst nicht aus attempt_count == 2 abgeleitet: die Logik
muss für 2, 3 oder mehr Versuche gleich funktionieren, ohne dass die CSV eine eigene NOK-Spalte
oder -Zeile bräuchte.
"""

from app.services.kpi import compare_group_rates, compute_quality_kpis, final_nok_reasons, is_final_nok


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


def test_fttq_rework_and_final_nok_rate_match_august_reference():
    # docs/TASK.md "Schraubstellen"-Tabelle: 624 Nacharbeitsfälle von 29.260 = 2,13 %, FTTQ 97,87 %.
    # Finale NOK: 20 Status-00-Zeilen mit angle_status=01 (B9, A-FS-7), sonst kein Flag
    # (awk-Zählung über die ganze CSV, 27.11.) -> 20 / 29.260 = 0,07 %.
    result = compute_quality_kpis(first_time_ok_count=29260 - 624, reworked_count=624, final_nok_count=20)

    assert result.n == 29260
    assert round(result.fttq * 100, 2) == 97.87
    assert round(result.rework_rate * 100, 2) == 2.13
    assert round(result.final_nok_rate * 100, 2) == 0.07


def test_final_row_with_all_flags_ok_is_not_nok():
    assert is_final_nok(plc_status="I", torque_status="00", angle_status="00") is False


def test_final_row_with_angle_flag_is_nok():
    # B9: plc_status I, torque_status 00, angle_status 01 (Winkel unter angle_min_deg).
    assert is_final_nok(plc_status="I", torque_status="00", angle_status="01") is True


def test_final_row_with_torque_flag_is_nok():
    assert is_final_nok(plc_status="I", torque_status="01", angle_status="00") is True


def test_final_row_with_plc_nio_is_nok():
    # PLC-Legende (TASK.md Frage 4): N = NIO.
    assert is_final_nok(plc_status="N", torque_status="00", angle_status="00") is True


def test_reworked_final_row_is_ok():
    # C = Nachgearbeitet: OK nach Nacharbeit (Team-Entscheidung 27.11.); die Nacharbeit selbst
    # zählt über attempt_count.
    assert final_nok_reasons(plc_status="C", torque_status="00", angle_status="00") == []


def test_unconfirmed_plc_codes_count_as_nok():
    # V = nicht übertragen, X = nicht benutzt, M = manuell: kein OK der Steuerung -> NOK mit Grund.
    for code in ("V", "X", "M"):
        assert final_nok_reasons(plc_status=code, torque_status="00", angle_status="00") == ["plc_unconfirmed"]


def test_unknown_plc_code_counts_as_unconfirmed():
    assert final_nok_reasons(plc_status="Q", torque_status="00", angle_status="00") == ["plc_unconfirmed"]


def test_final_row_can_have_several_reasons():
    assert final_nok_reasons(plc_status="N", torque_status="01", angle_status="01") == [
        "plc_nio",
        "torque",
        "angle",
    ]


def test_quality_kpis_are_undefined_for_zero_cases():
    result = compute_quality_kpis(first_time_ok_count=0, reworked_count=0, final_nok_count=0)

    assert result.n == 0
    assert result.fttq is None
    assert result.rework_rate is None
    assert result.final_nok_rate is None


def test_group_rates_use_the_weighted_overall_rate_and_flag_small_groups():
    # Lernleitfaden Abschnitt 07 (Werkstückträger): Gesamtquote 121 / 3.510 = 3,45 %, nicht der
    # ungewichtete Mittelwert der vier Quoten. WT-04 hat nur n=10 -> zu kleine Fallzahl.
    groups = {"WT-01": (20, 1000), "WT-02": (40, 500), "WT-03": (60, 2000), "WT-04": (1, 10)}

    result = compare_group_rates(groups)

    assert result.n == 3510
    assert result.events == 121
    assert round(result.rate * 100, 2) == 3.45
    by_group = {g.group: g for g in result.groups}
    assert by_group["WT-02"].rate == 0.08
    assert by_group["WT-04"].rate == 0.1
    assert by_group["WT-04"].sufficient is False
    assert by_group["WT-02"].sufficient is True


def test_group_rate_of_an_empty_group_is_undefined():
    result = compare_group_rates({"WT-99": (0, 0)})

    assert result.rate is None
    assert result.groups[0].rate is None
