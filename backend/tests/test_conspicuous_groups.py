"""Conspicuous groups: which carrier or variant has clearly more reworked cases than the rest (07.12.).

Before, the alarm detail listed every value the reference never had as a "possible influence";
with real data that was about 250 variants for the rework wave at station 120, no help at all.
Comparing rates instead finds the one carrier that stands out there: carrier 230, 68 of 363 =
18.7 % against 8.9 % of all other cases in the same period. Rule (team decision 07.12.): exact
binomial test against the other cases of the same screw points and period, p < 1e-6, at least 4
reworked cases and at least twice the rate of the others. A hint where to look, not a cause.
"""

from datetime import datetime

import pandas as pd

from app.services.carriers import conspicuous_groups
from tests.analysis_data import add_case
from tests.test_carrier_findings import add_days
from tests.test_rework_alarm import add_reference


def cases(rows):
    return pd.DataFrame(rows, columns=["product_variant", "fixture_carrier", "attempt_count"])


def carriers_with_one_rework_each(bad_reworks):
    """Carriers 201-210: 20 cases each, one reworked; carrier 230: 20 cases, `bad_reworks` reworked.
    Variants V1/V2 alternate; the reworks are spread evenly over both variants."""
    rows = []
    for c in range(201, 211):
        for i in range(20):
            rows.append(("V1" if i % 2 == 0 else "V2", str(c), 2 if i == c % 2 else 1))
    for i in range(20):
        rows.append(("V1" if i % 2 == 0 else "V2", "230", 2 if i < bad_reworks else 1))
    return cases(rows)


def test_a_carrier_with_a_clearly_higher_rework_rate_is_a_conspicuous_group():
    # Carrier 230: 10 of 20 = 50 %; all others: 10 of 200 = 5 %. Variants: 10 of 110 each.
    assert conspicuous_groups(carriers_with_one_rework_each(10)) == [
        {
            "field": "fixture_carrier",
            "value": "230",
            "events": 10,
            "n": 20,
            "rate": 0.5,
            "others_events": 10,
            "others_n": 200,
            "others_rate": 0.05,
        }
    ]


def test_three_reworked_cases_are_not_enough_for_a_conspicuous_group():
    assert conspicuous_groups(carriers_with_one_rework_each(3)) == []


def test_a_rework_finding_names_the_conspicuous_carrier(client, db):
    # Reference 3 % per screw point. 17./18.09.: carrier 230 runs 10 cases a day and has 8 and 10
    # of them reworked; the other 30 cases a day (carriers 201-203) none.
    add_reference(db)
    for day, reworked in ((17, 8), (18, 10)):
        for i in range(40):
            carrier = "230" if i < 10 else str(201 + i % 3)
            rework = carrier == "230" and i < reworked
            add_case(
                db, product_id=f"S{day}-{i}", timestamp=datetime(2026, 9, day, 8, i), screw_point_id="A-FS-21",
                station="120", batch="wave_2", carrier=carrier, attempt_count=2 if rework else 1,
                first_plc_status="N" if rework else "I",
            )

    [finding] = [f for f in client.get("/api/findings").json() if f["kind"] == "rework_increase"]

    assert finding["groups"] == [
        {
            "field": "fixture_carrier",
            "value": "230",
            "events": 18,
            "n": 20,
            "rate": 0.9,
            "others_events": 0,
            "others_n": 60,
            "others_rate": 0.0,
        }
    ]


def test_the_alarm_detail_names_conspicuous_groups_of_its_period(client, db):
    # Carrier 230 at A-FS-13: 8 of 20 on days 7-10; the others: 2 of 200 (days 8 and 10).
    add_days(db, 10, bad_days=(7, 8, 9, 10))
    client.post("/api/alarms/evaluate")
    alarm_id = client.get("/api/alarms").json()[0]["id"]

    detail = client.get(f"/api/alarms/{alarm_id}").json()

    [group] = detail["groups"]
    assert (group["field"], group["value"], group["events"], group["n"]) == ("fixture_carrier", "230", 8, 20)
    assert (group["others_events"], group["others_n"]) == (2, 200)
