"""Alarm logic without the database: bundling findings and reconciling them with stored alarms.

Management change (T+5:00, data/05_Management_Changes.md): too many single messages; related
events are bundled and prioritised by severity. Design guideline §12: no long series of nearly
identical alarms. Lernleitfaden 07: an ongoing anomaly is not reported again as a new alarm.
"""

from datetime import date

from app.services.alarms import group_findings, reconcile
from app.services.change_detection import ChangeFinding, Onset

STATIONS = {"A-FS-21": "120", "A-FS-22": "120", "A-FS-23": "120", "A-FS-24": "120", "A-FS-8": "50"}


def shift(point, delta, severity="warning", metric="angle"):
    return ChangeFinding(
        kind="mean_shift", group=point, metric=metric, severity=severity, params={"delta": delta, "current_n": 100}
    )


def spread(point, severity="warning", metric="angle"):
    return ChangeFinding(kind="spread_increase", group=point, metric=metric, severity=severity, params={"ratio": 1.8})


def rework(point, severity="critical"):
    return ChangeFinding(kind="rework_increase", group=point, metric="rework", severity=severity, params={"factor": 4.4})


ONGOING = Onset(started=date(2026, 9, 2), detected=date(2026, 9, 4), periods=3)
LATER = Onset(started=date(2026, 9, 3), detected=date(2026, 9, 4), periods=2)
ONE_DAY = Onset(started=date(2026, 9, 4), detected=date(2026, 9, 4), periods=1)


def test_all_findings_of_one_station_become_one_alarm():
    # Nacharbeit an A-FS-21/22 und Winkel an A-FS-23: dieselbe Station, ein Ereignis.
    findings = [(rework("A-FS-22"), ONGOING), (rework("A-FS-21"), ONGOING), (shift("A-FS-23", 15.5), LATER)]

    [candidate] = group_findings(findings, STATIONS)

    assert candidate.key == "120"
    assert candidate.screw_point_ids == ["A-FS-21", "A-FS-22", "A-FS-23"]
    assert candidate.severity == "critical"  # the worst finding decides
    assert candidate.onset_started == date(2026, 9, 2)
    assert [(f["kind"], f["metric"], f["screw_point_ids"]) for f in candidate.findings] == [
        ("rework_increase", "rework", ["A-FS-21", "A-FS-22"]),
        ("mean_shift", "angle", ["A-FS-23"]),
    ]
    # Headline = first (most important) finding.
    assert (candidate.kind, candidate.metric) == ("rework_increase", "rework")


def test_findings_are_ordered_by_severity_then_affected_points():
    findings = [(spread("A-FS-24"), ONGOING), (shift("A-FS-21", 10, "critical"), ONGOING), (shift("A-FS-22", 10), ONGOING), (shift("A-FS-23", 10), ONGOING)]

    [candidate] = group_findings(findings, STATIONS)

    assert [(f["kind"], f["severity"], len(f["screw_point_ids"])) for f in candidate.findings] == [
        ("mean_shift", "critical", 3),
        ("spread_increase", "warning", 1),
    ]


def test_same_kind_in_opposite_directions_stays_two_findings_of_one_alarm():
    findings = [(shift("A-FS-21", 10), ONGOING), (shift("A-FS-22", -10), ONGOING)]

    [candidate] = group_findings(findings, STATIONS)

    assert sorted(f["direction"] for f in candidate.findings) == [-1, 1]


def test_different_stations_stay_separate_alarms():
    findings = [(shift("A-FS-8", 10), ONGOING), (shift("A-FS-23", 10), ONGOING)]

    assert sorted(c.key for c in group_findings(findings, STATIONS)) == ["120", "50"]


def test_a_finding_that_is_over_is_no_alarm():
    assert group_findings([(shift("A-FS-23", 15), None)], STATIONS) == []


def test_a_single_day_warning_is_no_alarm_yet():
    # Warnungen erst nach Bestätigung: 2 auffällige Tage in Folge. Bis dahin nur ein Befund.
    assert group_findings([(shift("A-FS-23", 10, "warning"), ONE_DAY)], STATIONS) == []


def test_a_critical_finding_is_an_alarm_from_the_first_day():
    # Kritisch geht sofort raus (Team-Entscheidung 27.11.).
    [candidate] = group_findings([(rework("A-FS-21", "critical"), ONE_DAY)], STATIONS)

    assert (candidate.key, candidate.severity) == ("120", "critical")


def test_an_unconfirmed_warning_does_not_join_a_critical_alarm():
    # Ein noch unbestätigter 1-Tages-Befund wird erst nach dem 2. Tag Teil des Alarms.
    [candidate] = group_findings(
        [(rework("A-FS-21", "critical"), ONE_DAY), (shift("A-FS-23", 10, "warning"), ONE_DAY)], STATIONS
    )

    assert [f["kind"] for f in candidate.findings] == ["rework_increase"]


def test_reconcile_creates_updates_and_resolves_per_station():
    candidates = group_findings([(shift("A-FS-23", 15), ONGOING), (spread("A-FS-8"), ONGOING)], STATIONS)

    plan = reconcile({"120": 7, "60": 9}, candidates)

    assert [c.key for c in plan.create] == ["50"]
    assert [(alarm_id, c.key) for alarm_id, c in plan.update] == [(7, "120")]
    assert plan.resolve == [9]


def test_reconcile_without_findings_resolves_everything_active():
    plan = reconcile({"120": 7}, [])

    assert (plan.create, plan.update, plan.resolve) == ([], [], [7])
