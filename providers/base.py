from abc import ABC, abstractmethod
from typing import Optional
from models import NotificationMessage, UserContact


class NotificationProvider(ABC):
    """Base class for all notification providers"""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    async def send(self, message: NotificationMessage) -> bool:
        pass

    @abstractmethod
    def can_send(self, contacts: UserContact) -> bool:
        """Check if provider can send to given contacts."""
        pass

    @abstractmethod
    def get_required_contact(self, contacts: UserContact) -> Optional[str]:
        """Get the required contact information for this provider."""
        pass
