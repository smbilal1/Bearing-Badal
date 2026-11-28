"""SMTP email provider (e.g. a cPanel mailbox), sending asynchronously with aiosmtplib.

One connection per message: the outbox worker sends a few emails at a time, so a pooled
connection is not worth the complexity. Errors are mapped for the outbox: a refused recipient
is permanent (retrying cannot help); everything else (network, timeout, server busy, login
failure that an operator can fix) is retried with backoff.
"""

from email.message import EmailMessage as MimeMessage
from email.utils import formatdate, make_msgid
from typing import Literal

import aiosmtplib

from app.core.logging import get_logger
from app.integrations.email.base import EmailMessage, EmailSendError

log = get_logger(__name__)

type SmtpSecurity = Literal["ssl", "starttls", "none"]


class SmtpEmailSender:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        sender: str,
        security: SmtpSecurity = "ssl",
        timeout_seconds: float = 30,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.sender = sender
        self.security = security
        self.timeout_seconds = timeout_seconds

    def build_mime(self, message: EmailMessage) -> MimeMessage:
        mime = MimeMessage()
        mime["From"] = self.sender
        mime["To"] = ", ".join(message.to)
        if message.cc:
            mime["Cc"] = ", ".join(message.cc)
        mime["Subject"] = message.subject
        mime["Date"] = formatdate(localtime=False)
        domain = self.sender.rpartition("@")[2] or None
        mime["Message-ID"] = make_msgid(domain=domain)
        mime.set_content(message.body_text)
        if message.body_html:
            mime.add_alternative(message.body_html, subtype="html")
        return mime

    async def send(self, message: EmailMessage) -> str:
        mime = self.build_mime(message)
        message_id = str(mime["Message-ID"])
        try:
            await aiosmtplib.send(
                mime,
                hostname=self.host,
                port=self.port,
                username=self.username or None,
                password=self.password or None,
                use_tls=self.security == "ssl",
                start_tls=self.security == "starttls",  # False, not None: no auto-upgrade
                timeout=self.timeout_seconds,
            )
        except aiosmtplib.SMTPRecipientsRefused as exc:
            raise EmailSendError(
                f"SMTP server refused the recipients ({len(exc.recipients)}).", permanent=True
            ) from exc
        except aiosmtplib.SMTPAuthenticationError as exc:
            # Wrong username/password: retried, so mail goes out once an operator fixes it.
            log.error("email.smtp_auth_failed", host=self.host, code=exc.code)
            raise EmailSendError(f"SMTP login failed ({exc.code}).") from exc
        except aiosmtplib.SMTPResponseException as exc:
            raise EmailSendError(f"SMTP server error {exc.code}.") from exc
        except (aiosmtplib.SMTPException, OSError, TimeoutError) as exc:
            raise EmailSendError(f"SMTP connection failed: {type(exc).__name__}.") from exc
        # Recipient count only: bodies may contain customer data.
        log.info(
            "email.smtp_sent",
            recipients=len(message.to) + len(message.cc),
            message_id=message_id,
        )
        return message_id
