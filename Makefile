# ============================================================================
# OpenMemory Pipeline Management
# ============================================================================

PIPELINE_SOURCE = openmemory.py
DEPLOY_DIR = pipelines

.PHONY: help build up down restart logs clean status shell test test-verbose

# Default target: show help
help:
	@echo
	@echo "Open WebUI Filter Pipe Management Commands:"
	@echo "  make setup          - Initialize the environment (.env file)"
	@echo "  make build          - Build the pipeline image"
	@echo "  make up             - Start the pipeline container"
	@echo "  make down           - Stop the pipeline container"
	@echo "  make clean          - Stop and remove runtime artifacts"
	@echo "  make restart        - Restart the pipeline"
	@echo "  make logs           - Stream pipeline execution logs"
	@echo "  make status         - Check if the pipeline container is running"
	@echo "  make shell          - Open a terminal inside the running pipeline"
	@echo
	@echo "Testing & Inspection:"
	@echo "  make test           - View summarized memories"
	@echo "  make test-verbose   - View full JSON metadata"

# Initialize environment
setup:
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo ".env file created from .env.example. Please edit it with your settings."; \
	else \
		echo ".env file already exists."; \
	fi

# Check if the main mem0 stack is running
check-network:
	@docker network inspect openmemory_default >/dev/null 2>&1 || \
	(echo "Error: openmemory_default network not found. Is the main mem0 stack running?" && exit 1)

# Build the custom image with mem0ai pre-installed dependencies
build: check-network
	@echo "Preparing $(DEPLOY_DIR)..."
	mkdir -p $(DEPLOY_DIR)
	@echo "Copying source to runtime location..."
	cp $(PIPELINE_SOURCE) $(DEPLOY_DIR)/$(PIPELINE_SOURCE)
	@echo "Building Docker image..."
	docker compose up -d --build

up:
	docker compose up -d

down:
	docker compose down

# Stop container and remove localized cache/data while preserving settings
clean: down
	@echo "Cleaning runtime artifacts while preserving settings..."
	rm -f $(DEPLOY_DIR)/$(PIPELINE_SOURCE)
	find $(DEPLOY_DIR) -name "__pycache__" -type d -exec rm -rf {} +
	@echo "Cleanup complete. Settings in $(DEPLOY_DIR)/openmemory/ remain untouched."

restart: down up

logs:
	docker compose logs -f

status:
	docker compose ps

# Access the container for manual debugging
shell:
	docker compose exec pipelines /bin/bash

# Inspection Shortcuts
test:
	python test/test-memories.py

test-verbose:
	python test/test-memories-verbose.py