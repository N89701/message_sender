import aiohttp
from typing import Optional
import structlog

from config import settings
from .base import NotificationProvider
from models import NotificationMessage, UserContact

logger = structlog.get_logger()


class SMSProvider(NotificationProvider):
    """SMS notification provider"""

    def __init__(self):
        super().__init__("sms")
        self.api_key = settings.SMS_API_KEY
        self.api_url = settings.SMS_API_URL

    def can_send(self, contacts: UserContact) -> bool:
        """Check if SMS can be sent to given contacts"""
        return contacts.phone is not None and bool(contacts.phone.strip())

    def get_required_contact(self, contacts: UserContact) -> Optional[str]:
        """Get phone number"""
        return contacts.phone

    async def send(self, message: NotificationMessage) -> bool:
        """Send SMS notification"""
        try:
            if not self.can_send(message.contacts):
                logger.error(
                    "SMS provider cannot send - no phone number",
                    message_id=message.id,
                    user_id=message.user_id
                )
                return False

            # Prepare SMS payload
            payload = {
                "api_key": self.api_key,
                "to": message.contacts.phone,
                "message": f"{message.title}\n\n{message.content}",
                "from": "NotificationService"
            }

            # Send SMS
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.api_url,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        if result.get("success", False):
                            logger.info(
                                "SMS sent successfully",
                                message_id=message.id,
                                user_id=message.user_id,
                                phone=message.contacts.phone
                            )
                            return True
                        else:
                            logger.error(
                                "SMS API returned error",
                                message_id=message.id,
                                user_id=message.user_id,
                                error=result.get("error", "Unknown error")
                            )
                            return False
                    else:
                        logger.error(
                            "SMS API HTTP error",
                            message_id=message.id,
                            user_id=message.user_id,
                            status=response.status
                        )
                        return False

        except aiohttp.ClientError as e:
            logger.error(
                "SMS network error",
                message_id=message.id,
                user_id=message.user_id,
                error=str(e)
            )
            return False
        except Exception as e:
            logger.error(
                "Failed to send SMS",
                message_id=message.id,
                user_id=message.user_id,
                error=str(e)
            )
            return False
