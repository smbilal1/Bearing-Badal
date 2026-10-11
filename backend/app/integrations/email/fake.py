"""Fake email provider for development and tests: logs and keeps messages, sends nothing.

Never use in prod: the outbox would mark emails sent although nobody received them
(app/container.py refuses it there).
"""

from uuid import uuid4

from app.core.logging import get_logger
from app.integrations.email.base import EmailMessage, EmailSendError

log = get_logger(__name__)


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []
        # Tests set this to simulate a provider outage (or a permanent rejection).
        self.fail_with: EmailSendError | None = None

    async def send(self, message: EmailMessage) -> str:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append(message)
        message_id = f"fake-{uuid4()}"
        # Subject and recipient count only: bodies may contain customer data.
        log.info(
            "email.fake_sent",
            subject=message.subject,
            recipients=len(message.to) + len(message.cc),
            message_id=message_id,
        )
        return message_id
