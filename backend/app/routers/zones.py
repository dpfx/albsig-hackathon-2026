"""Zone settings per screw point and metric (set in the UI). Logic in app/services/zones.py."""

from typing import Literal

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.db import DbSession
from app.errors import api_error
from app.models import ScrewResult, ZoneSetting
from app.schemas import ApiError, ErrorCode, ZoneSettingOut, ZoneSettingUpdate
from app.services import cache
from app.services.analysis import all_zone_settings

router = APIRouter(prefix="/zone-settings", tags=["zones"])

NOT_FOUND = {404: {"model": ApiError, "description": "Schraubstelle nicht gefunden."}}


def _require_screw_point(db, screw_point_id: str) -> None:
    if db.scalar(select(ScrewResult.id).where(ScrewResult.screw_point_id == screw_point_id).limit(1)) is None:
        raise api_error(
            404, ErrorCode.SCREW_POINT_NOT_FOUND, "Schraubstelle nicht gefunden.", screw_point_id=screw_point_id
        )


def _current(db, screw_point_id: str, metric: str) -> dict:
    return next(z for z in all_zone_settings(db) if (z["screw_point_id"], z["metric"]) == (screw_point_id, metric))


@router.get("", response_model=list[ZoneSettingOut])
def list_zone_settings(db: DbSession):
    """Zones of every screw point and metric: limits, centre, percentages and absolute lines."""
    return all_zone_settings(db)


@router.put("/{screw_point_id}/{metric}", response_model=ZoneSettingOut, responses=NOT_FOUND)
def update_zone_setting(
    screw_point_id: str, metric: Literal["torque", "angle"], payload: ZoneSettingUpdate, db: DbSession
):
    """Set own zones for one screw point and metric. Takes effect on the next request and the
    next alarm evaluation; cached analysis results are dropped."""
    _require_screw_point(db, screw_point_id)
    setting = db.scalar(
        select(ZoneSetting).where(ZoneSetting.screw_point_id == screw_point_id, ZoneSetting.metric == metric)
    ) or ZoneSetting(screw_point_id=screw_point_id, metric=metric)
    setting.center, setting.info_pct, setting.warning_pct = payload.center, payload.info_pct, payload.warning_pct
    db.add(setting)
    db.commit()
    cache.clear()
    return _current(db, screw_point_id, metric)


@router.delete("/{screw_point_id}/{metric}", status_code=204, responses=NOT_FOUND)
def reset_zone_setting(screw_point_id: str, metric: Literal["torque", "angle"], db: DbSession):
    """Back to the defaults (torque: middle of the limits, angle: August median; 25 % / 60 %)."""
    _require_screw_point(db, screw_point_id)
    setting = db.scalar(
        select(ZoneSetting).where(ZoneSetting.screw_point_id == screw_point_id, ZoneSetting.metric == metric)
    )
    if setting is not None:
        db.delete(setting)
        db.commit()
        cache.clear()
    return Response(status_code=204)
