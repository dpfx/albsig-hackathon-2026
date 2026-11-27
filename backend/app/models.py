"""Database tables as Python classes (SQLAlchemy ORM).

After changing a model, create a migration:  make migration m="describe the change"
"""

from datetime import UTC, date, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Example(Base):
    """EXAMPLE table showing the pattern. Delete it (and its router, schemas, tests) when no longer needed."""

    __tablename__ = "example"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    value: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ImportRun(Base):
    """One import of one CSV file: which file, when, and what happened to its rows."""

    __tablename__ = "import_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_name: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    rows_read: Mapped[int] = mapped_column(default=0)
    rows_inserted: Mapped[int] = mapped_column(default=0)
    duplicates: Mapped[int] = mapped_column(default=0)
    rejected: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]  # "invalid_header" if the whole file was rejected, else empty


class ImportRejectedRow(Base):
    """A CSV row that was not stored, with the reason as a stable code (the frontend translates it)."""

    __tablename__ = "import_rejected_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    import_run_id: Mapped[int] = mapped_column(ForeignKey("import_runs.id"), index=True)
    source_line: Mapped[int]  # line number in the imported file (line 1 is the header)
    reason: Mapped[str]  # e.g. "duplicate_conflict"
    raw_line: Mapped[str]  # the row as delivered (its values joined with ";")


class ScrewResult(Base):
    """One CSV row: the first attempt (status "10") or the final result ("00") of one screw case.

    Screw case = product_id + screw_point_id (07_Datenbeschreibung.md). Values are stored as
    delivered. Types: identifiers and codes we never calculate with are text (keeps "00" and
    "050"), counts and order are int, measurements are float.
    """

    __tablename__ = "screw_results"
    # Explicit name: the naming convention would call it after product_id only, which misleads.
    __table_args__ = (
        UniqueConstraint(
            "product_id", "screw_point_id", "status", name="uq_screw_results_case_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    import_run_id: Mapped[int] = mapped_column(ForeignKey("import_runs.id"), index=True)
    source_line: Mapped[int]  # line number in the imported file (line 1 is the header)

    production_timestamp: Mapped[datetime]  # no time zone in the source (TASK.md open question 11)
    ingestion_batch: Mapped[str]
    product_id: Mapped[str]
    product_variant: Mapped[str]
    fixture_carrier: Mapped[str]
    screw_point_id: Mapped[str]
    position_number: Mapped[int]
    sequence_number: Mapped[int]
    station: Mapped[str]
    station_plc: Mapped[str]
    description: Mapped[str]
    status: Mapped[str]  # "10" first attempt, "00" final result (07_Datenbeschreibung.md)
    plc_status: Mapped[str]
    attempt_count: Mapped[int]
    torque_min_nm: Mapped[float]
    torque_max_nm: Mapped[float]
    torque_actual_nm: Mapped[float]
    torque_status: Mapped[str]
    angle_min_deg: Mapped[float]
    angle_max_deg: Mapped[float]
    angle_actual_deg: Mapped[float]
    angle_status: Mapped[str]


class Alarm(Base):
    """A persistent alarm: one ongoing change at one station (app/services/alarms.py has the rules).

    Status: "open" (new), "acknowledged" (seen by a person), "resolved" (condition no longer met,
    set automatically). An alarm that is still found is updated, not created again.
    """

    __tablename__ = "alarms"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str]  # "mean_shift" or "spread_increase"
    metric: Mapped[str]  # "torque" or "angle"
    station: Mapped[str]
    direction: Mapped[int]  # +1 rising, -1 falling
    severity: Mapped[str]  # "warning" or "critical" (current value)
    status: Mapped[str] = mapped_column(default="open", index=True)
    screw_point_ids: Mapped[list[str]] = mapped_column(JSON)
    details: Mapped[dict] = mapped_column(JSON)  # headline finding per screw point: delta, n, ...
    # All bundled findings, most important first (kind, metric, direction, severity, screw points,
    # onset, details). kind/metric/direction/details above repeat the first one (the headline).
    findings: Mapped[list[dict]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    onset_started: Mapped[date | None]  # production date the change began (estimated)
    onset_detected: Mapped[date | None]  # latest production date that still deviates
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationChannel(Base):
    """Where alarms are sent. `type` picks the sender; `config` holds its settings.

    Type "email": SMTP host, port, security, login, sender, recipients (app/services/notifications.py).
    Further types (e.g. Slack, Teams) only need their own config schema and sender function.
    """

    __tablename__ = "notification_channels"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    type: Mapped[str]
    enabled: Mapped[bool] = mapped_column(default=True)
    # "critical": only critical alarms
    min_severity: Mapped[str] = mapped_column(default="warning", server_default="warning")
    config: Mapped[dict] = mapped_column(JSON)  # holds the SMTP password: never returned by the API
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ZoneSetting(Base):
    """Own zone settings for one screw point and metric (app/services/zones.py).

    Only stored when someone changes the defaults; center None = default centre.
    """

    __tablename__ = "zone_settings"
    __table_args__ = (UniqueConstraint("screw_point_id", "metric", name="uq_zone_settings_point_metric"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    screw_point_id: Mapped[str]
    metric: Mapped[str]  # "torque" or "angle"
    center: Mapped[float | None]
    info_pct: Mapped[float]
    warning_pct: Mapped[float]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
