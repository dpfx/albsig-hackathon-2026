"""GET /api/process/timeseries and GET /api/findings (torque/angle against the August reference)."""

from datetime import datetime

import pytest

from tests.analysis_data import add_case


def add_reference(db, n=30, angle_low=40.0, angle_high=50.0):
    """August: angle alternates 40/50 -> mean 45, s = 5 * sqrt(n/(n-1)) (5.085 for n = 30)."""
    for i in range(n):
        add_case(
            db,
            product_id=f"R{i}",
            timestamp=datetime(2026, 8, 3 + i % 3, 10),
            angle=angle_low if i % 2 else angle_high,
        )


def add_september(db, angles, days=3):
    for i, angle in enumerate(angles):
        add_case(db, product_id=f"S{i}", timestamp=datetime(2026, 9, 1 + i % days, 10), angle=angle, batch="wave_1")


def test_process_timeseries_has_points_limits_and_reference_band(client, db):
    add_reference(db)
    add_case(db, product_id="S1", timestamp=datetime(2026, 9, 1, 8), angle=60, batch="wave_1")
    add_case(db, product_id="S1", timestamp=datetime(2026, 9, 1, 8), angle=999.99, screw_point_id="A-FS-9", batch="wave_1")

    body = client.get(
        "/api/process/timeseries",
        params={"screw_point_id": "A-FS-8", "metric": "angle", "date_from": "2026-09-01"},
    ).json()

    assert body["unit"] == "°"
    assert body["limits"] == {"min": 10, "max": 200}
    assert body["reference"]["n"] == 30
    assert body["reference"]["mean"] == 45
    assert body["reference"]["stddev"] == pytest.approx(5.085, abs=0.001)
    # Referenzband = Mittelwert ± 2 s (ab 2 s gilt eine Verschiebung als "critical").
    assert body["band"]["lower"] == pytest.approx(45 - 2 * 5.085, abs=0.01)
    assert body["band"]["upper"] == pytest.approx(45 + 2 * 5.085, abs=0.01)
    assert [(p["period_start"], p["n"], p["mean"]) for p in body["points"]] == [("2026-09-01", 1, 60)]


def test_process_timeseries_leaves_out_nio_first_attempts(client, db):
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), angle=45)
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), angle=999.99, first_plc_status="N", attempt_count=2)

    body = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "angle"}).json()

    assert body["points"][0]["n"] == 1
    assert body["points"][0]["mean"] == 45


def test_process_timeseries_leaves_out_plc_ok_rows_whose_flags_both_say_nok(client, db):
    # Real data (05.10., A-FS-7): plc I, 0 Nm / 0°, torque_status and angle_status 01. No usable
    # measurement; it once raised a false spread alarm (0.81 instead of 0.047 Nm).
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), torque=12.0)
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), torque=0.0, angle=0.0, first_flags=("01", "01"))

    body = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "torque"}).json()

    assert body["points"][0]["n"] == 1
    assert body["points"][0]["mean"] == 12.0


def test_a_single_nok_flag_keeps_the_measured_value(client, db):
    # B9: angle 9.5° below the 10° limit, angle_status 01, torque fine: a real (low) measurement.
    add_case(db, product_id="P1", timestamp=datetime(2026, 8, 3, 8), angle=45)
    add_case(db, product_id="P2", timestamp=datetime(2026, 8, 3, 9), angle=9.5, first_flags=("00", "01"))

    body = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "angle"}).json()

    assert body["points"][0]["n"] == 2


def test_process_timeseries_needs_a_screw_point(client, db):
    assert client.get("/api/process/timeseries", params={"metric": "angle"}).status_code == 422


def test_findings_report_a_mean_shift_with_its_onset(client, db):
    add_reference(db)
    add_september(db, [58.0 if i % 2 else 62.0 for i in range(30)])

    findings = client.get("/api/findings").json()

    assert len(findings) == 1
    finding = findings[0]
    assert (finding["kind"], finding["group"], finding["metric"]) == ("mean_shift", "A-FS-8", "angle")
    # Statistically clear (about 3 s), but far from the limits 10-200°: info (services/zones.py).
    assert finding["severity"] == "info"
    assert finding["params"]["delta"] == 15
    assert finding["params"]["delta_sd"] == pytest.approx(15 / 5.085, abs=0.01)
    assert finding["params"]["reference_n"] == 30
    assert finding["params"]["current_n"] == 30
    assert finding["onset"] == {"started": "2026-09-01", "detected": "2026-09-03", "periods": 3, "ongoing": True}


def test_findings_are_empty_when_nothing_changed(client, db):
    add_reference(db)
    add_september(db, [40.0 if i % 2 else 50.0 for i in range(30)])

    assert client.get("/api/findings").json() == []


def test_findings_without_new_data_are_empty(client, db):
    add_reference(db)

    assert client.get("/api/findings").json() == []


def test_findings_report_a_spread_increase(client, db):
    add_reference(db)
    add_september(db, [25.0 if i % 2 else 65.0 for i in range(30)])

    findings = client.get("/api/findings").json()

    assert [(f["kind"], f["severity"]) for f in findings] == [("spread_increase", "critical")]
    assert findings[0]["onset"] == {"started": "2026-09-01", "detected": "2026-09-03", "periods": 3, "ongoing": True}


def add_other_program(db, n=3):
    """Like 09.09. in wave 1: a few products with other limits (110-145 Nm) and torque near 120."""
    for i in range(n):
        add_case(
            db, product_id=f"X{i}", timestamp=datetime(2026, 9, 2, 9, i), torque=120.0 + i, angle=90.0,
            torque_limits=(110, 145), angle_limits=(75, 105), batch="wave_1",
        )


def test_measurements_of_another_program_are_not_compared_with_the_reference(client, db):
    # Lernleitfaden 05: nur dasselbe Programm vergleichen. Programm = Satz der Grenzwerte.
    for i in range(30):
        add_case(db, product_id=f"R{i}", timestamp=datetime(2026, 8, 3 + i % 3, 10), torque=11.9 if i % 2 else 12.1)
    add_september(db, [47.0] * 30)
    add_other_program(db)

    assert client.get("/api/findings").json() == []


def test_process_timeseries_reports_measurements_with_other_limits_separately(client, db):
    add_reference(db)
    add_september(db, [45.0] * 30)
    add_other_program(db)

    body = client.get(
        "/api/process/timeseries", params={"screw_point_id": "A-FS-8", "metric": "torque", "date_from": "2026-09-01"}
    ).json()

    assert body["limits"] == {"min": 10.2, "max": 13.8}
    assert sum(p["n"] for p in body["points"]) == 30
    assert body["other_programs"] == [
        {
            "torque_min": 110,
            "torque_max": 145,
            "angle_min": 75,
            "angle_max": 105,
            "n": 3,
            "period_from": "2026-09-02T09:00:00",
            "period_to": "2026-09-02T09:02:00",
        }
    ]


def test_process_timeseries_of_a_screw_point_without_data_is_empty(client, db):
    body = client.get("/api/process/timeseries", params={"screw_point_id": "A-FS-99", "metric": "torque"}).json()

    assert (body["limits"], body["points"], body["other_programs"]) == (None, [], [])


def test_a_recent_shift_is_not_diluted_by_many_normal_days(client, db):
    # Wie A-FS-23 (Winkel) in Welle 1+2: über alle neuen Tage gemittelt unter 1 s, an den letzten
    # Tagen darüber. Entschieden wird über die laufende Folge auffälliger Tage, nicht über den
    # Durchschnitt seit Beginn der neuen Daten.
    add_reference(db)  # mean 45, s ~ 5.085
    for day in range(1, 13):  # 12 normal days
        for i in range(10):
            add_case(db, product_id=f"N{day}-{i}", timestamp=datetime(2026, 9, day, 8, i), angle=40.0 if i % 2 else 50.0, batch="wave_1")
    for day in range(13, 16):  # 3 days +7° (about 1.4 s)
        for i in range(10):
            add_case(db, product_id=f"S{day}-{i}", timestamp=datetime(2026, 9, day, 8, i), angle=47.0 if i % 2 else 57.0, batch="wave_1")

    [finding] = [f for f in client.get("/api/findings").json() if f["kind"] == "mean_shift"]

    assert finding["onset"] == {"started": "2026-09-13", "detected": "2026-09-15", "periods": 3, "ongoing": True}
    assert finding["params"]["current_n"] == 30  # only the deviating days
    assert finding["params"]["current_mean"] == 52
