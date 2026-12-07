"""Persistent alarms from findings (TASK.md M8/M14, design guideline §12).

Rules (team decision 27.11., documented in TASK.md question 13):
- All ongoing findings at one station become ONE alarm (an event) with the list of its findings
  and affected screw points (management change T+5:00: bundle related events; §12). The
  headline is the most important finding: severity, then number of screw points, then kind.
- Alarm quality: a critical finding becomes an alarm (and a message) on its first day; a warning
  only after at least 2 deviating days in a row. Until then it is only a finding.
- A finding only counts while it is ongoing: the latest day with at least 5 cases still deviates
  (mean shift) or still spreads at least 1.5 times as much as the reference (spread increase).
- An alarm that is still found is updated, never created again (Lernleitfaden 07: ongoing
  anomalies are not reported as new alarms). Its status (open / acknowledged) stays.
- An active alarm that is no longer found is resolved automatically. If the problem comes back,
  that is a new alarm (a new episode with its own start).
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alarm
from app.services.analysis import REFERENCE_BATCH, Filters, find_changes, natural_key
from app.services.dataset import get_dataset
from app.services.change_detection import ChangeFinding, Onset
from app.services.notifications import notify_alarms

AlarmKey = str  # station: one alarm (event) per station
ACTIVE = ("open", "acknowledged")
SEVERITY_ORDER = {"info": 0, "warning": 1, "critical": 2}
# Order within an alarm at equal severity and size: a rising rework rate hits production first.
KIND_ORDER = {"rework_increase": 0, "mean_shift": 1, "spread_increase": 2}
ZONES = ["normal", "info", "warning", "critical"]
MIN_PERIODS = 2  # warnings: alarm only after at least 2 deviating days in a row (alarm quality)


@dataclass
class AlarmCandidate:
    station: str
    severity: str
    screw_point_ids: list[str]
    onset_started: date | None
    onset_detected: date | None
    findings: list[dict]  # most important first; each: kind, metric, direction, severity, ...

    @property
    def key(self) -> AlarmKey:
        return self.station

    @property
    def headline(self) -> dict:
        return self.findings[0]

    @property
    def kind(self) -> str:
        return self.headline["kind"]

    @property
    def metric(self) -> str:
        return self.headline["metric"]

    @property
    def direction(self) -> int:
        return self.headline["direction"]

    @property
    def details(self) -> dict[str, dict]:
        return self.headline["details"]


@dataclass
class Plan:
    create: list[AlarmCandidate]
    update: list[tuple[int, AlarmCandidate]]
    resolve: list[int]


def _direction(finding: ChangeFinding) -> int:
    if finding.kind == "mean_shift":
        return 1 if finding.params["delta"] > 0 else -1
    return 1


def _importance(entry: dict) -> tuple:
    return (-SEVERITY_ORDER[entry["severity"]], -len(entry["screw_point_ids"]), KIND_ORDER[entry["kind"]], entry["metric"])


def group_findings(
    findings: Iterable[tuple[ChangeFinding, Onset | None]], stations: dict[str, str]
) -> list[AlarmCandidate]:
    """Bundle the ongoing findings into one candidate per station (management change T+5:00).

    Inside a station, findings of the same kind, metric and direction are one entry with all its
    screw points. Findings that are over (no onset) and warnings of only one day are left out.
    """
    entries: dict[tuple, list[tuple[ChangeFinding, Onset]]] = defaultdict(list)
    for finding, onset in findings:
        if onset is None:
            continue  # over: the latest day with enough cases is back to normal
        if finding.severity == "info":
            continue  # harmless, inside the tolerance: shown as a finding, no alarm, no message
        if finding.severity != "critical" and onset.periods < MIN_PERIODS:
            continue  # a warning waits for confirmation; critical findings alarm at once
        station = stations.get(finding.group, "?")
        entries[(station, finding.kind, finding.metric, _direction(finding))].append((finding, onset))

    by_station: dict[str, list[dict]] = defaultdict(list)
    for (station, kind, metric, direction), members in entries.items():
        by_station[station].append(
            {
                "kind": kind,
                "metric": metric,
                "direction": direction,
                "severity": max((f.severity for f, _ in members), key=SEVERITY_ORDER.__getitem__),
                "zone": max((f.zone for f, _ in members), key=lambda z: ZONES.index(z) if z else -1),
                "screw_point_ids": sorted((f.group for f, _ in members), key=natural_key),
                "onset_started": min(o.started for _, o in members).isoformat(),
                "onset_detected": max(o.detected for _, o in members).isoformat(),
                "periods": max(o.periods for _, o in members),
                "details": {f.group: f.params for f, _ in members},
            }
        )

    candidates = []
    for station, station_entries in by_station.items():
        station_entries.sort(key=_importance)
        points = {p for e in station_entries for p in e["screw_point_ids"]}
        candidates.append(
            AlarmCandidate(
                station=station,
                severity=max((e["severity"] for e in station_entries), key=SEVERITY_ORDER.__getitem__),
                screw_point_ids=sorted(points, key=natural_key),
                onset_started=date.fromisoformat(min(e["onset_started"] for e in station_entries)),
                onset_detected=date.fromisoformat(max(e["onset_detected"] for e in station_entries)),
                findings=station_entries,
            )
        )
    return candidates


def reconcile(active: dict[AlarmKey, int], candidates: list[AlarmCandidate]) -> Plan:
    """Compare the current candidates with the active alarms (key -> alarm id)."""
    found = {c.key for c in candidates}
    return Plan(
        create=[c for c in candidates if c.key not in active],
        update=[(active[c.key], c) for c in candidates if c.key in active],
        resolve=[alarm_id for key, alarm_id in active.items() if key not in found],
    )


@dataclass
class EvaluationResult:
    created: int
    updated: int
    resolved: int
    active: int
    escalated: int = 0
    notifications_sent: int = 0
    notification_errors: int = 0


def stations_of_screw_points(db: Session) -> dict[str, str]:
    """Station per screw point (constant per screw point in August, TASK.md)."""
    pairs = get_dataset(db).first[["screw_point_id", "station"]].drop_duplicates()
    return {str(point): str(station) for point, station in pairs.itertuples(index=False)}


def evaluate_alarms(db: Session, reference: Filters, now: datetime | None = None) -> EvaluationResult:
    """Find the current changes (new data against the reference) and update the stored alarms."""
    now = now or datetime.now(UTC)
    candidates = group_findings(find_changes(db, Filters(), reference), stations_of_screw_points(db))
    active = {a.id: a for a in db.scalars(select(Alarm).where(Alarm.status.in_(ACTIVE)))}
    plan = reconcile({a.station: a.id for a in active.values()}, candidates)

    created = []
    for c in plan.create:
        created.append(
            Alarm(
                kind=c.kind,
                metric=c.metric,
                station=c.station,
                direction=c.direction,
                severity=c.severity,
                screw_point_ids=c.screw_point_ids,
                details=c.details,
                findings=c.findings,
                onset_started=c.onset_started,
                onset_detected=c.onset_detected,
                detected_at=now,
                last_evaluated_at=now,
            )
        )
    db.add_all(created)
    escalated = []
    for alarm_id, c in plan.update:
        alarm = active[alarm_id]
        if SEVERITY_ORDER[c.severity] > SEVERITY_ORDER[alarm.severity]:
            escalated.append(alarm)  # warning -> critical: worth a message
        alarm.kind, alarm.metric, alarm.direction = c.kind, c.metric, c.direction
        alarm.severity = c.severity
        alarm.screw_point_ids = c.screw_point_ids
        alarm.details = c.details
        alarm.findings = c.findings
        alarm.onset_started = alarm.onset_started or c.onset_started  # the start of the episode stays
        alarm.onset_detected = c.onset_detected
        alarm.last_evaluated_at = now
    for alarm_id in plan.resolve:
        alarm = active[alarm_id]
        alarm.status = "resolved"
        alarm.resolved_at = now
        alarm.last_evaluated_at = now
    db.commit()
    # After the commit: a failing channel cannot undo the alarms. Messages only for new alarms and
    # for escalations to critical (management change: fewer, prioritised messages).
    sent, errors = notify_alarms(db, created, escalated)
    return EvaluationResult(
        created=len(plan.create),
        updated=len(plan.update),
        resolved=len(plan.resolve),
        active=len(plan.create) + len(plan.update),
        escalated=len(escalated),
        notifications_sent=sent,
        notification_errors=errors,
    )


INFLUENCE_FIELDS = ("station_plc", "description", "product_variant", "fixture_carrier")


def possible_influences(db: Session, screw_point_ids: list[str]) -> list[dict]:
    """Facts, not causes: values in the new data that the reference never had (e.g. B13).

    Per field: station_plc, description (master data), product_variant, fixture_carrier.
    """
    influences = []
    rows = get_dataset(db).rows
    rows = rows[rows["screw_point_id"].isin(screw_point_ids).to_numpy()]
    in_reference = (rows["ingestion_batch"] == REFERENCE_BATCH).to_numpy()
    for name in INFLUENCE_FIELDS:
        reference = set(rows.loc[in_reference, name].astype(str))
        current = set(rows.loc[~in_reference, name].astype(str))
        new = sorted(current - reference, key=natural_key)
        if new:
            influences.append({"field": name, "values": new})
    return influences
