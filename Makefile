.PHONY: help build up down logs test clean lint format

help: ## Show this help message
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

build: ## Build Docker images
	docker-compose build

up: ## Start all services
	docker-compose up -d

down: ## Stop all services
	docker-compose down

logs: ## Show logs for all services
	docker-compose logs -f

logs-service: ## Show service logs
	docker-compose logs -f notification-service

test: ## Run tests
	python -m pytest tests/ -v

test-client: ## Run test client
	python test_client.py

lint: ## Run linter
	flake8 . --exclude=venv,__pycache__

format: ## Format code with black
	black . --exclude=venv

clean: ## Clean up containers and volumes
	docker-compose down -v --remove-orphans
	docker system prune -f

setup: ## Initial setup
	cp env.example .env
	@echo "Please edit .env file with your configuration"

health: ## Check service health
	curl -f http://localhost:8080/health || echo "Service is not running"

rabbitmq-ui: ## Open RabbitMQ management UI
	@echo "Opening RabbitMQ management UI..."
	@echo "URL: http://localhost:15672"
	@echo "Username: admin"
	@echo "Password: password"
