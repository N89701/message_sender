import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
import structlog

from config import settings
from .base import NotificationProvider
from models import NotificationMessage, UserContact

logger = structlog.get_logger()


class EmailProvider(NotificationProvider):
    """Email notification provider using SMTP"""

    def __init__(self):
        super().__init__("email")
        self.smtp_host = settings.EMAIL_SMTP_HOST
        self.smtp_port = settings.EMAIL_SMTP_PORT
        self.username = settings.EMAIL_USERNAME
        self.password = settings.EMAIL_PASSWORD
        self.from_email = settings.EMAIL_FROM or settings.EMAIL_USERNAME

    def can_send(self, contacts: UserContact) -> bool:
        """Check if email can be sent to given contacts"""
        return contacts.email is not None and bool(contacts.email.strip())

    def get_required_contact(self, contacts: UserContact) -> Optional[str]:
        """Get email address"""
        return contacts.email

    async def send(self, message: NotificationMessage) -> bool:
        """Send email notification"""
        try:
            if not self.can_send(message.contacts):
                logger.error(
                    "Email provider cannot send - no email address",
                    message_id=message.id,
                    user_id=message.user_id
                )
                return False
            # Create email message
            email_msg = MIMEMultipart()
            email_msg['From'] = self.from_email
            email_msg['To'] = message.contacts.email
            email_msg['Subject'] = message.title
            # Add body
            body = MIMEText(message.content, 'plain', 'utf-8')
            email_msg.attach(body)
            # Send email
            await aiosmtplib.send(
                email_msg,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.username,
                password=self.password,
                use_tls=True,
                start_tls=True
            )
            logger.info(
                "Email sent successfully",
                message_id=message.id,
                user_id=message.user_id,
                email=message.contacts.email
            )
            return True
        except Exception as e:
            logger.error(
                "Failed to send email",
                message_id=message.id,
                user_id=message.user_id,
                error=str(e)
            )
            return False
