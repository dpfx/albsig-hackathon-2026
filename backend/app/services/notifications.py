"""Send alarms to notification channels (management requirement 27.11.).

Each channel type has one sender function in SENDERS. First type: "email" (SMTP). A new type
(e.g. Slack or Teams via webhook) needs its own config schema in schemas.py and a sender here.

Messages are sent only for NEW alarms: an ongoing alarm is not reported again (same rule as the
alarms themselves). A failing channel is logged and counted; it never stops the evaluation.

The e-mail text is German and built here: unlike the web UI (texts in frontend/messages), an
e-mail has no frontend that could translate codes, so this is the one place the backend writes
user-facing text.
"""

import logging
import smtplib
from collections.abc import Callable, Iterable
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alarm, NotificationChannel

logger = logging.getLogger(__name__)

SEVERITY = {"warning": "Warnung", "critical": "Kritisch"}
KIND = {
    "mean_shift": "Mittelwertverschiebung",
    "spread_increase": "Streuungszunahme",
    "rework_increase": "Anstieg",
}
METRIC = {"torque": ("Drehmoment", "Nm"), "angle": ("Winkel", "°"), "rework": ("Nacharbeitsquote", "%")}
REASONS = {
    "plc_nio": "NIO laut Steuerung",
    "plc_unconfirmed": "kein OK der Steuerung",
    "torque_low": "Drehmoment zu niedrig",
    "torque_high": "Drehmoment zu hoch",
    "torque_flag": "Drehmoment-Kennung ohne Grenzwertverletzung",
    "angle_low": "Winkel zu niedrig",
    "angle_high": "Winkel zu hoch",
    "angle_flag": "Winkel-Kennung ohne Grenzwertverletzung",
    "angle_no_value": "kein Winkelwert",
    "unexplained": "ungeklärt",
}


def send_email(config: dict, subject: str, body: str) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config["sender"]
    message["To"] = ", ".join(config["recipients"])
    message.set_content(body)
    smtp_class = smtplib.SMTP_SSL if config["security"] == "ssl" else smtplib.SMTP
    with smtp_class(config["host"], config["port"], timeout=10) as smtp:
        if config["security"] == "starttls":
            smtp.starttls()
        if config.get("username"):
            smtp.login(config["username"], config.get("password") or "")
        smtp.send_message(message)


SENDERS: dict[str, Callable[[dict, str, str], None]] = {"email": send_email}


def _number(value: float | None, digits: int = 2) -> str:
    """German number format: decimal comma."""
    return "–" if value is None else f"{value:.{digits}f}".replace(".", ",")


def _percent(rate: float | None) -> str:
    return "–" if rate is None else f"{_number(rate * 100)} %"


def alarm_message(alarm: Alarm) -> tuple[str, str]:
    """(subject, body): observation with numbers, n and reference, then the interpretation."""
    metric, unit = METRIC[alarm.metric]
    points = ", ".join(alarm.screw_point_ids)
    subject = (
        f"[{SEVERITY[alarm.severity]}] {metric}: {KIND[alarm.kind]} an Station {alarm.station} ({points})"
    )
    what = f"Anstieg der {metric}" if alarm.kind == "rework_increase" else f"{KIND[alarm.kind]} beim {metric}"
    lines = [
        f"Alarm {alarm.id}: {what} an Station {alarm.station}.",
        f"Schweregrad: {SEVERITY[alarm.severity]}",
        f"Betroffene Schraubstellen: {points}",
    ]
    if alarm.onset_started:
        lines.append(
            f"Beginn (geschätzt): {alarm.onset_started:%d.%m.%Y}, zuletzt abweichend: {alarm.onset_detected:%d.%m.%Y}"
        )
    lines += ["", "Beobachtung (Referenz: August):"]
    for point in alarm.screw_point_ids:
        d = alarm.details.get(point, {})
        if alarm.kind == "rework_increase":
            lines.append(
                f"- {point}: Nacharbeitsquote {_percent(d.get('current_rate'))} "
                f"({d.get('current_events')} von {d.get('current_n')} seit Beginn), "
                f"Referenz {_percent(d.get('reference_rate'))} "
                f"({d.get('reference_events')} von {d.get('reference_n')})"
            )
            reasons = sorted(
                ((key.removeprefix("reason_"), n) for key, n in d.items() if key.startswith("reason_")),
                key=lambda item: -item[1],
            )
            if reasons:
                lines.append("  Gründe der Nacharbeit: " + ", ".join(f"{REASONS.get(r, r)}: {n}" for r, n in reasons))
        elif alarm.kind == "mean_shift":
            lines.append(
                f"- {point}: Mittelwert {_number(d.get('current_mean'))} {unit} (n = {d.get('current_n')}), "
                f"Referenz {_number(d.get('reference_mean'))} {unit} (n = {d.get('reference_n')}), "
                f"Abweichung {_number(d.get('delta'))} {unit} = {_number(d.get('delta_sd'), 1)} s"
            )
        else:
            lines.append(
                f"- {point}: Standardabweichung {_number(d.get('current_stddev'))} {unit} (n = {d.get('current_n')}), "
                f"Referenz {_number(d.get('reference_stddev'))} {unit} (n = {d.get('reference_n')}), "
                f"Faktor {_number(d.get('ratio'), 1)}"
            )
    lines += [
        "",
        "Interpretation: Ursache nicht bestätigt. Die Abweichung ist ein Hinweis, kein Beweis für eine",
        "technische Ursache; technische Prüfung empfohlen. Details und mögliche Einflussfaktoren in der",
        "Alarmansicht der Anwendung.",
    ]
    return subject, "\n".join(lines)


def notify_new_alarms(db: Session, alarms: Iterable[Alarm]) -> tuple[int, int]:
    """Send every new alarm to every enabled channel. Returns (sent, errors)."""
    channels = db.scalars(select(NotificationChannel).where(NotificationChannel.enabled)).all()
    sent = errors = 0
    for alarm in alarms:
        subject, body = alarm_message(alarm)
        for channel in channels:
            try:
                SENDERS[channel.type](channel.config, subject, body)
                sent += 1
            except Exception:
                errors += 1
                logger.exception("Notification of alarm %s via channel %s failed", alarm.id, channel.id)
    return sent, errors


def send_test_message(channel: NotificationChannel) -> None:
    """Raises on failure, so the caller can report it."""
    SENDERS[channel.type](
        channel.config,
        "[Test] Benachrichtigung aus der Schraubprozess-Überwachung",
        f"Testnachricht für den Kanal „{channel.name}“. Der Versand funktioniert.",
    )
