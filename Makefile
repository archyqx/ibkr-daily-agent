SHELL := /bin/sh
.PHONY: bootstrap up down test lint fmt

bootstrap:
	@echo "bootstrap placeholder (install Poetry, create envs, etc.)"

up:
	docker compose -f docker-compose-data.yml -f docker-compose.yml up -d

down:
	docker compose -f docker-compose-data.yml -f docker-compose.yml down

test:
	@echo "test placeholder"

lint:
	@echo "lint placeholder"

fmt:
	@echo "fmt placeholder"
