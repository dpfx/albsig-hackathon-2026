"""Persistent alarms from findings (TASK.md M8/M14, design guideline §12).

Rules (team decision 27.11., documented in TASK.md question 13; episodes 07.12.):
- All findings at one station whose episodes overlap in time (up to MAX_GAP_DAYS apart) become
  ONE alarm (an event) with the list of its findings and affected screw points (management change
  T+5:00: bundle related events; §12). The headline is the most important finding: severity,
  then number of screw points, then kind.
- Alarm quality: a critical finding becomes an alarm (and a message) on its first day; a warning
  only after at least 2 deviating days. Until then it is only a finding.
- The whole new data is searched, not only the latest day: an episode that began and ended inside
  one delivery (waves 5/6 are a month each) is stored once as an alarm that is already resolved,
  without a message, so the history is complete. It is recognised by station and overlapping
  period and never stored twice.
- An alarm that is still found is updated, never created again (Lernleitfaden 07: ongoing
  anomalies are not reported as new alarms). Its status (open / acknowledged) stays.
- An active alarm whose episode is over (the latest day with enough cases is normal again) is
  resolved automatically. If the problem comes back later, that is a new alarm (a new episode with
  its own start).
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alarm
from app.services.analysis import REFERENCE_BATCH, Filters, find_changes, natural_key
from app.services.carriers import conspicuous_groups
from app.services.dataset import get_dataset
from app.services.change_detection import ChangeFinding, Onset
from app.services.notifications import notify_alarms

AlarmKey = str  # station: one alarm (event) per station
ACTIVE = ("open", "acknowledged")
SEVERITY_ORDER = {"info": 0, "warning": 1, "critical": 2}
# Order within an alarm at equal severity and size: a rising rework rate hits production first.
KIND_ORDER = {"carrier_anomaly": 0, "rework_increase": 1, "mean_shift": 2, "spread_increase": 3}
ZONES = ["normal", "info", "warning", "critical"]
MIN_PERIODS = 2  # warnings: alarm only after at least 2 deviating days in a row (alarm quality)
MAX_GAP_DAYS = 2  # episodes of one station at most this many days apart are one event


@dataclass
class AlarmCandidate:
    station: str
    ongoing: bool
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
    create: list[AlarmCandidate]  # ongoing -> open alarm with message; over -> stored as resolved
    update: list[tuple[int, AlarmCandidate]]  # still ongoing (or a stored past episode, refreshed)
    resolve: list[int]  # active alarms whose episode is over (or no longer found)
    refresh: list[tuple[int, AlarmCandidate]] = field(default_factory=list)  # resolving ones: new numbers


@dataclass
class StoredAlarm:
    id: int
    station: str
    active: bool  # open or acknowledged
    started: date | None
    detected: date | None

    def overlaps(self, candidate: AlarmCandidate) -> bool:
        if self.station != candidate.station or self.started is None or self.detected is None:
            return False
        gap = timedelta(days=MAX_GAP_DAYS + 1)
        return self.started <= candidate.onset_detected + gap and candidate.onset_started <= self.detected + gap


def _direction(finding: ChangeFinding) -> int:
    if finding.kind == "mean_shift":
        return 1 if finding.params["delta"] > 0 else -1
    return 1


def _importance(entry: dict) -> tuple:
    return (-SEVERITY_ORDER[entry["severity"]], -len(entry["screw_point_ids"]), KIND_ORDER[entry["kind"]], entry["metric"])


def _bundle(station: str, members: list[tuple[ChangeFinding, Onset]]) -> AlarmCandidate:
    """One alarm candidate from the findings of one station and period.

    Findings of the same kind, metric, direction and context (carrier) are one entry with all its
    screw points.
    """
    entries: dict[tuple, list[tuple[ChangeFinding, Onset]]] = defaultdict(list)
    for finding, onset in members:
        context = tuple(sorted(finding.context.items()))
        entries[(finding.kind, finding.metric, _direction(finding), context)].append((finding, onset))
    station_entries = [
        {
            "kind": kind,
            "metric": metric,
            "direction": direction,
            "severity": max((f.severity for f, _ in group), key=SEVERITY_ORDER.__getitem__),
            "zone": max((f.zone for f, _ in group), key=lambda z: ZONES.index(z) if z else -1),
            "screw_point_ids": sorted({f.group for f, _ in group}, key=natural_key),
            "onset_started": min(o.started for _, o in group).isoformat(),
            "onset_detected": max(o.detected for _, o in group).isoformat(),
            "periods": max(o.periods for _, o in group),
            "ongoing": any(o.ongoing for _, o in group),
            "details": {f.group: f.params for f, _ in group},
            "context": dict(context),
        }
        for (kind, metric, direction, context), group in entries.items()
    ]
    station_entries.sort(key=_importance)
    points = {p for e in station_entries for p in e["screw_point_ids"]}
    return AlarmCandidate(
        station=station,
        ongoing=any(o.ongoing for _, o in members),
        severity=max((e["severity"] for e in station_entries), key=SEVERITY_ORDER.__getitem__),
        screw_point_ids=sorted(points, key=natural_key),
        onset_started=min(o.started for _, o in members),
        onset_detected=max(o.detected for _, o in members),
        findings=station_entries,
    )


def group_findings(
    findings: Iterable[tuple[ChangeFinding, Onset | None]], stations: dict[str, str]
) -> list[AlarmCandidate]:
    """Bundle the findings into one candidate per station and period (management change T+5:00).

    Findings without an episode (None), info findings and warnings of only one day are left out.
    At one station, episodes at most MAX_GAP_DAYS apart belong to one event. Oldest event first.
    """
    by_station: dict[str, list[tuple[ChangeFinding, Onset]]] = defaultdict(list)
    for finding, onset in findings:
        if onset is None:
            continue  # over: the latest day with enough cases is back to normal
        if finding.severity == "info":
            continue  # harmless, inside the tolerance: shown as a finding, no alarm, no message
        if finding.severity != "critical" and onset.periods < MIN_PERIODS:
            continue  # a warning waits for confirmation; critical findings alarm at once
        by_station[stations.get(finding.group, "?")].append((finding, onset))

    candidates = []
    gap = timedelta(days=MAX_GAP_DAYS + 1)
    for station, members in by_station.items():
        members.sort(key=lambda m: m[1].started)
        cluster: list[tuple[ChangeFinding, Onset]] = []
        end: date | None = None
        for finding, onset in members:
            if cluster and onset.started > end + gap:
                candidates.append(_bundle(station, cluster))
                cluster = []
            end = onset.detected if not cluster else max(end, onset.detected)
            cluster.append((finding, onset))
        candidates.append(_bundle(station, cluster))
    return sorted(candidates, key=lambda c: (c.onset_started, natural_key(c.station)))


def reconcile(stored: list[StoredAlarm], candidates: list[AlarmCandidate]) -> Plan:
    """Compare the candidates with the stored alarms.

    An ongoing candidate continues the active alarm of its station. A past candidate belongs to
    the stored alarm whose period overlaps it (resolved if it was still active); only if there is
    none it is new. Active alarms without a candidate are resolved.
    """
    plan = Plan(create=[], update=[], resolve=[])
    used: set[int] = set()
    for c in candidates:
        if c.ongoing:
            match = next((a for a in stored if a.active and a.station == c.station and a.id not in used), None)
        else:
            match = next((a for a in stored if a.id not in used and a.overlaps(c)), None)
        if match is None:
            plan.create.append(c)
            continue
        used.add(match.id)
        if match.active and not c.ongoing:
            plan.resolve.append(match.id)
            plan.refresh.append((match.id, c))
        else:
            plan.update.append((match.id, c))
    plan.resolve.extend(a.id for a in stored if a.active and a.id not in used)
    return plan


@dataclass
class EvaluationResult:
    created: int
    updated: int
    resolved: int
    active: int
    recorded: int = 0  # past episodes stored as already resolved alarms (no message)
    escalated: int = 0
    notifications_sent: int = 0
    notification_errors: int = 0


def stations_of_screw_points(db: Session) -> dict[str, str]:
    """Station per screw point (constant per screw point in August, TASK.md)."""
    pairs = get_dataset(db).first[["screw_point_id", "station"]].drop_duplicates()
    return {str(point): str(station) for point, station in pairs.itertuples(index=False)}


def _apply(alarm: Alarm, c: AlarmCandidate, now: datetime) -> None:
    alarm.kind, alarm.metric, alarm.direction = c.kind, c.metric, c.direction
    alarm.severity = c.severity
    alarm.screw_point_ids = c.screw_point_ids
    alarm.details = c.details
    alarm.findings = c.findings
    alarm.onset_started = min(filter(None, (alarm.onset_started, c.onset_started)))  # the start stays
    alarm.onset_detected = c.onset_detected
    alarm.last_evaluated_at = now


def evaluate_alarms(db: Session, reference: Filters, now: datetime | None = None) -> EvaluationResult:
    """Find the changes in the new data (all episodes against the reference) and update the
    stored alarms."""
    now = now or datetime.now(UTC)
    candidates = group_findings(find_changes(db, Filters(), reference), stations_of_screw_points(db))
    alarms = {a.id: a for a in db.scalars(select(Alarm))}
    stored = [
        StoredAlarm(a.id, a.station, a.status in ACTIVE, a.onset_started, a.onset_detected) for a in alarms.values()
    ]
    plan = reconcile(stored, candidates)

    created, recorded = [], []
    for c in plan.create:
        alarm = Alarm(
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
        if not c.ongoing:
            alarm.status, alarm.resolved_at = "resolved", now
        (created if c.ongoing else recorded).append(alarm)
    db.add_all(created + recorded)
    escalated = []
    for alarm_id, c in plan.update:
        alarm = alarms[alarm_id]
        if alarm.status in ACTIVE and SEVERITY_ORDER[c.severity] > SEVERITY_ORDER[alarm.severity]:
            escalated.append(alarm)  # warning -> critical: worth a message
        _apply(alarm, c, now)
    for alarm_id, c in plan.refresh:
        _apply(alarms[alarm_id], c, now)
    for alarm_id in plan.resolve:
        alarm = alarms[alarm_id]
        alarm.status = "resolved"
        alarm.resolved_at = now
        alarm.last_evaluated_at = now
    db.commit()
    # After the commit: a failing channel cannot undo the alarms. Messages only for new ongoing
    # alarms and for escalations to critical (management change: fewer, prioritised messages).
    sent, errors = notify_alarms(db, created, escalated)
    updated_active = sum(1 for alarm_id, _ in plan.update if alarms[alarm_id].status in ACTIVE)
    return EvaluationResult(
        created=len(created),
        updated=updated_active,
        resolved=len(plan.resolve),
        active=len(created) + updated_active,
        recorded=len(recorded),
        escalated=len(escalated),
        notifications_sent=sent,
        notification_errors=errors,
    )


# Master data only: new variants and carriers are normal (real data: about 250 new variants);
# carriers/variants that stand out come from conspicuous_groups() by their rework rate.
INFLUENCE_FIELDS = ("station_plc", "description")


def possible_influences(db: Session, screw_point_ids: list[str]) -> list[dict]:
    """Facts, not causes: values in the new data that the reference never had (e.g. B13).

    Per field: station_plc, description (master data).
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


def alarm_groups(db: Session, screw_point_ids: list[str], started: date | None, detected: date | None) -> list[dict]:
    """Conspicuous carriers/variants among the cases of the alarm's screw points and period."""
    cases = get_dataset(db).cases
    mask = cases["screw_point_id"].isin(screw_point_ids).to_numpy()
    if started is not None:
        mask = mask & (cases["day"] >= pd.Timestamp(started)).to_numpy()
    if detected is not None:
        mask = mask & (cases["day"] <= pd.Timestamp(detected)).to_numpy()
    return conspicuous_groups(cases[mask])
