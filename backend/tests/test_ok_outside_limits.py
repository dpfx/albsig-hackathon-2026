"""OK result with a value outside its own limits although the flag says OK (07.12.).

Real data: PRODUCT-031397 at A-FS-23 on 24.11.: first attempt 155.97 Nm with limits 85-115 Nm,
plc_status I, torque_status and angle_status 00, attempt_count 1; the final row of the same attempt
says 100.2 Nm. The controller flagged a value 35 % above the maximum as OK. Never in August (there
the out-of-limit angles of A-FS-7 carry angle_status 01, the flag was right). Info finding per screw
point and metric, with the most extreme value and the products to check; no alarm.
"""

from datetime import datetime

from tests.analysis_data import add_case

STATION_120 = dict(screw_point_id="A-FS-23", station="120", torque_limits=(85, 115), torque=100.0, angle=60.0)


def add_normal_days(db, days=10, per_day=10):
    for d in range(days):
        for i in range(per_day):
            add_case(db, product_id=f"N{d}-{i}", timestamp=datetime(2026, 9, 1 + d, 8, i), batch="wave_1", **STATION_120)


def outside(client):
    return [f for f in client.get("/api/findings").json() if f["kind"] == "ok_outside_limits"]


def test_an_ok_first_attempt_above_the_torque_maximum_is_a_finding(client, db):
    add_normal_days(db)  # 100 cases 01.-10.09.
    add_case(db, product_id="X1", timestamp=datetime(2026, 9, 9, 9), batch="wave_1",
             first_torque=155.97, **{**STATION_120, "torque": 100.2})

    [finding] = outside(client)

    assert (finding["group"], finding["metric"], finding["severity"]) == ("A-FS-23", "torque", "info")
    assert finding["params"]["events"] == 1
    assert finding["params"]["n"] == 101  # screw cases of A-FS-23 in the period
    assert (finding["params"]["value"], finding["params"]["min"], finding["params"]["max"]) == (155.97, 85, 115)
    assert finding["product_ids"] == ["X1"]
    assert finding["onset"] == {"started": "2026-09-09", "detected": "2026-09-09", "periods": 1, "ongoing": True}


def test_an_ok_angle_below_the_minimum_is_a_finding_for_the_angle(client, db):
    add_normal_days(db)
    add_case(db, product_id="X1", timestamp=datetime(2026, 9, 2, 9), batch="wave_1", **{**STATION_120, "angle": 2.0})

    [finding] = outside(client)

    assert (finding["metric"], finding["params"]["value"], finding["params"]["min"]) == ("angle", 2.0, 10)


def test_a_value_outside_the_limits_with_a_nok_flag_is_no_finding(client, db):
    # August pattern of A-FS-7: angle below the minimum, angle_status 01 - the flag was right.
    add_normal_days(db)
    add_case(db, product_id="X1", timestamp=datetime(2026, 9, 2, 9), batch="wave_1",
             final_flags=("I", "00", "01"), first_flags=("00", "01"), **{**STATION_120, "angle": 9.0})

    assert outside(client) == []


def test_an_ok_value_outside_the_limits_in_the_reference_is_no_finding(client, db):
    add_normal_days(db)
    add_case(db, product_id="X1", timestamp=datetime(2026, 8, 3, 9), first_torque=155.97, **STATION_120)

    assert outside(client) == []
