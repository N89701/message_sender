import asyncio
import json
import pika
import structlog

from config import settings
from models import NotificationMessage
from notification_service import NotificationService

logger = structlog.get_logger()


class RabbitMQConsumer:
    """RabbitMQ consumer for processing notification messages"""

    def __init__(self):
        self.connection = None
        self.channel = None
        self.notification_service = NotificationService()
        self.is_consuming = False

    async def connect(self):
        """Connect to RabbitMQ"""
        try:
            # Parse RabbitMQ URL
            parameters = pika.URLParameters(settings.RABBITMQ_URL)

            # Create connection
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()

            # Declare queues
            self.channel.queue_declare(
                queue=settings.NOTIFICATION_QUEUE,
                durable=True,  # Queue survives broker restart
                arguments={
                    'x-dead-letter-exchange': '',
                    'x-dead-letter-routing-key': settings.DEAD_LETTER_QUEUE
                }
            )

            self.channel.queue_declare(
                queue=settings.DEAD_LETTER_QUEUE,
                durable=True
            )

            # Set QoS to process one message at a time
            self.channel.basic_qos(prefetch_count=1)
            logger.info("Connected to RabbitMQ successfully")

        except Exception as e:
            logger.error("Failed to connect to RabbitMQ", error=str(e))
            raise

    def process_message(self, channel, method, properties, body):
        """Process incoming message"""
        message_id = None
        try:
            # Parse message
            message_data = json.loads(body.decode('utf-8'))

            # Create NotificationMessage object
            notification = NotificationMessage(**message_data)
            message_id = notification.id

            logger.info(
                "Processing notification message",
                message_id=message_id,
                user_id=notification.user_id
            )

            # Process notification asynchronously
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                success = loop.run_until_complete(
                    self.notification_service.send_notification(notification)
                )
                if success:
                    # Acknowledge message
                    channel.basic_ack(delivery_tag=method.delivery_tag)
                    logger.info(
                        "Message processed successfully", message_id=message_id
                    )
                else:
                    # Check if should retry
                    if self.notification_service.should_retry(notification):
                        # Reject and requeue for retry
                        channel.basic_nack(
                            delivery_tag=method.delivery_tag,
                            requeue=True
                        )
                        logger.info(
                            "Message requeued for retry",
                            message_id=message_id,
                            retry_count=notification.retry_count
                        )
                    else:
                        # Reject without requeue (will go to DLQ)
                        channel.basic_nack(
                            delivery_tag=method.delivery_tag,
                            requeue=False
                        )
                        logger.error(
                            "Message failed permanently",
                            message_id=message_id,
                            retry_count=notification.retry_count
                        )
            finally:
                loop.close()
        except json.JSONDecodeError as e:
            logger.error("Invalid JSON in message", error=str(e))
            # Reject malformed message
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        except Exception as e:
            logger.error(
                "Error processing message",
                message_id=message_id,
                error=str(e)
            )
            # Reject message on error
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    def start_consuming(self):
        """Start consuming messages"""
        try:
            # Set up consumer
            self.channel.basic_consume(
                queue=settings.NOTIFICATION_QUEUE,
                on_message_callback=self.process_message,
                auto_ack=False  # Manual acknowledgment
            )
            self.is_consuming = True
            logger.info(
                f"Started consuming from queue: {settings.NOTIFICATION_QUEUE}"
            )

            # Start consuming
            self.channel.start_consuming()

        except KeyboardInterrupt:
            logger.info("Received interrupt signal, stopping consumer...")
            self.stop_consuming()
        except Exception as e:
            logger.error("Error while consuming", error=str(e))
            self.stop_consuming()
            raise

    def stop_consuming(self):
        """Stop consuming messages"""
        if self.is_consuming and self.channel:
            self.channel.stop_consuming()
            self.is_consuming = False
            logger.info("Stopped consuming messages")

    def close(self):
        """Close connection"""
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            logger.info("RabbitMQ connection closed")


def main():
    """Main function to run the consumer"""
    consumer = RabbitMQConsumer()
    try:
        asyncio.run(consumer.connect())
        consumer.start_consuming()
    except Exception as e:
        logger.error("Consumer failed", error=str(e))
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
