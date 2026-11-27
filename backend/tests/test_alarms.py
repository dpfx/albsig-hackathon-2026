"""Alarm logic without the database: grouping findings and reconciling them with stored alarms.

Design guideline §12: related events are combined; no long series of nearly identical alarms.
Lernleitfaden 07: an ongoing anomaly is not reported again as a new alarm.
"""

from datetime import date

from app.services.alarms import group_findings, reconcile
from app.services.change_detection import ChangeFinding, Onset

STATIONS = {"A-FS-21": "120", "A-FS-22": "120", "A-FS-23": "120", "A-FS-24": "120", "A-FS-8": "50"}


def shift(point, delta, severity="warning", metric="angle"):
    return ChangeFinding(
        kind="mean_shift", group=point, metric=metric, severity=severity, params={"delta": delta, "current_n": 100}
    )


def spread(point, severity="warning"):
    return ChangeFinding(kind="spread_increase", group=point, metric="angle", severity=severity, params={"ratio": 1.8})


ONGOING = Onset(started=date(2026, 9, 2), detected=date(2026, 9, 4), periods=3)


def test_same_kind_metric_and_direction_at_one_station_become_one_alarm():
    # B14: A-FS-23 und A-FS-24 verändern sich gemeinsam.
    findings = [(shift("A-FS-24", 16.4, "critical"), ONGOING), (shift("A-FS-23", 15.5), ONGOING)]

    [candidate] = group_findings(findings, STATIONS)

    assert candidate.key == ("mean_shift", "angle", "120", 1)
    assert candidate.screw_point_ids == ["A-FS-23", "A-FS-24"]
    assert candidate.severity == "critical"  # the worst finding decides
    assert set(candidate.details) == {"A-FS-23", "A-FS-24"}
    assert candidate.onset_started == date(2026, 9, 2)


def test_opposite_directions_stay_separate_alarms():
    findings = [(shift("A-FS-21", 10), ONGOING), (shift("A-FS-22", -10), ONGOING)]

    keys = sorted(c.key for c in group_findings(findings, STATIONS))

    assert keys == [("mean_shift", "angle", "120", -1), ("mean_shift", "angle", "120", 1)]


def test_different_stations_stay_separate_alarms():
    findings = [(shift("A-FS-8", 10), ONGOING), (shift("A-FS-23", 10), ONGOING)]

    assert len(group_findings(findings, STATIONS)) == 2


def test_mean_shift_that_is_no_longer_ongoing_is_not_a_candidate():
    # No onset = the latest day is back to normal: the shift is over, no alarm.
    assert group_findings([(shift("A-FS-23", 15), None)], STATIONS) == []


def test_spread_increase_counts_while_the_latest_day_still_spreads():
    [candidate] = group_findings([(spread("A-FS-8"), ONGOING)], STATIONS)

    assert candidate.key == ("spread_increase", "angle", "50", 1)
    assert candidate.onset_started == date(2026, 9, 2)


def test_spread_increase_that_is_over_is_not_a_candidate():
    # Ein einzelner schlechter Tag soll den Alarm nicht wochenlang offen halten.
    assert group_findings([(spread("A-FS-8"), None)], STATIONS) == []


def test_reconcile_creates_updates_and_resolves():
    candidates = group_findings(
        [(shift("A-FS-23", 15), ONGOING), (spread("A-FS-8"), ONGOING)], STATIONS
    )
    active = {("mean_shift", "angle", "120", 1): 7, ("mean_shift", "torque", "50", 1): 9}

    plan = reconcile(active, candidates)

    assert [c.key for c in plan.create] == [("spread_increase", "angle", "50", 1)]
    assert [(alarm_id, c.key) for alarm_id, c in plan.update] == [(7, ("mean_shift", "angle", "120", 1))]
    assert plan.resolve == [9]


def test_reconcile_without_findings_resolves_everything_active():
    plan = reconcile({("mean_shift", "angle", "120", 1): 7}, [])

    assert (plan.create, plan.update, plan.resolve) == ([], [], [7])
