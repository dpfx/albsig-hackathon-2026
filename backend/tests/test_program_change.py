"""Program changes (07.12.): new limits for a screw point, like A-FS-7/8 on 06./07.10.

Real data: torque limits 10.2-13.8 Nm -> 10.0-13.5 Nm, level 12.07 -> 11.88 Nm at the same time.
Before this, the new program was never compared with anything (only the August program was), so
A-FS-7/8 were not monitored after the change. Rule (team decision 07.12.): every program is only
compared with itself; a program that is not in the reference gets its own start reference = its
first 7 production days, at least its first 30 measurements.
"""

from datetime import datetime, timedelta

import pytest

from tests.analysis_data import add_case

OLD = (10.2, 13.8)
NEW = (10.0, 13.5)


def add_august(db):
    for i in range(30):
        add_case(db, product_id=f"R{i}", timestamp=datetime(2026, 8, 3 + i % 3, 10), torque=12.06 if i % 2 else 12.08)


def add_new_program(db, days, torque_of_day, start=datetime(2026, 9, 1, 8), per_day=6, prefix="N"):
    """per_day cases a day with the new limits; torque alternates +-0.02 around torque_of_day(d)."""
    for d in range(days):
        for i in range(per_day):
            add_case(
                db, product_id=f"{prefix}{d}-{i}", timestamp=start + timedelta(days=d, minutes=i),
                torque=torque_of_day(d) + (0.02 if i % 2 else -0.02), torque_limits=NEW, batch="wave_5",
            )


def test_a_new_program_that_replaces_the_old_one_is_reported_as_a_program_change(client, db):
    add_august(db)
    add_new_program(db, 7, lambda d: 11.88)  # 42 measurements, only the new program from 01.09.

    findings = client.get("/api/findings").json()

    [change] = [f for f in findings if f["kind"] == "program_change"]
    assert (change["group"], change["metric"], change["severity"]) == ("A-FS-8", "program", "info")
    assert change["onset"]["started"] == "2026-09-01"
    assert change["params"]["torque_min"] == 10.0
    assert change["params"]["torque_max"] == 13.5
    assert change["params"]["previous_torque_min"] == 10.2
    assert change["params"]["previous_torque_max"] == 13.8
    assert change["params"]["n"] == 42
    assert change["params"]["replaces"] == 1  # the old program no longer runs after the change


def test_the_level_step_of_a_program_change_is_no_shift_finding(client, db):
    # 12.07 -> 11.88 Nm is about 8 s of the August spread, but it is the new program, not a fault.
    add_august(db)
    add_new_program(db, 7, lambda d: 11.88)

    findings = client.get("/api/findings").json()

    assert [f["kind"] for f in findings] == ["program_change"]


def test_a_shift_inside_the_new_program_is_found_against_its_start_reference(client, db):
    # Start reference: the first 7 days (70 values, 11.88 +- 0.02). Days 8-10: 12.2 Nm (30 values).
    add_august(db)
    add_new_program(db, 10, lambda d: 11.88 if d < 7 else 12.2, per_day=10)

    findings = client.get("/api/findings").json()

    [shift] = [f for f in findings if f["kind"] == "mean_shift"]
    assert shift["reference_kind"] == "program_start"
    assert shift["onset"]["started"] == "2026-09-08"
    assert shift["params"]["reference_n"] == 70
    assert shift["params"]["reference_mean"] == pytest.approx(11.88)
    assert shift["params"]["limit_low"] == 10.0  # zones of the new program


def test_a_program_with_too_few_measurements_is_no_program_change(client, db):
    add_august(db)
    add_new_program(db, 1, lambda d: 11.88, per_day=5)

    assert client.get("/api/findings").json() == []


def test_the_process_timeseries_continues_with_the_new_program_and_its_own_limits(client, db):
    # Before, the chart of A-FS-7/8 ended on 06.10.: only the August program was drawn.
    add_august(db)  # 03.-05.08., 30 values, old limits
    add_new_program(db, 7, lambda d: 11.88)  # 01.-07.09., 42 values, new limits

    body = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "torque"}).json()

    assert [p["period_start"] for p in body["points"]][-1] == "2026-09-07"
    assert sum(p["n"] for p in body["points"]) == 72
    assert body["hidden_n"] == 0  # both programs are drawn, each on its own days
    old, new = body["segments"]
    assert (old["period_from"], old["period_to"], old["limits"]) == ("2026-08-03", "2026-08-05", {"min": 10.2, "max": 13.8})
    assert (old["reference_kind"], old["reference"]["n"]) == ("reference", 30)
    assert (new["period_from"], new["period_to"], new["limits"]) == ("2026-09-01", "2026-09-07", {"min": 10.0, "max": 13.5})
    # No August data for the new program: its first 7 production days are its reference.
    assert (new["reference_kind"], new["reference"]["n"]) == ("program_start", 42)
    assert new["reference"]["mean"] == pytest.approx(11.88)
    assert new["zones"]["limit_low"] == 10.0


def test_a_day_shows_the_program_that_ran_most_that_day(client, db):
    # Station 120: a few products with another program run side by side; the line stays on the
    # main program.
    add_august(db)
    add_new_program(db, 1, lambda d: 11.88, per_day=2)  # 2 values of the new program on 01.09.
    for i in range(5):
        add_case(db, product_id=f"M{i}", timestamp=datetime(2026, 9, 1, 9, i), torque=12.07, batch="wave_5")

    body = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "torque"}).json()

    assert (body["points"][-1]["n"], body["points"][-1]["mean"]) == (5, pytest.approx(12.07))
    assert body["hidden_n"] == 2  # the 2 values of the other program on 01.09.
    assert len(body["segments"]) == 1
