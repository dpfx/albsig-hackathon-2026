"""Shapes of API requests and responses (Pydantic).

FastAPI validates requests and responses against these classes and documents them in the
OpenAPI spec (Swagger), from which the frontend's TypeScript types are generated.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class OrmModel(BaseModel):
    """Base for response schemas that are filled directly from SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    migration: str | None


# --- Errors ---------------------------------------------------------------------------------


class ErrorCode(StrEnum):
    """Stable codes for domain errors. The UI shows its own text per code
    (frontend/messages/de.json); `make check` reports a code without a text."""

    EXAMPLE_NOT_FOUND = "example_not_found"  # EXAMPLE
    IMPORT_FILE_NOT_FOUND = "import_file_not_found"
    IMPORT_RUN_NOT_FOUND = "import_run_not_found"
    ALARM_NOT_FOUND = "alarm_not_found"
    ALARM_ALREADY_RESOLVED = "alarm_already_resolved"
    CHANNEL_NOT_FOUND = "channel_not_found"
    NOTIFICATION_FAILED = "notification_failed"
    SCREW_POINT_NOT_FOUND = "screw_point_not_found"


class ApiErrorDetail(BaseModel):
    code: ErrorCode
    params: dict[str, str | int | float] = Field(default_factory=dict)
    message: str = Field(description="German fallback for Swagger and logs; not shown in the UI.")


class ApiError(BaseModel):
    """Body of a domain error (4xx). Same top level as FastAPI's own errors: {"detail": …}."""

    detail: ApiErrorDetail


# --- Imports --------------------------------------------------------------------------------


class ImportRequest(BaseModel):
    """Start an import of a CSV or Excel file placed in the data folder (host: data/)."""

    file_name: str = Field(
        min_length=1,
        description="Plain file name in the data folder, e.g. 'august.csv' or 'wave_1.xlsx'.",
    )


class ImportRunOut(OrmModel):
    """One import of one file. rows_read = rows_inserted + duplicates + rejected."""

    id: int
    file_name: str
    started_at: datetime
    rows_read: int
    rows_inserted: int
    duplicates: int
    rejected: int
    error: str | None = Field(
        description="'invalid_header' if the whole file was rejected (no rows stored), else null."
    )


class DataFileOut(BaseModel):
    """An importable file (.csv or .xlsx) in the data folder."""

    file_name: str
    size_bytes: int
    imported: bool = Field(description="A run without error exists for this file name.")


class RejectedRowOut(OrmModel):
    """A row of an import that was not stored."""

    source_line: int = Field(
        description="Line number in the file or row number in the sheet (1 is the header)."
    )
    reason: str = Field(
        description="field_count, missing_value, invalid_timestamp, invalid_number, "
        "invalid_status, product_mismatch or duplicate_conflict."
    )
    raw_line: str = Field(
        description="The row as delivered; Excel cells written as the CSV would (';'-separated)."
    )


# --- Analysis -------------------------------------------------------------------------------
# Rates are fractions between 0 and 1 (the frontend formats them as %); null = undefined (n = 0).
# REASONS (app/services/kpi.py attempt_reasons): plc_nio, plc_unconfirmed, torque_low,
# torque_high, torque_flag, angle_low, angle_high, angle_flag, angle_no_value, unexplained.


class KpiValues(BaseModel):
    n: int = Field(description="Completed screw cases (product_id + screw_point_id).")
    fttq: float | None = Field(description="First attempt OK (attempt_count = 1) / n.")
    rework_rate: float | None = Field(description="Reworked (attempt_count > 1) / n.")
    final_nok_rate: float | None = Field(
        description="Final row with any failure flag (plc_status N, torque/angle status 01) / n. "
        "Team decision, not confirmed by the organisers."
    )
    final_nok_reasons: dict[str, int] = Field(
        description="Final-NOK cases per reason (see REASONS). A case with several reasons counts "
        "once per reason."
    )
    rework_reasons: dict[str, int] = Field(
        description="Reworked cases per reason of the failed first attempt (see REASONS), plus "
        "'unexplained' when the first attempt carries no NOK sign."
    )
    period_from: datetime | None = Field(description="Earliest production time in the selection.")
    period_to: datetime | None = Field(description="Latest production time in the selection.")


class KpiSummary(BaseModel):
    current: KpiValues
    reference: KpiValues = Field(
        description="Same filters except time, on the reference batch (August by default)."
    )


class KpiPoint(BaseModel):
    period_start: date = Field(description="Calendar day, or the Monday of the ISO week.")
    n: int
    fttq: float | None
    rework_rate: float | None
    final_nok_rate: float | None


class GroupRateOut(BaseModel):
    group: str
    events: int
    n: int
    rate: float | None
    sufficient: bool = Field(description="n >= 30: enough cases for a comparison (team assumption).")


class GroupComparisonOut(BaseModel):
    events: int
    n: int
    rate: float | None = Field(description="Weighted overall rate: all events / all cases.")
    groups: list[GroupRateOut]


class StatsOut(BaseModel):
    n: int
    mean: float | None
    median: float | None
    stddev: float | None = Field(description="Sample standard deviation; null for n < 2.")


class ProcessPoint(StatsOut):
    period_start: date = Field(description="Calendar day, or the Monday of the ISO week.")


class Limits(BaseModel):
    min: float
    max: float


class Band(BaseModel):
    lower: float
    upper: float


class OtherProgram(BaseModel):
    """Measurements with limits other than the reference program: not compared, only listed."""

    torque_min: float
    torque_max: float
    angle_min: float
    angle_max: float
    n: int
    period_from: datetime
    period_to: datetime


class ZoneLines(BaseModel):
    """Absolute values of the zone lines (app/services/zones.py) for one screw point and metric."""

    center: float
    center_source: Literal["midpoint", "reference_median", "custom"]
    info_pct: float
    warning_pct: float
    info_low: float
    info_high: float
    warning_low: float
    warning_high: float
    limit_low: float
    limit_high: float


class ZoneSettingOut(ZoneLines):
    """Zones of one screw point and metric, as used by the analysis (defaults or own setting)."""

    screw_point_id: str
    metric: Literal["torque", "angle"]
    custom: bool = Field(description="True if someone changed the defaults for this one.")
    default_center: float = Field(description="Centre without own setting (midpoint or August median).")


class ZoneSettingUpdate(BaseModel):
    """Own zone settings; center null = default centre. Percent of the way from the centre to the
    limit on each side: info from `info_pct`, warning from `warning_pct`, beyond the limit critical."""

    center: float | None = None
    info_pct: float = Field(gt=0, lt=100)
    warning_pct: float = Field(gt=0, le=100)

    @model_validator(mode="after")
    def info_below_warning(self) -> "ZoneSettingUpdate":
        if self.info_pct >= self.warning_pct:
            raise ValueError("info_pct must be below warning_pct")
        return self


class ProgramSegmentOut(BaseModel):
    """Days in a row on which one screw program (limit set) ran most."""

    period_from: date
    period_to: date
    limits: Limits
    reference: StatsOut = Field(description="Reference of this program (see reference_kind).")
    reference_kind: Literal["reference", "program_start"] = Field(
        description="August data of the same program, or the program's first 7 production days / 30 values."
    )
    band: Band | None = Field(description="Reference mean ± 2 s of this program; null without s.")
    zones: ZoneLines


class ProcessTimeseries(BaseModel):
    """Torque or angle of one screw point over time. Measurements: first attempts with plc_status I."""

    screw_point_id: str
    metric: Literal["torque", "angle"]
    unit: str = Field(description="Nm or °")
    limits: Limits | None = Field(description="Technical min/max of the reference program.")
    reference: StatsOut = Field(description="August reference of this screw point.")
    band: Band | None = Field(
        description="Reference mean ± 2 s (from 2 s on a shift counts as critical); null without s."
    )
    points: list[ProcessPoint] = Field(
        description="Per period the measurements of the program that ran most that day (see segments)."
    )
    segments: list[ProgramSegmentOut] = Field(
        default_factory=list,
        description="Program runs in time order, each with its own limits, zones and reference band "
        "(a program change, e.g. A-FS-7/8 on 06./07.10., starts a new segment).",
    )
    hidden_n: int = Field(
        default=0, description="Measurements not drawn: on their day another program ran more often."
    )
    other_programs: list[OtherProgram] = Field(
        description="Measurements with limits other than the reference program (another screw program)."
    )
    zones: ZoneLines | None = Field(description="Zone lines for the chart; null without limits.")


class GroupOut(BaseModel):
    """A carrier or variant with clearly more reworked cases than the rest (a hint, not a cause)."""

    field: Literal["fixture_carrier", "product_variant"]
    value: str
    events: int = Field(description="Reworked cases of the group.")
    n: int = Field(description="Cases of the group.")
    rate: float
    others_events: int = Field(description="Reworked cases of all other groups, same screw points and period.")
    others_n: int
    others_rate: float


class OnsetOut(BaseModel):
    started: date = Field(description="First day of the episode (estimated start).")
    detected: date = Field(description="Latest deviating day of the episode.")
    periods: int = Field(description="Deviating days in the episode.")
    ongoing: bool = Field(default=True, description="The latest day with enough cases still deviates.")


class FindingOut(BaseModel):
    """An observation, not a confirmed cause. The frontend builds the sentence from kind + params."""

    kind: Literal[
        "mean_shift", "spread_increase", "rework_increase", "program_change", "carrier_anomaly", "contradictory_ok", "ok_outside_limits"
    ]
    group: str = Field(description="Screw point.")
    metric: Literal["torque", "angle", "rework", "program", "measurement"]
    reference_kind: Literal["reference", "program_start"] = Field(
        default="reference",
        description="Compared with the August data of the same program, or (program_start) with the first "
        "7 production days / 30 measurements of a program that August did not run.",
    )
    context: dict[str, str] = Field(
        default_factory=dict,
        description="What it concerns beyond the screw point, e.g. {\"fixture_carrier\": \"230\"} (carrier_anomaly).",
    )
    product_ids: list[str] = Field(default_factory=list, description="Products to check (contradictory_ok, ok_outside_limits).")
    groups: list[GroupOut] = Field(
        default_factory=list,
        description="rework_increase: carriers/variants with clearly more reworked cases since the onset "
        "(exact binomial test against the other cases, p < 1e-6, >= 4 cases, >= 2 times their rate).",
    )
    severity: Literal["info", "warning", "critical"] = Field(
        description="From the zones between the limits (torque/angle) or the rework rate. "
        "info = shown only, no alarm."
    )
    zone: Literal["normal", "info", "warning", "critical"] | None = Field(
        default=None, description="Torque/angle: zone of the level (or of median +- 3 s for spread)."
    )
    params: dict[str, float | int | None] = Field(
        description="mean_shift: delta, delta_pct, delta_sd, reference_mean/_n, current_mean/_n. "
        "spread_increase: ratio, reference_stddev/_n, current_stddev/_n. "
        "program_change (metric program): torque_min/_max, angle_min/_max, previous_* (reference program), n, "
        "share (of the cases since the change), replaces (1 = the old program no longer runs). "
        "rework_increase (metric rework): reference_rate/_events/_n, current_rate/_events/_n since "
        "the onset, factor, reason_<code> = reworked cases per reason since the onset. "
        "carrier_anomaly (metric rework, context fixture_carrier): events/n/rate of the carrier in the episode, "
        "others_events/_n/_rate of all other carriers on the same days, factor, p_value (exact binomial test, "
        "smallest of the episode's windows), window_days, reason_<code>. "
        "contradictory_ok (metric measurement): events = final OK of the controller with torque and angle flag "
        "NOK, n = all final results of the screw point in the period, zero_values = of them with 0 Nm and 0 deg. "
        "ok_outside_limits (metric torque/angle): events = screw cases with an OK row (plc I, flag 00) whose "
        "value lies outside its own limits, n = screw cases of the point, value/min/max = the most extreme one."
    )
    onset: OnsetOut | None = Field(
        description="Current run of deviating days: estimated start and latest day; null if over."
    )


class ScrewPointOption(BaseModel):
    screw_point_id: str
    station: str
    description: str = Field(description="Latest description (it can change, TASK.md B13).")
    n: int = Field(description="Screw cases.")


class ValueOption(BaseModel):
    value: str
    n: int = Field(description="Screw cases.")


class Period(BaseModel):
    period_from: datetime
    period_to: datetime


class BatchOption(BaseModel):
    ingestion_batch: str = Field(description="One delivery: August (reference) or a data wave.")
    n: int = Field(description="Screw cases.")
    period_from: datetime
    period_to: datetime


class FilterOptions(BaseModel):
    """Values the frontend can offer in its filters; screw points and stations in natural order."""

    screw_points: list[ScrewPointOption]
    stations: list[str]
    product_variants: list[ValueOption]
    fixture_carriers: list[ValueOption]
    period: Period | None = Field(description="All data; null without data.")
    reference_period: Period | None = Field(description="The reference batch (August).")
    batches: list[BatchOption] = Field(description="Deliveries in chronological order.")


# --- Alarms ---------------------------------------------------------------------------------


class AlarmFindingOut(BaseModel):
    """One finding bundled into an alarm (same kind, metric and direction at the station)."""

    kind: Literal["mean_shift", "spread_increase", "rework_increase", "carrier_anomaly"]
    metric: Literal["torque", "angle", "rework"]
    direction: int
    severity: Literal["warning", "critical"]
    screw_point_ids: list[str]
    onset_started: date | None
    onset_detected: date | None
    periods: int | None = Field(description="Deviating days in a row (null for older alarms).")
    ongoing: bool | None = Field(default=None, description="Episode still going on (null for older alarms).")
    context: dict[str, str] = Field(default_factory=dict, description="E.g. {\"fixture_carrier\": \"230\"}.")
    zone: Literal["normal", "info", "warning", "critical"] | None = None
    details: dict[str, dict[str, float | int | None]]


class AlarmOut(OrmModel):
    """One persistent alarm = one event at one station: all its ongoing findings, bundled
    (management change T+5:00). kind/metric/direction/details describe the headline finding
    (the most important one, first in `findings`)."""

    id: int
    kind: Literal["mean_shift", "spread_increase", "rework_increase", "carrier_anomaly"]
    metric: Literal["torque", "angle", "rework"]
    station: str
    direction: int = Field(description="+1 rising, -1 falling (spread increase: always +1).")
    severity: Literal["warning", "critical"]
    status: Literal["open", "acknowledged", "resolved"]
    screw_point_ids: list[str]
    details: dict[str, dict[str, float | int | None]] = Field(
        description="Per screw point the observation, same keys as the finding params: delta, "
        "delta_sd, ... (mean shift), ratio, ... (spread increase), reference_rate, current_rate, "
        "factor, reason_<code>, ... (rework increase)."
    )
    onset_started: date | None = Field(description="Production date the change began (estimated).")
    onset_detected: date | None = Field(description="Latest production date that still deviates.")
    detected_at: datetime = Field(description="When the alarm was first raised.")
    last_evaluated_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    cause: Literal["not_confirmed"] = Field(
        default="not_confirmed",
        description="Interpretation: the technical cause is never confirmed by the data alone.",
    )
    findings: list[AlarmFindingOut] = Field(description="All bundled findings, most important first.")

    @computed_field(description="Days from the estimated start to the latest deviating day, inclusive.")
    @property
    def duration_days(self) -> int | None:
        if self.onset_started is None or self.onset_detected is None:
            return None
        return (self.onset_detected - self.onset_started).days + 1


class Influence(BaseModel):
    field: Literal["station_plc", "description"]
    values: list[str] = Field(description="Master data in the new data that the reference never had.")


class AlarmOtherProgram(OtherProgram):
    screw_point_id: str


class AlarmDetailOut(AlarmOut):
    influences: list[Influence] = Field(
        description="Possible influences: facts from the data, not causes (e.g. master-data change)."
    )
    groups: list[GroupOut] = Field(
        default_factory=list,
        description="Carriers/variants with clearly more reworked cases in the alarm's period and screw points."
    )
    other_programs: list[AlarmOtherProgram] = Field(
        description="New measurements of these screw points with other limits than the reference "
        "(another screw program); they are not part of the comparison."
    )


class AlarmUpdate(BaseModel):
    status: Literal["acknowledged"]


class EvaluationOut(BaseModel):
    created: int
    updated: int
    resolved: int
    active: int = Field(description="Open or acknowledged alarms after this evaluation.")
    recorded: int = Field(
        default=0, description="Past episodes (began and ended in the new data) stored as resolved alarms, no message."
    )
    escalated: int = Field(description="Ongoing alarms that rose from warning to critical.")
    notifications_sent: int = Field(description="Messages sent for new alarms (all channels).")
    notification_errors: int = Field(description="Messages that failed; see the backend log.")


# --- Notification channels --------------------------------------------------------------------


class EmailConfig(BaseModel):
    """SMTP settings of an e-mail channel."""

    host: str = Field(min_length=1, description="SMTP server, e.g. 'mailpit' in docker compose.")
    port: int = Field(default=587, ge=1, le=65535)
    security: Literal["starttls", "ssl", "none"] = "starttls"
    username: str | None = None
    password: str | None = Field(default=None, description="Write-only: never returned.")
    sender: str = Field(min_length=3)
    recipients: list[str] = Field(min_length=1)


class EmailConfigOut(BaseModel):
    host: str
    port: int
    security: Literal["starttls", "ssl", "none"]
    username: str | None
    has_password: bool
    sender: str
    recipients: list[str]


class ChannelCreate(BaseModel):
    """A notification channel. Only type "email" so far; Slack/Teams would add their own type
    with their own config."""

    name: str = Field(min_length=1, max_length=100)
    type: Literal["email"]
    enabled: bool = True
    min_severity: Literal["warning", "critical"] = Field(
        default="warning", description="Send only alarms of at least this severity."
    )
    config: EmailConfig


class ChannelOut(BaseModel):
    id: int
    name: str
    type: Literal["email"]
    enabled: bool
    min_severity: Literal["warning", "critical"]
    config: EmailConfigOut
    created_at: datetime


# --- EXAMPLE --------------------------------------------------------------------------------


class ExampleCreate(BaseModel):
    """Request body for creating an example. Invalid input is rejected with HTTP 422."""

    name: str = Field(min_length=1, max_length=100)
    value: float


class ExampleOut(OrmModel):
    id: int
    name: str
    value: float
    created_at: datetime


class ExampleSummary(BaseModel):
    count: int
    mean: float | None
    median: float | None
