import pika
import structlog

from config import settings
from models import NotificationMessage

logger = structlog.get_logger()


class RabbitMQProducer:
    """RabbitMQ producer for sending notification messages"""

    def __init__(self):
        self.connection = None
        self.channel = None

    def connect(self):
        """Connect to RabbitMQ"""
        try:
            # Parse RabbitMQ URL
            parameters = pika.URLParameters(settings.RABBITMQ_URL)

            # Create connection
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()

            # Declare queue
            self.channel.queue_declare(
                queue=settings.NOTIFICATION_QUEUE,
                durable=True,  # Queue survives broker restart
                arguments={
                    'x-dead-letter-exchange': '',
                    'x-dead-letter-routing-key': settings.DEAD_LETTER_QUEUE
                }
            )
            logger.info("Connected to RabbitMQ producer successfully")

        except Exception as e:
            logger.error("Failed to connect RabbitMQ producer", error=str(e))
            raise

    def send_message(self, notification: NotificationMessage) -> bool:
        """Send notification message to RabbitMQ queue."""
        try:
            # Convert notification to JSON
            message_body = notification.json()

            # Publish message
            self.channel.basic_publish(
                exchange='',
                routing_key=settings.NOTIFICATION_QUEUE,
                body=message_body,
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                    message_id=notification.id,
                    timestamp=int(notification.created_at.timestamp())
                )
            )

            logger.info(
                "Message sent to RabbitMQ",
                message_id=notification.id,
                queue=settings.NOTIFICATION_QUEUE
            )
            return True

        except Exception as e:
            logger.error(
                "Failed to send message to RabbitMQ",
                message_id=notification.id,
                error=str(e)
            )
            return False

    def close(self):
        """Close connection"""
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            logger.info("RabbitMQ producer connection closed")
