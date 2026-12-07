"""A carrier with more NIO first attempts than all other carriers at the same time (07.12.).

Real data: carrier 230 at A-FS-13, 08.-14.09.: 12 NIO first attempts in 7 days = 33 % against
1.3 % on all other carriers in the same days (torque just below the minimum each time). Comparing
with the other carriers of the same days removes time effects (e.g. a rework wave that hits every
carrier). Rule (team decision 07.12.): 7-day window, exact binomial test against the other
carriers, p < 1e-6 (about 40,000 windows are tested), at least 4 cases and 3 times their rate.
"""

from datetime import datetime

import pytest

from app.services import notifications
from app.services.carriers import binomial_tail
from tests.analysis_data import add_case

CARRIERS = [str(c) for c in range(201, 211)]


def add_days(db, days, bad_carrier="230", bad_days=(), bad_per_day=2, per_day=5):
    """Every carrier 5 cases a day at A-FS-13 (station 80). Background: one rework every second
    day, each time on another carrier (day 4: 205, day 6: 207, ...). The bad carrier:
    `bad_per_day` reworks a day on `bad_days`."""
    for day in range(1, days + 1):
        for carrier in [*CARRIERS, bad_carrier]:
            for i in range(per_day):
                bad = carrier == bad_carrier and day in bad_days and i < bad_per_day
                background = carrier == CARRIERS[day % len(CARRIERS)] and day % 2 == 0 and i == 0
                add_case(
                    db, product_id=f"P{day}-{carrier}-{i}", timestamp=datetime(2026, 9, day, 8, i),
                    screw_point_id="A-FS-13", station="80", carrier=carrier, batch="wave_1",
                    attempt_count=2 if bad or background else 1, first_plc_status="N" if bad or background else "I",
                    first_torque=6.1 if bad else None, torque=8.0, torque_limits=(6.8, 9.2), angle_limits=(5, 200),
                )


def test_a_carrier_with_many_nio_first_attempts_is_a_finding(client, db):
    add_days(db, 14, bad_days=(4, 5, 6, 7))  # 8 of 20 cases on days 4-7

    [finding] = [f for f in client.get("/api/findings").json() if f["kind"] == "carrier_anomaly"]

    assert (finding["group"], finding["metric"]) == ("A-FS-13", "rework")
    assert finding["context"] == {"fixture_carrier": "230"}
    assert (finding["onset"]["started"], finding["onset"]["detected"]) == ("2026-09-04", "2026-09-07")
    assert finding["onset"]["ongoing"] is False  # days 8-14 are normal, the 7-day window is clean again
    assert finding["params"]["events"] == 8
    assert finding["params"]["n"] == 20
    assert finding["params"]["others_rate"] == pytest.approx(2 / 200)  # days 4-7: one rework on days 4 and 6
    assert finding["params"]["reason_torque_low"] == 8
    assert finding["severity"] == "critical"  # 40 % against 1 %: at least 10 times


def test_a_carrier_like_the_others_is_no_finding(client, db):
    add_days(db, 14)

    assert [f for f in client.get("/api/findings").json() if f["kind"] == "carrier_anomaly"] == []


def test_three_cases_are_not_enough_for_a_carrier_finding(client, db):
    add_days(db, 14, bad_days=(4, 5, 6), bad_per_day=1)

    assert [f for f in client.get("/api/findings").json() if f["kind"] == "carrier_anomaly"] == []


def test_binomial_tail_matches_a_hand_calculation():
    # P(X >= 2 | n = 3, p = 0.5) = (3 + 1) / 8
    assert binomial_tail(2, 3, 0.5) == pytest.approx(0.5)
    assert binomial_tail(0, 10, 0.1) == 1.0
    # P(X >= 1 | n = 2, p = 0.1) = 1 - 0.9^2
    assert binomial_tail(1, 2, 0.1) == pytest.approx(0.19)


def test_an_ongoing_carrier_finding_raises_an_alarm_with_a_mail(client, db, monkeypatch):
    sent = []
    monkeypatch.setitem(notifications.SENDERS, "email", lambda config, subject, body: sent.append((subject, body)))
    client.post("/api/notification-channels", json={
        "name": "QS", "type": "email", "enabled": True,
        "config": {"host": "smtp.example.test", "port": 587, "security": "starttls",
                   "sender": "alarm@example.test", "recipients": ["qs@example.test"]},
    })
    add_days(db, 10, bad_days=(7, 8, 9, 10))  # carrier 230: 8 of 20 on days 7-10, still going on

    assert client.post("/api/alarms/evaluate").json()["created"] == 1

    [alarm] = client.get("/api/alarms").json()
    [entry] = [e for e in alarm["findings"] if e["kind"] == "carrier_anomaly"]
    assert alarm["station"] == "80"
    assert entry["context"] == {"fixture_carrier": "230"}
    assert entry["ongoing"] is True
    [(subject, body)] = sent
    assert "Werkstückträger 230" in subject
    # others on days 7-10: one rework on days 8 and 10 = 2 of 200
    assert "A-FS-13: Nacharbeitsquote 40,00 % (8 von 20), andere Träger 1,00 % (2 von 200)" in body
