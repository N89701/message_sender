from aiohttp import web, web_request
from aiohttp.web_response import Response
import structlog
from datetime import datetime, timezone

from config import settings
from models import NotificationRequest, NotificationMessage
from rabbitmq_producer import RabbitMQProducer

logger = structlog.get_logger()


class APIServer:
    """Simple HTTP API server for notification service"""

    def __init__(self):
        self.app = web.Application()
        self.producer = RabbitMQProducer()
        self.setup_routes()

    def setup_routes(self):
        """Setup API routes"""
        self.app.router.add_post('/notifications/send', self.send_notification)
        self.app.router.add_get('/health', self.health_check)

    async def send_notification(self, request: web_request.Request) -> Response:
        """
        Send a single notification
        POST /notifications/send
        """
        try:
            data = await request.json()

            # Validate request
            notification_request = NotificationRequest(**data)

            # Create notification message
            notification = NotificationMessage(
                user_id=notification_request.user_id,
                contacts=notification_request.contacts,
                title=notification_request.title,
                content=notification_request.content,
                notification_type=notification_request.notification_type,
                priority=notification_request.priority,
                metadata=notification_request.metadata
            )

            # Send to RabbitMQ queue
            success = self.producer.send_message(notification)

            if success:
                logger.info(
                    "Notification queued successfully",
                    message_id=notification.id,
                    user_id=notification.user_id
                )

                response_data = {
                    'id': notification.id,
                    'status': notification.status,
                    'message': 'Notification queued for processing'
                }

                return web.json_response(response_data, status=201)
            else:
                logger.error(
                    "Failed to queue notification",
                    message_id=notification.id,
                    user_id=notification.user_id
                )

                return web.json_response(
                    {'error': 'Failed to queue notification for processing'},
                    status=500
                )

        except Exception as e:
            logger.error("Error processing notification request", error=str(e))
            return web.json_response({'error': str(e)}, status=400)

    async def health_check(self, request: web_request.Request) -> Response:
        return web.json_response(
            {
                'status': 'healthy',
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'service': 'notification-service'
            }
        )

    async def startup(self, app):
        """Startup handler"""
        self.producer.connect()
        logger.info("API server started successfully")

    async def cleanup(self, app):
        """Cleanup handler"""
        self.producer.close()
        logger.info("API server shutdown completed")

    def run(self):
        """Run the API server"""
        self.app.on_startup.append(self.startup)
        self.app.on_cleanup.append(self.cleanup)
        logger.info(
            f"Starting API server on {settings.API_HOST}:{settings.API_PORT}"
        )
        web.run_app(self.app, host=settings.API_HOST, port=settings.API_PORT)


def main():
    """Main function to run the API server"""
    server = APIServer()
    server.run()


if __name__ == "__main__":
    main()
