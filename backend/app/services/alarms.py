"""Persistent alarms from findings (TASK.md M8/M14, design guideline §12).

Rules (team decision 27.11., documented in TASK.md question 13):
- Findings of the same kind, metric and direction at the same station become ONE alarm with the
  list of affected screw points (related events combined, §12; e.g. A-FS-23 + A-FS-24, B14).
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

from app.events import on_import_finished
from app.models import Alarm, ImportRun, ScrewResult
from app.services.analysis import REFERENCE_BATCH, Filters, find_changes, natural_key
from app.services.change_detection import ChangeFinding, Onset
from app.services.notifications import notify_new_alarms

AlarmKey = tuple[str, str, str, int]  # kind, metric, station, direction
ACTIVE = ("open", "acknowledged")
SEVERITY_ORDER = {"warning": 1, "critical": 2}


@dataclass
class AlarmCandidate:
    kind: str
    metric: str
    station: str
    direction: int  # +1 rising, -1 falling (a spread increase is always +1)
    severity: str
    screw_point_ids: list[str]
    onset_started: date | None
    onset_detected: date | None
    details: dict[str, dict] = field(default_factory=dict)  # per screw point: finding params

    @property
    def key(self) -> AlarmKey:
        return (self.kind, self.metric, self.station, self.direction)


@dataclass
class Plan:
    create: list[AlarmCandidate]
    update: list[tuple[int, AlarmCandidate]]
    resolve: list[int]


def _direction(finding: ChangeFinding) -> int:
    if finding.kind == "mean_shift":
        return 1 if finding.params["delta"] > 0 else -1
    return 1


def group_findings(
    findings: Iterable[tuple[ChangeFinding, Onset | None]], stations: dict[str, str]
) -> list[AlarmCandidate]:
    grouped: dict[AlarmKey, list[tuple[ChangeFinding, Onset | None]]] = defaultdict(list)
    for finding, onset in findings:
        if onset is None:
            continue  # over: the latest day with enough cases is back to normal
        key = (finding.kind, finding.metric, stations.get(finding.group, "?"), _direction(finding))
        grouped[key].append((finding, onset))

    candidates = []
    for (kind, metric, station, direction), members in grouped.items():
        onsets = [o for _, o in members if o is not None]
        candidates.append(
            AlarmCandidate(
                kind=kind,
                metric=metric,
                station=station,
                direction=direction,
                severity=max((f.severity for f, _ in members), key=SEVERITY_ORDER.__getitem__),
                screw_point_ids=sorted((f.group for f, _ in members), key=natural_key),
                onset_started=min((o.started for o in onsets), default=None),
                onset_detected=max((o.detected for o in onsets), default=None),
                details={f.group: f.params for f, _ in members},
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
    notifications_sent: int = 0
    notification_errors: int = 0


def stations_of_screw_points(db: Session) -> dict[str, str]:
    """Station per screw point (constant per screw point in August, TASK.md)."""
    return dict(db.execute(select(ScrewResult.screw_point_id, ScrewResult.station).distinct()).all())


def evaluate_alarms(db: Session, reference: Filters, now: datetime | None = None) -> EvaluationResult:
    """Find the current changes (new data against the reference) and update the stored alarms."""
    now = now or datetime.now(UTC)
    candidates = group_findings(find_changes(db, Filters(), reference), stations_of_screw_points(db))
    active = {a.id: a for a in db.scalars(select(Alarm).where(Alarm.status.in_(ACTIVE)))}
    plan = reconcile({(a.kind, a.metric, a.station, a.direction): a.id for a in active.values()}, candidates)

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
                onset_started=c.onset_started,
                onset_detected=c.onset_detected,
                detected_at=now,
                last_evaluated_at=now,
            )
        )
    db.add_all(created)
    for alarm_id, c in plan.update:
        alarm = active[alarm_id]
        alarm.severity = c.severity
        alarm.screw_point_ids = c.screw_point_ids
        alarm.details = c.details
        alarm.onset_started = alarm.onset_started or c.onset_started  # the start of the episode stays
        alarm.onset_detected = c.onset_detected
        alarm.last_evaluated_at = now
    for alarm_id in plan.resolve:
        alarm = active[alarm_id]
        alarm.status = "resolved"
        alarm.resolved_at = now
        alarm.last_evaluated_at = now
    db.commit()
    # After the commit: a failing channel cannot undo the alarms. Only new alarms are sent.
    sent, errors = notify_new_alarms(db, created)
    return EvaluationResult(
        created=len(plan.create),
        updated=len(plan.update),
        resolved=len(plan.resolve),
        active=len(plan.create) + len(plan.update),
        notifications_sent=sent,
        notification_errors=errors,
    )


@on_import_finished
def evaluate_after_import(db: Session, run: ImportRun) -> None:
    """Listener (app/events.py): evaluate the alarms after every import that added rows.

    A rejected file (run.error) or a file with only duplicates adds nothing new to evaluate.
    """
    if run.error is None and run.rows_inserted > 0:
        evaluate_alarms(db, Filters())


INFLUENCE_FIELDS = ("station_plc", "description", "product_variant", "fixture_carrier")


def possible_influences(db: Session, screw_point_ids: list[str]) -> list[dict]:
    """Facts, not causes: values in the new data that the reference never had (e.g. B13).

    Per field: station_plc, description (master data), product_variant, fixture_carrier.
    """
    influences = []
    for name in INFLUENCE_FIELDS:
        column = getattr(ScrewResult, name)
        base = select(column).where(ScrewResult.screw_point_id.in_(screw_point_ids)).distinct()
        reference = set(db.scalars(base.where(ScrewResult.ingestion_batch == REFERENCE_BATCH)))
        current = set(db.scalars(base.where(ScrewResult.ingestion_batch != REFERENCE_BATCH)))
        new = sorted(current - reference, key=natural_key)
        if new:
            influences.append({"field": name, "values": new})
    return influences
