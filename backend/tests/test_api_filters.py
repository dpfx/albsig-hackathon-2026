"""GET /api/filters: the values the frontend offers in its filters (FRONTEND.md item 7)."""

from datetime import datetime

from tests.analysis_data import add_case


def test_filters_list_the_values_with_case_counts(client, db):
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id="A-FS-10", station="60", variant="V-1", carrier="202")
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), screw_point_id="A-FS-7", station="50", variant="V-1", carrier="202")
    add_case(
        db, product_id="P2", timestamp=datetime(2026, 9, 2, 9), screw_point_id="A-FS-7", station="50",
        variant="V-2", carrier="210", batch="wave_1", description="Ground Strap new",
    )

    body = client.get("/api/filters").json()

    # Natural order (A-FS-7 before A-FS-10); description = the latest one (B13: it can change).
    assert body["screw_points"] == [
        {"screw_point_id": "A-FS-7", "station": "50", "description": "Ground Strap new", "n": 2},
        {"screw_point_id": "A-FS-10", "station": "60", "description": "Test joint", "n": 1},
    ]
    assert body["stations"] == ["50", "60"]
    assert body["product_variants"] == [{"value": "V-1", "n": 2}, {"value": "V-2", "n": 1}]
    assert body["fixture_carriers"] == [{"value": "202", "n": 2}, {"value": "210", "n": 1}]
    assert body["period"] == {"period_from": "2026-08-03T08:00:00", "period_to": "2026-09-02T09:00:00"}
    assert body["reference_period"] == {"period_from": "2026-08-03T08:00:00", "period_to": "2026-08-03T08:00:00"}
    assert body["batches"] == [
        {"ingestion_batch": "historical_2026_08", "n": 2, "period_from": "2026-08-03T08:00:00", "period_to": "2026-08-03T08:00:00"},
        {"ingestion_batch": "wave_1", "n": 1, "period_from": "2026-09-02T09:00:00", "period_to": "2026-09-02T09:00:00"},
    ]


def test_filters_of_an_empty_database(client, db):
    body = client.get("/api/filters").json()

    assert body == {
        "screw_points": [],
        "stations": [],
        "product_variants": [],
        "fixture_carriers": [],
        "period": None,
        "reference_period": None,
        "batches": [],
    }
