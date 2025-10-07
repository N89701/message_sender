import aiohttp
from typing import Optional
import structlog

from config import settings
from .base import NotificationProvider
from models import NotificationMessage, UserContact

logger = structlog.get_logger()


class TelegramProvider(NotificationProvider):
    """Telegram notification provider"""

    def __init__(self):
        super().__init__("telegram")
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.api_url = f"{settings.TELEGRAM_API_URL}{self.bot_token}"

    def can_send(self, contacts: UserContact) -> bool:
        """Check if Telegram message can be sent to given contacts"""
        return contacts.telegram_chat_id is not None and bool(
            contacts.telegram_chat_id.strip()
        )

    def get_required_contact(self, contacts: UserContact) -> Optional[str]:
        """Get Telegram chat ID"""
        return contacts.telegram_chat_id

    async def send(self, message: NotificationMessage) -> bool:
        """Send Telegram notification"""
        try:
            if not self.can_send(message.contacts):
                logger.error(
                    "Telegram provider cannot send - no chat ID",
                    message_id=message.id,
                    user_id=message.user_id
                )
                return False

            # Prepare message text
            text = f"🔔 *{message.title}*\n\n{message.content}"

            # Prepare payload
            payload = {
                "chat_id": message.contacts.telegram_chat_id,
                "text": text,
                "parse_mode": "Markdown",
                "disable_web_page_preview": True
            }

            # Send message
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.api_url}/sendMessage",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        if result.get("ok", False):
                            logger.info(
                                "Telegram message sent successfully",
                                message_id=message.id,
                                user_id=message.user_id,
                                chat_id=message.contacts.telegram_chat_id
                            )
                            return True
                        else:
                            logger.error(
                                "Telegram API returned error",
                                message_id=message.id,
                                user_id=message.user_id,
                                error=result.get(
                                    "description", "Unknown error"
                                )
                            )
                            return False
                    else:
                        logger.error(
                            "Telegram API HTTP error",
                            message_id=message.id,
                            user_id=message.user_id,
                            status=response.status
                        )
                        return False

        except aiohttp.ClientError as e:
            logger.error(
                "Telegram network error",
                message_id=message.id,
                user_id=message.user_id,
                error=str(e)
            )
            return False
        except Exception as e:
            logger.error(
                "Failed to send Telegram message",
                message_id=message.id,
                user_id=message.user_id,
                error=str(e)
            )
            return False
