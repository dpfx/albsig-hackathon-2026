"""Send alarms to notification channels (management requirement 27.11.).

Each channel type has one sender function in SENDERS. First type: "email" (SMTP). A new type
(e.g. Slack or Teams via webhook) needs its own config schema in schemas.py and a sender here.

Messages are sent only for NEW alarms and for escalations to critical: an ongoing alarm is not
reported again (management change T+5:00: fewer, prioritised messages). Each channel can send
only from a minimum severity. A failing channel is logged and counted; it never stops the
evaluation.

The e-mail text is German and built here: unlike the web UI (texts in frontend/messages), an
e-mail has no frontend that could translate codes, so this is the one place the backend writes
user-facing text.
"""

import logging
import smtplib
from collections.abc import Callable, Iterable
from datetime import date
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Alarm, NotificationChannel

logger = logging.getLogger(__name__)

SEVERITY = {"info": "Info", "warning": "Warnung", "critical": "Kritisch"}
SEVERITY_RANK = {"info": 0, "warning": 1, "critical": 2}
KIND = {
    "mean_shift": "Mittelwertverschiebung",
    "spread_increase": "Streuungszunahme",
    "rework_increase": "Anstieg",
    "carrier_anomaly": "Auffälliger Werkstückträger",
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


def _title(kind: str, metric: str, direction: int, context: dict | None = None) -> str:
    """E.g. "Anstieg der Nacharbeitsquote", "Mittelwertverschiebung beim Winkel (steigend)"."""
    name, _ = METRIC[metric]
    if kind == "carrier_anomaly":
        return f"Auffälliger Werkstückträger {(context or {}).get('fixture_carrier', '?')} (Nacharbeitsquote)"
    if kind == "rework_increase":
        return f"Anstieg der {name}"
    if kind == "mean_shift":
        return f"Mittelwertverschiebung beim {name} ({'steigend' if direction > 0 else 'fallend'})"
    return f"{KIND[kind]} beim {name}"


def _finding_lines(entry: dict) -> list[str]:
    kind, unit = entry["kind"], METRIC[entry["metric"]][1]
    lines = []
    for point in entry["screw_point_ids"]:
        d = entry["details"].get(point, {})
        if kind == "carrier_anomaly":
            lines.append(
                f"   - {point}: Nacharbeitsquote {_percent(d.get('rate'))} ({d.get('events')} von {d.get('n')}), "
                f"andere Träger {_percent(d.get('others_rate'))} ({d.get('others_events')} von {d.get('others_n')})"
            )
        elif kind == "rework_increase":
            lines.append(
                f"   - {point}: Nacharbeitsquote {_percent(d.get('current_rate'))} "
                f"({d.get('current_events')} von {d.get('current_n')} seit Beginn), "
                f"Referenz {_percent(d.get('reference_rate'))} ({d.get('reference_events')} von {d.get('reference_n')})"
            )
        elif kind == "mean_shift":
            lines.append(
                f"   - {point}: Mittelwert {_number(d.get('current_mean'))} {unit} (n = {d.get('current_n')}), "
                f"Referenz {_number(d.get('reference_mean'))} {unit} (n = {d.get('reference_n')}), "
                f"Abweichung {_number(d.get('delta'))} {unit} = {_number(d.get('delta_sd'), 1)} s"
            )
        else:
            lines.append(
                f"   - {point}: Standardabweichung {_number(d.get('current_stddev'))} {unit} (n = {d.get('current_n')}), "
                f"Referenz {_number(d.get('reference_stddev'))} {unit} (n = {d.get('reference_n')}), "
                f"Faktor {_number(d.get('ratio'), 1)}"
            )
        reasons = sorted(
            ((key.removeprefix("reason_"), n) for key, n in d.items() if key.startswith("reason_")),
            key=lambda item: -item[1],
        )
        if reasons:
            lines.append("     Gründe der Nacharbeit: " + ", ".join(f"{REASONS.get(r, r)}: {n}" for r, n in reasons))
    return lines


def _findings_of(alarm: Alarm) -> list[dict]:
    """The bundled findings; alarms stored before the bundling only have the headline."""
    if alarm.findings:
        return alarm.findings
    return [
        {
            "kind": alarm.kind,
            "metric": alarm.metric,
            "direction": alarm.direction,
            "severity": alarm.severity,
            "screw_point_ids": alarm.screw_point_ids,
            "onset_started": alarm.onset_started.isoformat() if alarm.onset_started else None,
            "onset_detected": alarm.onset_detected.isoformat() if alarm.onset_detected else None,
            "periods": None,
            "details": alarm.details,
        }
    ]


def _date(iso: str | None) -> str:
    return "–" if not iso else date.fromisoformat(iso).strftime("%d.%m.%Y")


def alarm_message(alarm: Alarm, *, escalated: bool = False) -> tuple[str, str]:
    """(subject, body): summary first, then each finding with numbers, n and reference, then the
    interpretation. The headline is the most important finding (management change T+5:00)."""
    findings = _findings_of(alarm)
    headline = findings[0]
    points = ", ".join(headline["screw_point_ids"])
    more = len(findings) - 1
    subject = (
        f"{'Eskalation: ' if escalated else ''}[{SEVERITY[alarm.severity]}] Station {alarm.station}: "
        f"{_title(headline['kind'], headline['metric'], headline['direction'], headline.get('context'))} ({points})"
        + (f" und {more} weitere Auffälligkeit{'en' if more > 1 else ''}" if more else "")
    )
    all_points = ", ".join(alarm.screw_point_ids)
    lines = [
        f"Alarm {alarm.id} · {SEVERITY[alarm.severity]}{' · neu eingestuft als kritisch' if escalated else ''}",
        "",
        f"Zusammenfassung: An Station {alarm.station} "
        f"{'läuft eine Auffälligkeit' if len(findings) == 1 else f'laufen {len(findings)} Auffälligkeiten'} "
        f"an {len(alarm.screw_point_ids)} "
        f"Schraubstelle{'n' if len(alarm.screw_point_ids) > 1 else ''} ({all_points}), "
        f"geschätzter Beginn {alarm.onset_started:%d.%m.%Y}, zuletzt abweichend {alarm.onset_detected:%d.%m.%Y}."
        if alarm.onset_started and alarm.onset_detected
        else f"Zusammenfassung: Auffälligkeit an Station {alarm.station} ({all_points}).",
        "",
        "Beobachtung (Referenz: August), wichtigste zuerst:",
    ]
    for number, entry in enumerate(findings, start=1):
        lines.append(
            f"{number}. {_title(entry['kind'], entry['metric'], entry['direction'], entry.get('context'))} · "
            f"{SEVERITY[entry['severity']]} · {', '.join(entry['screw_point_ids'])} · "
            f"seit {_date(entry['onset_started'])}"
            + (f" ({entry['periods']} Tage)" if entry.get("periods") else "")
        )
        lines += _finding_lines(entry)
    lines += [
        "",
        "Interpretation: Ursache nicht bestätigt. Die Abweichungen sind Hinweise, kein Beweis für eine",
        "technische Ursache; technische Prüfung empfohlen. Details und mögliche Einflussfaktoren in der",
        "Alarmansicht der Anwendung.",
    ]
    return subject, "\n".join(lines)


def notify_alarms(db: Session, created: Iterable[Alarm], escalated: Iterable[Alarm] = ()) -> tuple[int, int]:
    """Send new and escalated alarms to every enabled channel whose min_severity they reach.

    Returns (sent, errors). An ongoing alarm without escalation sends nothing (management change:
    fewer messages).
    """
    channels = db.scalars(select(NotificationChannel).where(NotificationChannel.enabled)).all()
    sent = errors = 0
    for alarm, is_escalation in [(a, False) for a in created] + [(a, True) for a in escalated]:
        subject, body = alarm_message(alarm, escalated=is_escalation)
        for channel in channels:
            if SEVERITY_RANK[alarm.severity] < SEVERITY_RANK[channel.min_severity]:
                continue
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
