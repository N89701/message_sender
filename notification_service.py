import structlog
from datetime import datetime, timezone
from typing import List
from tenacity import retry, stop_after_attempt, wait_exponential

from config import settings
from models import NotificationMessage, NotificationStatus, NotificationType
from providers import EmailProvider, SMSProvider, TelegramProvider

logger = structlog.get_logger()


class NotificationService:
    """Main notification service with retry logic and fallback providers"""

    def __init__(self):
        self.providers = {
            NotificationType.EMAIL: EmailProvider(),
            NotificationType.SMS: SMSProvider(),
            NotificationType.TELEGRAM: TelegramProvider()
        }

        # Priority order for fallback (from highest to lowest priority)
        self.priority_order = settings.NOTIFICATION_PRIORITIES

    def get_available_providers(
        self, message: NotificationMessage
    ) -> List[NotificationType]:
        """
        Get list of available providers for the message, ordered by priority.
        """
        available = []

        # If specific type is requested, check if it's available
        if message.notification_type:
            provider = self.providers[message.notification_type]
            if provider.can_send(message.contacts):
                available.append(message.notification_type)
                return available

        # Otherwise, return all available providers in priority order
        for provider_name in self.priority_order:
            try:
                provider_type = NotificationType(provider_name)
                provider = self.providers[provider_type]
                if provider.can_send(message.contacts):
                    available.append(provider_type)
            except ValueError:
                logger.warning(
                    f"Unknown provider in priority list: {provider_name}"
                )

        return available

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def send_with_provider(
        self, message: NotificationMessage, provider_type: NotificationType
    ) -> bool:
        """Send message using specific provider with retry logic"""
        provider = self.providers[provider_type]
        logger.info(
            "Attempting to send notification",
            message_id=message.id,
            user_id=message.user_id,
            provider=provider_type.value,
            attempt=message.retry_count + 1
        )
        success = await provider.send(message)
        if success:
            logger.info(
                "Notification sent successfully",
                message_id=message.id,
                user_id=message.user_id,
                provider=provider_type.value
            )
        else:
            logger.warning(
                "Failed to send notification",
                message_id=message.id,
                user_id=message.user_id,
                provider=provider_type.value
            )
        return success

    async def send_notification(self, message: NotificationMessage) -> bool:
        """Send notification with fallback logic."""
        # Update message status
        message.status = NotificationStatus.IN_PROGRESS
        message.updated_at = datetime.now(timezone.utc)

        # Get available providers in priority order
        available_providers = self.get_available_providers(message)

        if not available_providers:
            logger.error(
                "No available providers for notification",
                message_id=message.id,
                user_id=message.user_id
            )
            message.status = NotificationStatus.FAILED
            message.updated_at = datetime.now(timezone.utc)
            return False

        logger.info(
            "Available providers for notification",
            message_id=message.id,
            user_id=message.user_id,
            providers=[p.value for p in available_providers]
        )

        # Try each provider in priority order
        last_error = None
        for provider_type in available_providers:
            try:
                success = await self.send_with_provider(message, provider_type)
                if success:
                    message.status = NotificationStatus.DELIVERED
                    message.notification_type = provider_type
                    message.updated_at = datetime.now(timezone.utc)
                    return True
                else:
                    message.retry_count += 1
                    last_error = f"Provider {provider_type.value} failed"
            except Exception as e:
                message.retry_count += 1
                last_error = str(e)
                logger.error(
                    "Exception while sending notification",
                    message_id=message.id,
                    user_id=message.user_id,
                    provider=provider_type.value,
                    error=str(e)
                )

        # All providers failed
        logger.error(
            "All providers failed for notification",
            message_id=message.id,
            user_id=message.user_id,
            last_error=last_error
        )

        if message.retry_count < message.max_retries:
            message.status = NotificationStatus.RETRY
        else:
            message.status = NotificationStatus.FAILED

        message.updated_at = datetime.now(timezone.utc)
        return False

    def should_retry(self, message: NotificationMessage) -> bool:
        """Check if message should be retried"""
        return (
            message.status == NotificationStatus.RETRY and
            message.retry_count < message.max_retries
        )

    def get_retry_delay(self, message: NotificationMessage) -> int:
        """Calculate retry delay based on retry count"""
        # Exponential backoff: 5, 10, 20 seconds
        return settings.RETRY_DELAY * (2 ** message.retry_count)
