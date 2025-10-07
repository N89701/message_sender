import signal
import sys
import structlog
from multiprocessing import Process

from config import settings
from api_server import main as api_main
from rabbitmq_consumer import main as consumer_main


structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


def signal_handler(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}, shutting down...")
    sys.exit(0)


def run_api():
    """Run API server"""
    logger.info(
        "Starting API server", host=settings.API_HOST, port=settings.API_PORT
    )
    api_main()


def run_consumer():
    """Run RabbitMQ consumer"""
    logger.info("Starting RabbitMQ consumer")
    consumer_main()


def main():
    """Main function"""
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    logger.info("Starting Notification Service", version="1.0.0")
    api_process = Process(target=run_api, name="API-Server")
    api_process.start()
    consumer_process = Process(target=run_consumer, name="RabbitMQ-Consumer")
    consumer_process.start()
    try:
        api_process.join()
        consumer_process.join()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
        api_process.terminate()
        consumer_process.terminate()
        api_process.join(timeout=5)
        consumer_process.join(timeout=5)
        if api_process.is_alive():
            api_process.kill()
        if consumer_process.is_alive():
            consumer_process.kill()
        logger.info("Shutdown completed")


if __name__ == "__main__":
    main()
