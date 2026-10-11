"""Email port (ARCHITECTURE.md §4.5). Providers implement EmailSender; the outbox worker picks
one by configuration (settings.email_provider), so changing provider is not a code change."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class EmailMessage:
    to: list[str]
    subject: str
    body_text: str
    body_html: str
    cc: list[str] = field(default_factory=list)


class EmailSendError(Exception):
    """Sending failed. permanent=True means retrying cannot help (e.g. a rejected address), so
    the outbox marks the row failed at once instead of backing off."""

    def __init__(self, message: str, *, permanent: bool = False) -> None:
        super().__init__(message)
        self.permanent = permanent


class EmailSender(Protocol):
    async def send(self, message: EmailMessage) -> str:
        """Sends the message and returns the provider's message ID."""
        ...
