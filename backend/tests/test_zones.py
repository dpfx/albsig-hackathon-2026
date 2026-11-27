"""Zones between the technical limits (team decision 27.11.).

Min and max of a row are the frame. The zones count from a centre line towards each limit, in
percent of the way: normal below info_pct, then "info" (raised/lowered, harmless), from
warning_pct "warning", beyond the limit "critical". Centre: torque = (min + max) / 2 (the
limits lie symmetrically around the target torque); angle = the August median (angle limits are
a wide monitoring window, not centred on a target). Both settable.
"""

import pytest

from app.services.zones import ZoneConfig, default_center, position_pct, zone_of

# A-FS-21: torque 85-115 Nm, centre 100 Nm.
TORQUE = ZoneConfig(center=100.0, low=85.0, high=115.0, info_pct=25.0, warning_pct=60.0)


def test_position_is_the_share_of_the_way_to_the_limit_on_that_side():
    assert position_pct(103.75, TORQUE) == pytest.approx(25.0)  # 3.75 of 15 Nm upwards
    assert position_pct(91.0, TORQUE) == pytest.approx(-60.0)  # 9 of 15 Nm downwards
    assert position_pct(100.0, TORQUE) == 0


def test_zones_upwards():
    assert zone_of(103.0, TORQUE) == ("normal", 0)  # 20 %
    assert zone_of(104.0, TORQUE) == ("info", 1)  # 26,7 %
    assert zone_of(110.0, TORQUE) == ("warning", 1)  # 66,7 %
    assert zone_of(115.0, TORQUE) == ("warning", 1)  # exactly at the limit: still allowed
    assert zone_of(116.0, TORQUE) == ("critical", 1)  # beyond max


def test_zones_downwards():
    assert zone_of(96.0, TORQUE) == ("info", -1)  # 26,7 %
    assert zone_of(90.0, TORQUE) == ("warning", -1)  # 66,7 %
    assert zone_of(84.0, TORQUE) == ("critical", -1)  # below min


def test_asymmetric_angle_window_counts_each_side_separately():
    # A-FS-23 angle: limits 5-120°, August median 58,4° -> up 61,6°, down 53,4°.
    angle = ZoneConfig(center=58.4, low=5.0, high=120.0, info_pct=25.0, warning_pct=60.0)

    # Wave 2: median 78,9° -> (78,9 - 58,4) / 61,6 = 33 % -> info, raised.
    assert zone_of(78.9, angle) == ("info", 1)
    assert position_pct(78.9, angle) == pytest.approx(33.28, abs=0.01)


def test_default_centre_torque_is_the_middle_of_the_limits():
    assert default_center("torque", low=85.0, high=115.0, reference_median=100.3) == (100.0, "midpoint")


def test_default_centre_angle_is_the_august_median():
    assert default_center("angle", low=10.0, high=200.0, reference_median=15.8) == (15.8, "reference_median")


def test_default_centre_angle_without_reference_falls_back_to_the_middle():
    assert default_center("angle", low=10.0, high=200.0, reference_median=None) == (105.0, "midpoint")
