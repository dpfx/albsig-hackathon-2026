"""Persistent alarms through the API: evaluate, list, detail, acknowledge, resolve."""

from datetime import datetime

from tests.analysis_data import add_case

POINTS = ("A-FS-23", "A-FS-24")  # both station 120, they change together (B14)
# Angle limits 30-70°: from the August median 45° a shift of +15° is 60 % of the way to the
# limit, i.e. the warning zone (services/zones.py).
ANGLE_LIMITS = (30, 70)


def add_reference(db):
    # August: angle alternates 40/50 per screw point -> mean 45, s ~ 5.
    for point in POINTS:
        for i in range(30):
            add_case(
                db,
                product_id=f"R{i}",
                timestamp=datetime(2026, 8, 3 + i % 3, 10),
                screw_point_id=point,
                station="120",
                angle=40.0 if i % 2 else 50.0,
                angle_limits=ANGLE_LIMITS,
            )


def add_wave(db, day_from, days, low, high, prefix="S", **kwargs):
    """10 cases per day and screw point, angle alternating low/high."""
    for point in POINTS:
        for d in range(days):
            for i in range(10):
                add_case(
                    db,
                    product_id=f"{prefix}{d}-{i}",
                    timestamp=datetime(2026, 9, day_from + d, 8 + i),
                    screw_point_id=point,
                    station="120",
                    angle=low if i % 2 else high,
                    batch="wave_1",
                    angle_limits=ANGLE_LIMITS,
                    **kwargs,
                )


def test_a_shift_at_two_screw_points_of_one_station_becomes_one_alarm(client, db):
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)  # +15°, about 3 s

    summary = client.post("/api/alarms/evaluate").json()
    alarms = client.get("/api/alarms").json()

    assert summary == {"created": 1, "updated": 0, "resolved": 0, "active": 1, "recorded": 0, "escalated": 0, "notifications_sent": 0, "notification_errors": 0}
    [alarm] = alarms
    assert alarm["kind"] == "mean_shift"
    assert alarm["metric"] == "angle"
    assert alarm["station"] == "120"
    assert alarm["direction"] == 1
    assert alarm["screw_point_ids"] == ["A-FS-23", "A-FS-24"]
    assert alarm["severity"] == "warning"  # 60 % of the way to the limit
    assert alarm["status"] == "open"
    assert alarm["onset_started"] == "2026-09-01"
    assert alarm["onset_detected"] == "2026-09-03"
    assert alarm["details"]["A-FS-23"]["delta"] == 15
    assert alarm["details"]["A-FS-23"]["reference_n"] == 30
    assert alarm["cause"] == "not_confirmed"


def test_an_ongoing_alarm_is_updated_not_created_again(client, db):
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    client.post("/api/alarms/evaluate")
    add_wave(db, 4, 1, 58.0, 62.0, prefix="T")

    summary = client.post("/api/alarms/evaluate").json()

    assert summary == {"created": 0, "updated": 1, "resolved": 0, "active": 1, "recorded": 0, "escalated": 0, "notifications_sent": 0, "notification_errors": 0}
    [alarm] = client.get("/api/alarms").json()
    assert alarm["onset_started"] == "2026-09-01"
    assert alarm["onset_detected"] == "2026-09-04"


def test_an_acknowledged_alarm_stays_acknowledged_while_ongoing(client, db):
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    client.post("/api/alarms/evaluate")
    alarm_id = client.get("/api/alarms").json()[0]["id"]

    acknowledged = client.patch(f"/api/alarms/{alarm_id}", json={"status": "acknowledged"}).json()
    client.post("/api/alarms/evaluate")

    assert acknowledged["status"] == "acknowledged"
    assert acknowledged["acknowledged_at"] is not None
    assert client.get(f"/api/alarms/{alarm_id}").json()["status"] == "acknowledged"


def test_alarm_is_resolved_when_the_latest_day_is_normal_again(client, db):
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    client.post("/api/alarms/evaluate")
    add_wave(db, 4, 1, 40.0, 50.0, prefix="T")  # back to the reference level

    summary = client.post("/api/alarms/evaluate").json()

    assert summary == {"created": 0, "updated": 0, "resolved": 1, "active": 0, "recorded": 0, "escalated": 0, "notifications_sent": 0, "notification_errors": 0}
    [alarm] = client.get("/api/alarms").json()
    assert alarm["status"] == "resolved"
    assert alarm["resolved_at"] is not None
    assert client.get("/api/alarms", params={"status": "open"}).json() == []


def test_a_shift_that_ended_inside_one_delivery_is_recorded_as_a_resolved_alarm(client, db):
    # Wellen 5/6 umfassen je einen ganzen Monat: ein Problem kann darin beginnen und enden.
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)  # 01.-03.09. shifted
    add_wave(db, 4, 3, 40.0, 50.0, prefix="T")  # 04.-06.09. normal again (3 days > 2-day gap)

    summary = client.post("/api/alarms/evaluate").json()

    assert (summary["created"], summary["recorded"], summary["active"]) == (0, 1, 0)
    [alarm] = client.get("/api/alarms").json()
    assert alarm["status"] == "resolved"
    assert (alarm["onset_started"], alarm["onset_detected"]) == ("2026-09-01", "2026-09-03")
    assert client.post("/api/alarms/evaluate").json()["recorded"] == 0  # stored once


def test_a_resolved_alarm_cannot_be_acknowledged(client, db):
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    client.post("/api/alarms/evaluate")
    add_wave(db, 4, 1, 40.0, 50.0, prefix="T")
    client.post("/api/alarms/evaluate")
    alarm_id = client.get("/api/alarms").json()[0]["id"]

    response = client.patch(f"/api/alarms/{alarm_id}", json={"status": "acknowledged"})

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "alarm_already_resolved"


def test_unknown_alarm_returns_404(client, db):
    response = client.get("/api/alarms/999")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "alarm_not_found"


def test_alarm_detail_lists_master_data_changes_as_possible_influences(client, db):
    # Mögliche Einflussfaktoren = Fakten aus den Daten, keine Ursachen: Stammdaten, die es in der
    # Referenz nicht gab (vgl. B13 Stammdatenwechsel). New variants and carriers are no longer
    # listed (real data: about 250 new variants); conspicuous groups by rate replace them
    # (tests/test_conspicuous_groups.py).
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0, description="New joint", variant="FS-NEW-01")
    client.post("/api/alarms/evaluate")
    alarm_id = client.get("/api/alarms").json()[0]["id"]

    detail = client.get(f"/api/alarms/{alarm_id}").json()

    assert detail["influences"] == [{"field": "description", "values": ["New joint"]}]


def test_alarm_detail_lists_other_limits_in_the_new_data(client, db):
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    for point in POINTS:
        add_case(
            db, product_id="X1", timestamp=datetime(2026, 9, 2, 9, 49), screw_point_id=point, station="120",
            torque=121.0, torque_limits=(110, 145), angle_limits=(75, 105), batch="wave_1",
        )
    client.post("/api/alarms/evaluate")
    alarm_id = client.get("/api/alarms").json()[0]["id"]

    detail = client.get(f"/api/alarms/{alarm_id}").json()

    assert detail["other_programs"] == [
        {
            "screw_point_id": point,
            "torque_min": 110,
            "torque_max": 145,
            "angle_min": 75,
            "angle_max": 105,
            "n": 1,
            "period_from": "2026-09-02T09:49:00",
            "period_to": "2026-09-02T09:49:00",
        }
        for point in POINTS
    ]
