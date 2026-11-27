"""Notification channels: where new alarms are sent. Logic in app/services/notifications.py."""

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.db import DbSession
from app.errors import api_error
from app.models import NotificationChannel
from app.schemas import ApiError, ChannelCreate, ChannelOut, EmailConfigOut, ErrorCode
from app.services.notifications import send_test_message

router = APIRouter(prefix="/notification-channels", tags=["notifications"])

NOT_FOUND = {404: {"model": ApiError, "description": "Kanal nicht gefunden."}}


def channel_out(channel: NotificationChannel) -> ChannelOut:
    config = {key: value for key, value in channel.config.items() if key != "password"}
    return ChannelOut(
        id=channel.id,
        name=channel.name,
        type=channel.type,
        enabled=channel.enabled,
        min_severity=channel.min_severity,
        config=EmailConfigOut(**config, has_password=bool(channel.config.get("password"))),
        created_at=channel.created_at,
    )


def get_channel_or_404(db, channel_id: int) -> NotificationChannel:
    channel = db.get(NotificationChannel, channel_id)
    if channel is None:
        raise api_error(404, ErrorCode.CHANNEL_NOT_FOUND, "Kanal nicht gefunden.", channel_id=channel_id)
    return channel


@router.get("", response_model=list[ChannelOut])
def list_channels(db: DbSession):
    """All notification channels, oldest first. Passwords are never returned."""
    return [channel_out(c) for c in db.scalars(select(NotificationChannel).order_by(NotificationChannel.id))]


@router.post("", response_model=ChannelOut, status_code=201)
def create_channel(payload: ChannelCreate, db: DbSession):
    """Add a channel. Type "email": SMTP server, login, sender and recipients. New alarms are sent
    to every enabled channel."""
    channel = NotificationChannel(
        name=payload.name,
        type=payload.type,
        enabled=payload.enabled,
        min_severity=payload.min_severity,
        config=payload.config.model_dump(),
    )
    db.add(channel)
    db.commit()
    return channel_out(channel)


@router.delete("/{channel_id}", status_code=204, responses=NOT_FOUND)
def delete_channel(channel_id: int, db: DbSession):
    """Remove a channel."""
    db.delete(get_channel_or_404(db, channel_id))
    db.commit()
    return Response(status_code=204)


@router.post(
    "/{channel_id}/test",
    status_code=204,
    responses={**NOT_FOUND, 502: {"model": ApiError, "description": "Versand fehlgeschlagen."}},
)
def test_channel(channel_id: int, db: DbSession):
    """Send a test message, e.g. to check the SMTP settings."""
    channel = get_channel_or_404(db, channel_id)
    try:
        send_test_message(channel)
    except Exception as problem:
        raise api_error(
            502, ErrorCode.NOTIFICATION_FAILED, "Versand fehlgeschlagen.", channel_id=channel_id, reason=type(problem).__name__
        ) from problem
    return Response(status_code=204)
