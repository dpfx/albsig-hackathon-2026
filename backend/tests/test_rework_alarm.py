"""Alarm on a rising rework rate (wave 2, A-FS-21/22): findings, alarm, e-mail."""

from datetime import datetime

from tests.analysis_data import add_case
from tests.test_notifications import EMAIL_CHANNEL, fake_smtp  # noqa: F401  (fixture)

POINTS = ("A-FS-21", "A-FS-22")  # station 120


def add_reference(db):
    # August: 3 of 100 cases reworked per screw point -> reference rate 3 %.
    for point in POINTS:
        for i in range(100):
            add_case(
                db, product_id=f"R{i}", timestamp=datetime(2026, 8, 3 + i % 5, 10), screw_point_id=point,
                station="120", attempt_count=2 if i < 3 else 1,
            )


def add_wave(db, days, reworked_per_day, cases_per_day=40):
    # Like wave 2: NIO first attempt, torque far below the minimum, no angle value.
    for point in POINTS:
        for d, day in enumerate(days):
            for i in range(cases_per_day):
                rework = i < reworked_per_day[d]
                add_case(
                    db, product_id=f"S{day}-{i}", timestamp=datetime(2026, 9, day, 8, i), screw_point_id=point,
                    station="120", batch="wave_2", attempt_count=2 if rework else 1,
                    first_plc_status="N" if rework else "I", first_torque=0.2 if rework else None,
                    first_angle=999.99 if rework else None,
                )


def test_rising_rework_rate_is_a_finding_with_onset_and_reasons(client, db):
    add_reference(db)
    add_wave(db, [15, 16, 17, 18], [1, 1, 8, 10])  # 2,5 % normal, then 20 % and 25 %

    findings = [f for f in client.get("/api/findings").json() if f["kind"] == "rework_increase"]

    assert [f["group"] for f in findings] == ["A-FS-21", "A-FS-22"]
    finding = findings[0]
    assert (finding["metric"], finding["severity"]) == ("rework", "critical")
    assert finding["onset"] == {"started": "2026-09-17", "detected": "2026-09-18", "periods": 2, "ongoing": True}
    assert finding["params"]["current_events"] == 18
    assert finding["params"]["current_n"] == 80
    assert finding["params"]["reference_rate"] == 0.03
    assert finding["params"]["reason_torque_low"] == 18
    assert finding["params"]["reason_angle_no_value"] == 18


def test_rework_alarm_combines_the_station_and_sends_a_mail(client, db, fake_smtp):  # noqa: F811
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db)
    add_wave(db, [15, 16, 17, 18], [1, 1, 8, 10])

    summary = client.post("/api/alarms/evaluate").json()

    assert (summary["created"], summary["notifications_sent"]) == (1, 1)
    [alarm] = client.get("/api/alarms").json()
    assert (alarm["kind"], alarm["metric"], alarm["station"]) == ("rework_increase", "rework", "120")
    assert alarm["screw_point_ids"] == ["A-FS-21", "A-FS-22"]
    [mail] = fake_smtp.sent
    assert "Nacharbeitsquote" in mail["Subject"]
    body = mail.get_content()
    assert "22,50 %" in body  # 18 / 80 seit Beginn
    assert "3,00 %" in body  # Referenz
    assert "An Station 120 läuft eine Auffälligkeit an 2 Schraubstellen" in body
    assert "Drehmoment zu niedrig: 18" in body
    assert "Ursache nicht bestätigt" in body


def test_no_rework_alarm_when_the_rate_stays_normal(client, db):
    add_reference(db)
    add_wave(db, [15, 16, 17], [1, 2, 1])

    assert [f for f in client.get("/api/findings").json() if f["kind"] == "rework_increase"] == []
