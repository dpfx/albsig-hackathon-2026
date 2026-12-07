"""Persistent alarms. The rules live in app/services/alarms.py; these routes stay thin."""

from datetime import UTC, date, datetime

from fastapi import APIRouter
from sqlalchemy import case, func, select

from app.db import DbSession
from app.errors import api_error
from app.models import Alarm
from app.schemas import AlarmDetailOut, AlarmOut, AlarmUpdate, ApiError, ErrorCode, EvaluationOut
from app.services.alarms import alarm_groups, evaluate_alarms, possible_influences
from app.services.analysis import Filters, other_programs, reference_filters

router = APIRouter(prefix="/alarms", tags=["alarms"])

NOT_FOUND = {404: {"model": ApiError, "description": "Alarm nicht gefunden."}}


def get_alarm_or_404(db, alarm_id: int) -> Alarm:
    alarm = db.get(Alarm, alarm_id)
    if alarm is None:
        raise api_error(404, ErrorCode.ALARM_NOT_FOUND, "Alarm nicht gefunden.", alarm_id=alarm_id)
    return alarm


@router.post("/evaluate", response_model=EvaluationOut)
def evaluate(db: DbSession, reference_from: date | None = None, reference_to: date | None = None):
    """Compare the new data (everything outside the August reference) with the reference and
    create, update or resolve alarms. Safe to call repeatedly, e.g. after every data wave."""
    return evaluate_alarms(db, reference_filters(Filters(), reference_from, reference_to))


@router.get("", response_model=list[AlarmOut])
def list_alarms(db: DbSession, status: str | None = None, severity: str | None = None):
    """Alarms in priority order (management change T+5:00): active before resolved, critical
    before warning, more affected screw points first, longer lasting first, newest first.
    Optional filter by status/severity."""
    query = select(Alarm).order_by(
        case((Alarm.status == "resolved", 1), else_=0),
        case((Alarm.severity == "critical", 0), else_=1),
        func.json_array_length(Alarm.screw_point_ids).desc(),
        (Alarm.onset_detected - Alarm.onset_started).desc().nulls_last(),
        Alarm.detected_at.desc(),
        Alarm.id.desc(),
    )
    if status:
        query = query.where(Alarm.status == status)
    if severity:
        query = query.where(Alarm.severity == severity)
    return db.scalars(query).all()


@router.get("/{alarm_id}", response_model=AlarmDetailOut, responses=NOT_FOUND)
def get_alarm(alarm_id: int, db: DbSession):
    """One alarm with its possible influences (facts from the data, not causes) and new
    measurements with other limits (another screw program, not compared)."""
    alarm = get_alarm_or_404(db, alarm_id)
    return AlarmDetailOut.model_validate(
        {
            **AlarmOut.model_validate(alarm).model_dump(),
            "influences": possible_influences(db, alarm.screw_point_ids),
            "groups": alarm_groups(db, alarm.screw_point_ids, alarm.onset_started, alarm.onset_detected),
            "other_programs": other_programs(db, alarm.screw_point_ids, Filters()),
        }
    )


@router.patch(
    "/{alarm_id}",
    response_model=AlarmOut,
    responses={**NOT_FOUND, 409: {"model": ApiError, "description": "Alarm bereits behoben."}},
)
def acknowledge_alarm(alarm_id: int, payload: AlarmUpdate, db: DbSession):
    """Acknowledge an alarm (a person has seen it). A resolved alarm cannot be acknowledged."""
    alarm = get_alarm_or_404(db, alarm_id)
    if alarm.status == "resolved":
        raise api_error(409, ErrorCode.ALARM_ALREADY_RESOLVED, "Alarm ist bereits behoben.", alarm_id=alarm_id)
    alarm.status = payload.status
    alarm.acknowledged_at = datetime.now(UTC)
    db.commit()
    return alarm
