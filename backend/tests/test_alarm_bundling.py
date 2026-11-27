"""Management change (T+5:00): fewer, prioritised alarms with a clear justification.

data/05_Management_Changes.md: "Fachlich zusammengehörige Ereignisse sollen, soweit sinnvoll,
gebündelt und nach Schweregrad priorisiert werden."
"""

from datetime import datetime

from tests.analysis_data import add_case
from tests.test_notifications import EMAIL_CHANNEL, fake_smtp  # noqa: F401  (fixture)


def add_reference(db, points=("A-FS-21", "A-FS-22", "A-FS-23"), station="120"):
    """August: 3 of 100 reworked per point; angle alternates 40/50 (mean 45, s about 5)."""
    for point in points:
        for i in range(100):
            add_case(
                db, product_id=f"R{i}", timestamp=datetime(2026, 8, 3 + i % 5, 10), screw_point_id=point,
                station=station, attempt_count=2 if i < 3 else 1, angle=40.0 if i % 2 else 50.0,
                angle_limits=(30, 70),  # +15° from 45° = 60 % of the way to max: warning zone
            )


def add_days(db, point, days, reworked=0, angle=(40.0, 50.0), station="120", cases=40):
    for day in days:
        for i in range(cases):
            rework = i < reworked
            add_case(
                db, product_id=f"S{day}-{i}", timestamp=datetime(2026, 9, day, 6 + i // 60, i % 60), screw_point_id=point,
                station=station, batch="wave", attempt_count=2 if rework else 1,
                first_plc_status="N" if rework else "I", first_torque=0.2 if rework else None,
                first_angle=999.99 if rework else None, angle=angle[i % 2], angle_limits=(30, 70),
            )


def test_rework_and_angle_changes_at_one_station_are_one_alarm_and_one_mail(client, db, fake_smtp):  # noqa: F811
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db)
    for point in ("A-FS-21", "A-FS-22"):
        add_days(db, point, [15, 16, 17], reworked=10)  # 25 % instead of 3 %
    add_days(db, "A-FS-23", [15, 16, 17], angle=(58.0, 62.0))  # angle +15°

    summary = client.post("/api/alarms/evaluate").json()

    assert (summary["created"], summary["notifications_sent"]) == (1, 1)
    [alarm] = client.get("/api/alarms").json()
    assert alarm["station"] == "120"
    assert alarm["screw_point_ids"] == ["A-FS-21", "A-FS-22", "A-FS-23"]
    assert [(f["kind"], f["screw_point_ids"]) for f in alarm["findings"]] == [
        ("rework_increase", ["A-FS-21", "A-FS-22"]),
        ("mean_shift", ["A-FS-23"]),
    ]
    assert alarm["kind"] == "rework_increase"  # headline = most important finding
    assert alarm["duration_days"] == 3
    [mail] = fake_smtp.sent
    assert "Station 120" in mail["Subject"] and "1 weitere Auffälligkeit" in mail["Subject"]
    body = mail.get_content()
    assert body.index("Zusammenfassung") < body.index("1. Anstieg der Nacharbeitsquote") < body.index(
        "2. Mittelwertverschiebung beim Winkel (steigend)"
    ) < body.index("Interpretation")


def test_a_single_day_warning_raises_no_alarm_yet(client, db, fake_smtp):  # noqa: F811
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db, points=("A-FS-21",))
    add_days(db, "A-FS-21", [15, 16], cases=400)
    add_days(db, "A-FS-21", [17], reworked=28, cases=400)  # 7 %: warning (see below)

    assert client.post("/api/alarms/evaluate").json()["created"] == 0
    assert fake_smtp.sent == []
    assert any(f["kind"] == "rework_increase" for f in client.get("/api/findings").json())  # still a finding


def test_a_critical_finding_raises_an_alarm_and_a_mail_on_the_first_day(client, db, fake_smtp):  # noqa: F811
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db, points=("A-FS-21",))
    add_days(db, "A-FS-21", [15, 16])
    add_days(db, "A-FS-21", [17], reworked=12)  # 30 % instead of 3 %: critical

    summary = client.post("/api/alarms/evaluate").json()
    add_days(db, "A-FS-21", [18], reworked=12)  # still critical the next day
    again = client.post("/api/alarms/evaluate").json()

    assert (summary["created"], summary["notifications_sent"]) == (1, 1)
    assert (again["created"], again["updated"], again["notifications_sent"]) == (0, 1, 0)
    assert len(fake_smtp.sent) == 1  # bundled: no second mail


def test_escalation_to_critical_sends_a_mail_but_an_unchanged_alarm_does_not(client, db, fake_smtp):  # noqa: F811
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db, points=("A-FS-21",))
    # 400 cases a day: limit 3 % + 3 * 0,85 % = 5,6 %. 7 % is above it but below 3 x 3 % -> warning.
    add_days(db, "A-FS-21", [15, 16], reworked=28, cases=400)
    first = client.post("/api/alarms/evaluate").json()
    add_days(db, "A-FS-21", [17, 18], reworked=80, cases=400)  # since the onset 13,5 % -> critical
    second = client.post("/api/alarms/evaluate").json()
    third = client.post("/api/alarms/evaluate").json()

    assert (first["created"], second["escalated"], third["escalated"]) == (1, 1, 0)
    assert [m["Subject"].startswith("Eskalation") for m in fake_smtp.sent] == [False, True]


def test_a_channel_for_critical_alarms_only_skips_warnings(client, db, fake_smtp):  # noqa: F811
    client.post("/api/notification-channels", json={**EMAIL_CHANNEL, "min_severity": "critical"})
    add_reference(db, points=("A-FS-21",))
    add_days(db, "A-FS-21", [15, 16], reworked=28, cases=400)  # 7 % -> warning (see above)

    summary = client.post("/api/alarms/evaluate").json()

    assert (summary["created"], summary["notifications_sent"]) == (1, 0)
    assert client.get("/api/notification-channels").json()[0]["min_severity"] == "critical"


def test_alarm_list_is_in_priority_order(client, db):
    # Station 120: critical with 2 points; station 50: warning with 1 point.
    add_reference(db, points=("A-FS-21", "A-FS-22"))
    add_reference(db, points=("A-FS-8",), station="50")
    add_days(db, "A-FS-8", [15, 16], reworked=28, station="50", cases=400)  # warning
    for point in ("A-FS-21", "A-FS-22"):
        add_days(db, point, [15, 16], reworked=12)

    client.post("/api/alarms/evaluate")

    assert [(a["station"], a["severity"]) for a in client.get("/api/alarms").json()] == [
        ("120", "critical"),
        ("50", "warning"),
    ]
