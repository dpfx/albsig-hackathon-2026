"""Final OK of the controller although both measurement flags say NOK (07.12.).

Real data: from 21.09. the controller reports a final "I" (OK) 15 times with 0 Nm / 0° and
torque_status = angle_status = 01 (A-FS-7 eleven times, A-FS-13 three times, A-FS-8 once); never in
August. The KPI already counts these cases as final NOK (the values contradict the OK). The finding
names the screw point, how often, when and which products, so they can be checked (possible escape).
"""

from datetime import datetime

from tests.analysis_data import add_case


def add_normal_days(db, days=10, per_day=10):
    for d in range(days):
        for i in range(per_day):
            add_case(db, product_id=f"N{d}-{i}", timestamp=datetime(2026, 9, 1 + d, 8, i), screw_point_id="A-FS-7", batch="wave_1")


def add_ok_without_measurement(db, product_id, timestamp, batch="wave_1"):
    add_case(
        db, product_id=product_id, timestamp=timestamp, screw_point_id="A-FS-7", batch=batch,
        torque=0.0, angle=0.0, first_flags=("01", "01"), final_flags=("I", "01", "01"),
    )


def contradictions(client):
    return [f for f in client.get("/api/findings").json() if f["kind"] == "contradictory_ok"]


def test_a_final_ok_with_both_flags_nok_is_a_finding(client, db):
    add_normal_days(db)  # 100 cases 01.-10.09.
    add_ok_without_measurement(db, "Z1", datetime(2026, 9, 2, 9))
    add_ok_without_measurement(db, "Z2", datetime(2026, 9, 5, 9))

    [finding] = contradictions(client)

    assert (finding["group"], finding["metric"], finding["severity"]) == ("A-FS-7", "measurement", "info")
    assert finding["params"]["events"] == 2
    assert finding["params"]["n"] == 102  # all final results of A-FS-7 in the period
    assert finding["params"]["zero_values"] == 2  # 0 Nm and 0°
    assert finding["product_ids"] == ["Z1", "Z2"]
    assert finding["onset"] == {"started": "2026-09-02", "detected": "2026-09-05", "periods": 2, "ongoing": False}


def test_a_single_contradictory_ok_is_reported(client, db):
    # One product that may have left the line unchecked is worth a look; no "two days" rule here.
    add_normal_days(db)
    add_ok_without_measurement(db, "Z1", datetime(2026, 9, 2, 9))

    [finding] = contradictions(client)

    assert finding["params"]["events"] == 1


def test_contradictory_oks_in_the_reference_are_no_finding(client, db):
    add_normal_days(db)
    add_ok_without_measurement(db, "Z1", datetime(2026, 8, 3, 9), batch="historical_2026_08")

    assert contradictions(client) == []


def test_a_contradictory_ok_raises_no_alarm(client, db):
    # It already counts as final NOK; the finding is information, the alarm rules stay as they are.
    add_normal_days(db)
    add_ok_without_measurement(db, "Z1", datetime(2026, 9, 9, 9))
    add_ok_without_measurement(db, "Z2", datetime(2026, 9, 10, 9))

    assert client.post("/api/alarms/evaluate").json()["created"] == 0
