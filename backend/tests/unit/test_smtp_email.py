from typing import Any

import aiosmtplib
import pytest

from app import container
from app.integrations.email.base import EmailMessage, EmailSendError
from app.integrations.email.smtp import SmtpEmailSender
from tests.conftest import make_settings

MESSAGE = EmailMessage(
    to=["sales@example.com"],
    subject="Your verification code: 123456",
    body_text="Code 123456",
    body_html="<p>Code 123456</p>",
)


def _sender(**overrides: Any) -> SmtpEmailSender:
    args: dict[str, Any] = {
        "host": "mail.example.com",
        "port": 465,
        "username": "bot@example.com",
        "password": "secret",
        "sender": "bot@example.com",
    }
    args.update(overrides)
    return SmtpEmailSender(**args)


def test_mime_has_headers_and_both_bodies() -> None:
    mime = _sender().build_mime(EmailMessage(**{**MESSAGE.__dict__, "cc": ["a@example.com"]}))
    assert mime["From"] == "bot@example.com"
    assert mime["To"] == "sales@example.com"
    assert mime["Cc"] == "a@example.com"
    assert mime["Subject"] == MESSAGE.subject
    assert mime["Message-ID"].endswith("@example.com>")
    types = [part.get_content_type() for part in mime.iter_parts()]
    assert types == ["text/plain", "text/html"]


async def test_send_passes_connection_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    async def fake_send(message: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        return {}, "OK"

    monkeypatch.setattr(aiosmtplib, "send", fake_send)
    message_id = await _sender().send(MESSAGE)

    assert message_id.startswith("<")
    (kwargs,) = calls
    assert kwargs["hostname"] == "mail.example.com"
    assert kwargs["port"] == 465
    assert kwargs["use_tls"] is True
    assert kwargs["start_tls"] is False
    assert kwargs["username"] == "bot@example.com"


async def test_starttls_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    async def fake_send(message: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        return {}, "OK"

    monkeypatch.setattr(aiosmtplib, "send", fake_send)
    await _sender(port=587, security="starttls").send(MESSAGE)
    assert calls[0]["use_tls"] is False
    assert calls[0]["start_tls"] is True


@pytest.mark.parametrize(
    ("error", "permanent"),
    [
        (aiosmtplib.SMTPRecipientsRefused([]), True),
        (aiosmtplib.SMTPAuthenticationError(535, "bad login"), False),
        (aiosmtplib.SMTPResponseException(451, "try later"), False),
        (aiosmtplib.SMTPConnectError("refused"), False),
        (TimeoutError(), False),
    ],
)
async def test_errors_map_to_retry_or_permanent(
    monkeypatch: pytest.MonkeyPatch, error: Exception, permanent: bool
) -> None:
    async def fake_send(message: Any, **kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr(aiosmtplib, "send", fake_send)
    with pytest.raises(EmailSendError) as info:
        await _sender().send(MESSAGE)
    assert info.value.permanent is permanent
    assert "secret" not in str(info.value)


def test_container_builds_smtp_sender() -> None:
    settings = make_settings(
        email_provider="smtp",
        smtp_host="mail.example.com",
        smtp_username="bot@example.com",
        smtp_password="secret",
        email_from="bot@example.com",
    )
    sender = container.build_email_sender(settings)
    assert isinstance(sender, SmtpEmailSender)
    assert sender.password == "secret"


def test_container_requires_smtp_host() -> None:
    with pytest.raises(RuntimeError, match="SMTP_HOST"):
        container.build_email_sender(make_settings(email_provider="smtp", smtp_host=""))


def test_smtp_password_not_in_settings_repr() -> None:
    settings = make_settings(smtp_password="hunter2")
    assert "hunter2" not in repr(settings)
