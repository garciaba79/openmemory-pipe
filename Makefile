# ============================================================================
# OpenMemory Pipeline Management
# ============================================================================

PIPELINE_SOURCE = openmemory.py
DEPLOY_DIR = pipelines

.PHONY: help build up down restart logs clean status shell

# Default target: show help
help:
	@echo
	@echo "OpenMemory Pipeline Management Commands:"
	@echo
	@echo "  make build      - Build the pipeline image (installs dependencies)"
	@echo "  make up         - Start the pipeline container in background"
	@echo "  make down       - Stop the pipeline container"
	@echo "  make restart    - Restart the pipeline"
	@echo "  make logs       - Stream pipeline execution logs"
	@echo "  make clean      - Stop container and remove localized cache/data"
	@echo "  make status     - Check if the pipeline container is running"
	@echo "  make shell      - Open a terminal inside the running pipeline"

# Build the custom image with mem0ai pre-installed
build:
	@echo "Make pipeline folder..."
	mkdir -p $(DEPLOY_DIR)
	@echo "Copying script to $(DEPLOY_DIR)..."
	cp $(PIPELINE_SOURCE) $(DEPLOY_DIR)/
	@echo "Starting Docker containers..."
	docker compose up -d --build

# Start the pipeline (detached mode)
up:
	docker compose up -d

# Stop the pipeline (non-destructive)
down:
	docker compose down

# Full restart cycle
restart: down up

# Follow logs - useful for seeing mem0 search/add operations
logs:
	docker compose logs -f

# Tidy up local execution artifacts without touching core DB volumes
clean:
	@echo "Cleaning deployment directory..."
	# We only remove the contents of the deploy dir, not the dir itself
	# and specifically NOT the source file in the root.
	rm -rf $(DEPLOY_DIR)/*

# Check the health of the container
status:
	docker compose ps

# Access the container for manual debugging
shell:
	docker compose exec pipelines /bin/bash