"""Notification channels (management requirement 27.11.): e-mail on new alarms.

A channel has a type and a type-specific config. First type: "email" (SMTP server, login, sender,
recipients). Further types (Slack, Teams) would add their own config and sender function.
The SMTP server is replaced by a fake: nothing is sent in tests.
"""

import smtplib

import pytest

from app import events
from app.models import ImportRun
from app.listeners import after_import as evaluate_after_import
from tests.test_api_alarms import add_reference, add_wave

EMAIL_CHANNEL = {
    "name": "Qualität Station 120",
    "type": "email",
    "enabled": True,
    "config": {
        "host": "smtp.example.test",
        "port": 587,
        "security": "starttls",
        "username": "alarm@example.test",
        "password": "secret",
        "sender": "alarm@example.test",
        "recipients": ["qs@example.test", "meister@example.test"],
    },
}


class FakeSMTP:
    """Stands in for smtplib.SMTP / SMTP_SSL and records what would have been sent."""

    sent: list = []
    logins: list = []
    starttls_calls = 0
    fail = False

    def __init__(self, host, port, timeout=None):
        if FakeSMTP.fail:
            raise OSError("connection refused")
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self):
        FakeSMTP.starttls_calls += 1

    def login(self, user, password):
        FakeSMTP.logins.append((user, password))

    def send_message(self, message):
        FakeSMTP.sent.append(message)


@pytest.fixture(autouse=True)
def fake_smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.logins, FakeSMTP.starttls_calls, FakeSMTP.fail = [], [], 0, False
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    return FakeSMTP


def test_create_email_channel_never_returns_the_password(client, db):
    response = client.post("/api/notification-channels", json=EMAIL_CHANNEL)

    assert response.status_code == 201
    body = response.json()
    assert body["type"] == "email"
    assert body["config"]["host"] == "smtp.example.test"
    assert body["config"]["recipients"] == ["qs@example.test", "meister@example.test"]
    assert "password" not in body["config"]
    assert body["config"]["has_password"] is True
    assert "secret" not in str(body)
    assert "secret" not in str(client.get("/api/notification-channels").json())


def test_unknown_channel_type_is_rejected(client, db):
    response = client.post("/api/notification-channels", json={**EMAIL_CHANNEL, "type": "pigeon"})

    assert response.status_code == 422


def test_email_channel_needs_at_least_one_recipient(client, db):
    channel = {**EMAIL_CHANNEL, "config": {**EMAIL_CHANNEL["config"], "recipients": []}}

    assert client.post("/api/notification-channels", json=channel).status_code == 422


def test_a_new_alarm_sends_one_mail_per_channel(client, db, fake_smtp):
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)

    summary = client.post("/api/alarms/evaluate").json()

    assert summary["created"] == 1
    assert (summary["notifications_sent"], summary["notification_errors"]) == (1, 0)
    [mail] = fake_smtp.sent
    assert mail["To"] == "qs@example.test, meister@example.test"
    assert mail["From"] == "alarm@example.test"
    assert "Kritisch" in mail["Subject"]
    assert "Station 120" in mail["Subject"]
    body = mail.get_content()
    assert "A-FS-23" in body and "A-FS-24" in body
    assert "Referenz" in body and "n = 30" in body
    assert "Ursache nicht bestätigt" in body
    assert fake_smtp.logins == [("alarm@example.test", "secret")]
    assert fake_smtp.starttls_calls == 1


def test_an_ongoing_alarm_does_not_send_again(client, db, fake_smtp):
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    client.post("/api/alarms/evaluate")

    summary = client.post("/api/alarms/evaluate").json()

    assert summary["updated"] == 1
    assert summary["notifications_sent"] == 0
    assert len(fake_smtp.sent) == 1


def test_disabled_channel_sends_nothing(client, db, fake_smtp):
    client.post("/api/notification-channels", json={**EMAIL_CHANNEL, "enabled": False})
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)

    client.post("/api/alarms/evaluate")

    assert fake_smtp.sent == []


def test_a_failing_mail_server_does_not_break_the_evaluation(client, db, fake_smtp):
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)
    fake_smtp.fail = True

    summary = client.post("/api/alarms/evaluate").json()

    assert summary["created"] == 1
    assert (summary["notifications_sent"], summary["notification_errors"]) == (0, 1)
    assert len(client.get("/api/alarms").json()) == 1


def test_test_message_checks_a_channel(client, db, fake_smtp):
    channel_id = client.post("/api/notification-channels", json=EMAIL_CHANNEL).json()["id"]

    response = client.post(f"/api/notification-channels/{channel_id}/test")

    assert response.status_code == 204
    [mail] = fake_smtp.sent
    assert "Test" in mail["Subject"]


def test_test_message_reports_a_failing_server(client, db, fake_smtp):
    channel_id = client.post("/api/notification-channels", json=EMAIL_CHANNEL).json()["id"]
    fake_smtp.fail = True

    response = client.post(f"/api/notification-channels/{channel_id}/test")

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "notification_failed"


def test_deleted_channel_is_gone(client, db):
    channel_id = client.post("/api/notification-channels", json=EMAIL_CHANNEL).json()["id"]

    assert client.delete(f"/api/notification-channels/{channel_id}").status_code == 204
    assert client.get("/api/notification-channels").json() == []
    assert client.delete(f"/api/notification-channels/{channel_id}").json()["detail"]["code"] == (
        "channel_not_found"
    )


def test_a_successful_import_triggers_the_evaluation(client, db, fake_smtp):
    # Listener auf das Event "Import fertig" (app/events.py, Rolle A).
    events.on_import_finished(evaluate_after_import)
    client.post("/api/notification-channels", json=EMAIL_CHANNEL)
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)

    events.import_finished(db, ImportRun(id=1, file_name="wave.xlsx", rows_inserted=60))

    assert len(client.get("/api/alarms").json()) == 1
    assert len(fake_smtp.sent) == 1


def test_a_rejected_or_empty_import_does_not_evaluate(client, db, fake_smtp):
    events.on_import_finished(evaluate_after_import)
    add_reference(db)
    add_wave(db, 1, 3, 58.0, 62.0)

    events.import_finished(db, ImportRun(id=1, file_name="bad.xlsx", rows_inserted=0, error="invalid_header"))
    events.import_finished(db, ImportRun(id=2, file_name="dup.xlsx", rows_inserted=0))

    assert client.get("/api/alarms").json() == []
