"""Zone settings through the API (set in the UI): read, change, reset."""

from app.services import cache
from tests.test_zone_findings import add_values


def setting(client, point, metric):
    return next(z for z in client.get("/api/zone-settings").json() if (z["screw_point_id"], z["metric"]) == (point, metric))


def test_defaults_torque_midpoint_angle_august_median(client, db):
    add_values(db, (30, 70), (40, 50), (58, 62))

    torque = setting(client, "A-FS-8", "torque")
    angle = setting(client, "A-FS-8", "angle")

    # Helper limits: torque 10,2-13,8 Nm -> centre 12,0; angle 30-70°, August median 45°.
    assert (torque["center"], torque["center_source"], torque["custom"]) == (12.0, "midpoint", False)
    assert (angle["center"], angle["center_source"]) == (45, "reference_median")
    assert (angle["info_pct"], angle["warning_pct"]) == (25, 60)
    assert (angle["warning_low"], angle["warning_high"]) == (36, 60)


def test_own_settings_change_the_severity_and_clear_the_cache(client, db, monkeypatch):
    cleared = []
    monkeypatch.setattr(cache, "clear", lambda: cleared.append(True) or 0)
    add_values(db, (10, 200), (40, 50), (58, 62))  # 9,7 % of the way: info with the defaults
    assert [f["severity"] for f in client.get("/api/findings").json() if f["kind"] == "mean_shift"] == ["info"]

    response = client.put("/api/zone-settings/A-FS-8/angle", json={"center": None, "info_pct": 5, "warning_pct": 9})

    assert response.status_code == 200
    assert (response.json()["custom"], response.json()["warning_pct"]) == (True, 9)
    assert cleared  # cached results of the old settings are dropped
    assert [f["severity"] for f in client.get("/api/findings").json() if f["kind"] == "mean_shift"] == ["warning"]


def test_own_centre(client, db):
    add_values(db, (30, 70), (40, 50), (58, 62))

    client.put("/api/zone-settings/A-FS-8/angle", json={"center": 50, "info_pct": 25, "warning_pct": 60})

    angle = setting(client, "A-FS-8", "angle")
    assert (angle["center"], angle["center_source"]) == (50, "custom")


def test_reset_goes_back_to_the_defaults(client, db):
    add_values(db, (30, 70), (40, 50), (58, 62))
    client.put("/api/zone-settings/A-FS-8/angle", json={"center": 50, "info_pct": 10, "warning_pct": 20})

    assert client.delete("/api/zone-settings/A-FS-8/angle").status_code == 204
    angle = setting(client, "A-FS-8", "angle")
    assert (angle["custom"], angle["center_source"], angle["info_pct"]) == (False, "reference_median", 25)


def test_info_must_be_below_warning(client, db):
    add_values(db, (30, 70), (40, 50), (58, 62))

    response = client.put("/api/zone-settings/A-FS-8/angle", json={"center": None, "info_pct": 60, "warning_pct": 40})

    assert response.status_code == 422


def test_unknown_screw_point_returns_404(client, db):
    response = client.put("/api/zone-settings/A-FS-99/angle", json={"center": None, "info_pct": 25, "warning_pct": 60})

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "screw_point_not_found"
