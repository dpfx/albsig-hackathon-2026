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
        "period_from": None,
        "period_to": None,
    }
