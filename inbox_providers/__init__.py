"""
Inbox provider interfaces and implementations for email verification testing.
"""
from typing import Protocol, runtime_checkable
from dataclasses import dataclass
from datetime import datetime


@dataclass
class EmailMessage:
    """Represents an email message received in an inbox."""
    message_id: str
    subject: str
    sender: str
    recipient: str
    body: str
    html: str
    received_at: datetime


@runtime_checkable
class InboxProvider(Protocol):
    """Protocol that all inbox providers must implement."""
    
    async def create_inbox(self) -> dict:
        """Create a new inbox and return its details."""
        ...
    
    async def get_messages(self, inbox_id: str) -> list[EmailMessage]:
        """Retrieve all messages for the given inbox."""
        ...
    
    async def get_latest_message(self, inbox_id: str) -> EmailMessage | None:
        """Get the most recent message from the inbox."""
        ...
    
    async def wait_for_message(
        self, 
        inbox_id: str, 
        timeout: int = 60, 
        poll_interval: int = 5
    ) -> EmailMessage | None:
        """Wait for a message to arrive in the inbox."""
        ...
    
    async def close(self):
        """Clean up any resources used by the provider."""
        ...


class InboxProviderError(Exception):
    """Base exception for inbox provider errors."""
    pass


class InboxCreationError(InboxProviderError):
    """Raised when an inbox cannot be created."""
    pass


class MessageRetrievalError(InboxProviderError):
    """Raised when messages cannot be retrieved from an inbox."""
    pass
