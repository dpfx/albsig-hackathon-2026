"""Severity from the zones between the limits (team decision 27.11.): info, warning, critical."""

from datetime import datetime

from tests.analysis_data import add_case


def add_values(db, low_high, values_ref, values_now, days_now=3, cases=10, batch_now="wave"):
    """Angle values alternate within each day; same limits in reference and new data."""
    for i in range(30):
        add_case(
            db, product_id=f"R{i}", timestamp=datetime(2026, 8, 3 + i % 3, 10), angle=values_ref[i % 2],
            angle_limits=low_high,
        )
    for d in range(days_now):
        for i in range(cases):
            add_case(
                db, product_id=f"S{d}-{i}", timestamp=datetime(2026, 9, 1 + d, 8, i), angle=values_now[i % 2],
                angle_limits=low_high, batch=batch_now,
            )


def mean_shift(client):
    return [f for f in client.get("/api/findings").json() if f["kind"] == "mean_shift"]


def test_a_shift_far_from_the_limits_is_only_info(client, db):
    # Grenzen 10-200°, Mitte = August-Median 45°. Neu 60° = (60-45)/(200-45) = 9,7 % des Wegs.
    # Statistisch klar (rund 3 s), technisch harmlos -> Info, kein Alarm.
    add_values(db, (10, 200), (40, 50), (58, 62))

    [finding] = mean_shift(client)

    assert finding["severity"] == "info"
    assert finding["zone"] == "normal"
    assert client.post("/api/alarms/evaluate").json()["created"] == 0


def test_a_shift_into_the_warning_zone_is_a_warning_alarm(client, db):
    # Grenzen 30-70°, Mitte 45°: 60° = (60-45)/(70-45) = 60 % -> Warnung.
    add_values(db, (30, 70), (40, 50), (58, 62))

    [finding] = mean_shift(client)

    assert (finding["severity"], finding["zone"]) == ("warning", "warning")
    assert round(finding["params"]["position_pct"]) == 60
    assert client.post("/api/alarms/evaluate").json()["created"] == 1


def test_a_median_beyond_the_limit_is_critical(client, db):
    # Grenzen 30-58°: Median 60° liegt über max -> kritisch, Alarm schon am ersten Tag.
    add_values(db, (30, 58), (40, 50), (58, 62), days_now=1, cases=30)  # min. 30 cases for a finding

    [finding] = mean_shift(client)

    assert finding["severity"] == "critical"
    assert client.post("/api/alarms/evaluate").json()["created"] == 1


def test_info_zone_alone_is_a_finding_even_below_one_s(client, db):
    # Referenz streut stark (35/65, s ~ 15,3), neu 63/67 -> Median 65: nur 0,98 s, aber
    # (65-50)/(100-50) = 30 % des Wegs -> Info-Zone -> Befund "info".
    add_values(db, (0, 100), (35, 65), (63, 67))

    [finding] = mean_shift(client)

    assert (finding["severity"], finding["zone"]) == ("info", "info")


def test_spread_severity_comes_from_where_99_7_percent_of_the_values_reach(client, db):
    # Referenz 40/50 (s ~ 5), neu 25/65 (Median 45, s ~ 20): 45 +- 3 s reicht unter min 10 -> kritisch.
    add_values(db, (10, 200), (40, 50), (25, 65))

    [finding] = [f for f in client.get("/api/findings").json() if f["kind"] == "spread_increase"]

    assert (finding["severity"], finding["zone"]) == ("critical", "critical")
    assert finding["params"]["range_low"] < 10


def test_process_timeseries_reports_the_zone_lines(client, db):
    add_values(db, (30, 70), (40, 50), (58, 62))

    zones = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "angle"}).json()["zones"]

    assert (zones["center"], zones["center_source"]) == (45, "reference_median")
    assert (zones["info_high"], zones["warning_high"]) == (51.25, 60)
    assert (zones["info_low"], zones["warning_low"]) == (41.25, 36)


def test_finding_params_stay_numbers(client, db):
    # The frontend reads params as numbers (charts); the zone is its own field.
    add_values(db, (30, 70), (40, 50), (58, 62))

    for finding in client.get("/api/findings").json():
        assert all(value is None or isinstance(value, (int, float)) for value in finding["params"].values())


def test_a_program_that_always_runs_in_the_info_zone_is_no_level_finding(client, db):
    # Real data, station 120 (07.12.): program 110-145 Nm runs at 120 Nm from its start, centre
    # 127.5 Nm -> (127.5-120)/(127.5-110) = 43 % of the way = info zone on every day, although
    # nothing changed (0.03 s against its start reference). Only a zone worse than the
    # reference's own zone counts.
    for d in range(10):
        for i in range(10):
            add_case(
                db, product_id=f"N{d}-{i}", timestamp=datetime(2026, 9, 1 + d, 8, i),
                torque=120.0 + (0.02 if i % 2 else -0.02), torque_limits=(110, 145), batch="wave",
            )

    assert mean_shift(client) == []
