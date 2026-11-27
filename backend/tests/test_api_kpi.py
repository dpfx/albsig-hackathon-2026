"""GET /api/kpi: FTTQ, Nacharbeitsquote, finale NOK-Rate with n, period and reference."""

from datetime import datetime

from tests.analysis_data import add_case


def add_lernleitfaden_cases(db, **kwargs):
    # Lernleitfaden Abschnitt 04 (W001-W004): 2 sofort OK, 2 nachgearbeitet, 1 davon bleibt NOK.
    add_case(db, product_id="W001", timestamp=datetime(2026, 8, 3, 10), **kwargs)
    add_case(db, product_id="W002", timestamp=datetime(2026, 8, 4, 10), attempt_count=2, **kwargs)
    add_case(
        db,
        product_id="W003",
        timestamp=datetime(2026, 8, 5, 10),
        attempt_count=2,
        final_flags=("I", "01", "00"),
        **kwargs,
    )
    add_case(db, product_id="W004", timestamp=datetime(2026, 8, 6, 10), **kwargs)


def test_kpi_of_the_lernleitfaden_example(client, db):
    add_lernleitfaden_cases(db)

    current = client.get("/api/kpi").json()["current"]

    assert current == {
        "n": 4,
        "fttq": 0.5,
        "rework_rate": 0.5,
        "final_nok_rate": 0.25,
        # W003: torque_status 01 bei 12 Nm innerhalb 10,2-13,8 Nm -> Flag ohne Richtung (B10).
        "final_nok_reasons": {"torque_flag": 1},
        # W002/W003: Erstversuch mit beiden Flags 01, Werte innerhalb der Grenzen.
        "rework_reasons": {"angle_flag": 2, "torque_flag": 2},
        "period_from": "2026-08-03T10:00:00",
        "period_to": "2026-08-06T10:00:00",
    }


def test_kpi_filters_by_screw_point(client, db):
    add_lernleitfaden_cases(db)
    add_case(db, product_id="W001", timestamp=datetime(2026, 8, 3, 10), screw_point_id="A-FS-9", attempt_count=2)

    current = client.get("/api/kpi", params={"screw_point_id": "A-FS-9"}).json()["current"]

    assert current["n"] == 1
    assert current["rework_rate"] == 1.0


def test_kpi_compares_a_new_period_with_the_august_reference(client, db):
    add_lernleitfaden_cases(db)
    add_case(db, product_id="S001", timestamp=datetime(2026, 9, 1, 8), batch="wave_1")
    add_case(db, product_id="S002", timestamp=datetime(2026, 9, 2, 8), batch="wave_1", attempt_count=2)

    body = client.get("/api/kpi", params={"date_from": "2026-09-01"}).json()

    assert body["current"]["n"] == 2
    assert body["current"]["fttq"] == 0.5
    assert body["reference"]["n"] == 4
    assert body["reference"]["fttq"] == 0.5
    assert body["reference"]["period_to"] == "2026-08-06T10:00:00"


def test_kpi_date_to_includes_the_whole_day(client, db):
    add_lernleitfaden_cases(db)

    current = client.get("/api/kpi", params={"date_to": "2026-08-04"}).json()["current"]

    assert current["n"] == 2


def test_reference_can_start_later_to_leave_out_the_ramp_up(client, db):
    add_lernleitfaden_cases(db)

    reference = client.get("/api/kpi", params={"reference_from": "2026-08-05"}).json()["reference"]

    assert reference["n"] == 2
    assert reference["final_nok_rate"] == 0.5


def test_kpi_of_an_empty_selection_is_undefined(client, db):
    current = client.get("/api/kpi").json()["current"]

    assert current == {
        "n": 0,
        "fttq": None,
        "rework_rate": None,
        "final_nok_rate": None,
        "final_nok_reasons": {},
        "rework_reasons": {},
        "period_from": None,
        "period_to": None,
    }


def test_kpi_timeseries_per_day(client, db):
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), attempt_count=2)
    add_case(db, product_id="P3", timestamp=datetime(2026, 8, 4, 8))

    body = client.get("/api/kpi/timeseries", params={"granularity": "day"}).json()

    assert [(p["period_start"], p["n"], p["rework_rate"]) for p in body] == [
        ("2026-08-03", 2, 0.5),
        ("2026-08-04", 1, 0.0),
    ]


def test_kpi_timeseries_per_iso_week(client, db):
    # 03.08.2026 Montag KW 32, 09.08. Sonntag KW 32, 10.08. Montag KW 33.
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8))
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 9, 23), attempt_count=2)
    add_case(db, product_id="P3", timestamp=datetime(2026, 8, 10, 6))

    body = client.get("/api/kpi/timeseries", params={"granularity": "week"}).json()

    assert [(p["period_start"], p["n"]) for p in body] == [("2026-08-03", 2), ("2026-08-10", 1)]


def test_kpi_timeseries_rejects_an_unknown_granularity(client, db):
    assert client.get("/api/kpi/timeseries", params={"granularity": "hour"}).status_code == 422


def test_group_comparison_by_carrier_uses_rates_with_n(client, db):
    for i in range(30):
        add_case(db, product_id=f"A{i}", timestamp=datetime(2026, 8, 3, 8), carrier="201", attempt_count=2 if i < 3 else 1)
    add_case(db, product_id="B1", timestamp=datetime(2026, 8, 3, 8), carrier="202", attempt_count=2)

    body = client.get("/api/kpi/groups", params={"by": "fixture_carrier", "metric": "rework"}).json()

    assert (body["events"], body["n"]) == (4, 31)
    assert body["rate"] == 4 / 31
    assert body["groups"] == [
        {"group": "201", "events": 3, "n": 30, "rate": 0.1, "sufficient": True},
        {"group": "202", "events": 1, "n": 1, "rate": 1.0, "sufficient": False},
    ]


def test_group_comparison_by_screw_point_for_final_nok(client, db):
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id="A-FS-7", final_flags=("I", "00", "01"))
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id="A-FS-8")

    body = client.get("/api/kpi/groups", params={"by": "screw_point_id", "metric": "final_nok"}).json()

    assert [(g["group"], g["events"]) for g in body["groups"]] == [("A-FS-7", 1), ("A-FS-8", 0)]


def test_groups_are_sorted_in_natural_order(client, db):
    for point in ("A-FS-10", "A-FS-7", "A-FS-9"):
        add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id=point)

    body = client.get("/api/kpi/groups", params={"by": "screw_point_id", "metric": "rework"}).json()

    assert [g["group"] for g in body["groups"]] == ["A-FS-7", "A-FS-9", "A-FS-10"]


def test_kpi_breaks_final_nok_down_by_reason_and_direction(client, db):
    # Grenzen im Helfer: 10,2-13,8 Nm, 10-200°. Ein Fall kann mehrere Gründe haben.
    add_case(
        db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), attempt_count=2,
        final_flags=("N", "01", "01"), torque=0.2, angle=999.99,
    )
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), final_flags=("I", "00", "01"), angle=8.5)
    add_case(db, product_id="P3", timestamp=datetime(2026, 8, 3, 10), final_flags=("V", "00", "00"))
    add_case(db, product_id="P4", timestamp=datetime(2026, 8, 3, 11), final_flags=("C", "00", "00"), attempt_count=2)

    current = client.get("/api/kpi").json()["current"]

    assert current["final_nok_rate"] == 0.75
    assert current["final_nok_reasons"] == {
        "angle_low": 1,
        "angle_no_value": 1,
        "plc_nio": 1,
        "plc_unconfirmed": 1,
        "torque_low": 1,
    }


def test_kpi_explains_why_reworked_cases_failed_their_first_attempt(client, db):
    # Typisch Station 120 im August: NIO, Drehmoment weit unter min, Winkel-Platzhalter.
    add_case(
        db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), attempt_count=2,
        first_plc_status="N", first_torque=0.2, first_angle=999.99,
    )
    # A-FS-8-Muster: Winkel zu hoch.
    add_case(
        db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), attempt_count=2,
        first_flags=("00", "01"), first_angle=250.0,
    )
    # B8: Nacharbeit, aber der Erstversuch trägt keine Kennung.
    add_case(
        db, product_id="P3", timestamp=datetime(2026, 8, 3, 10), attempt_count=2, first_flags=("00", "00")
    )
    add_case(db, product_id="P4", timestamp=datetime(2026, 8, 3, 11))

    current = client.get("/api/kpi").json()["current"]

    assert current["rework_rate"] == 0.75
    assert current["rework_reasons"] == {
        "angle_high": 1,
        "angle_no_value": 1,
        "plc_nio": 1,
        "torque_low": 1,
        "unexplained": 1,
    }
    assert current["final_nok_reasons"] == {}
