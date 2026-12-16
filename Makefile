SHELL := /usr/bin/env bash

PYTHON := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
RUFF := $(if $(wildcard .venv/bin/ruff),.venv/bin/ruff,ruff)
MYPY := $(if $(wildcard .venv/bin/mypy),.venv/bin/mypy,mypy)
PYTEST := $(if $(wildcard .venv/bin/pytest),.venv/bin/pytest,pytest)
LINT_IMPORTS := $(if $(wildcard .venv/bin/lint-imports),.venv/bin/lint-imports,lint-imports)
ALEMBIC := $(if $(wildcard .venv/bin/alembic),.venv/bin/alembic,alembic)
PNPM := pnpm
COMPOSE := docker compose -f infra/docker-compose.yml -f infra/docker-compose.override.yml

.PHONY: up down dev lint fmt typecheck test test-int test-e2e eval manifest migrate seed build sandbox-image

up:
	$(COMPOSE) up -d postgres redis minio searxng

down:
	$(COMPOSE) down --remove-orphans

dev:
	$(COMPOSE) up --build

lint:
	$(RUFF) check .
	$(LINT_IMPORTS)
	$(PNPM) lint

fmt:
	$(RUFF) format .
	$(RUFF) check --fix .

typecheck:
	$(MYPY) --strict --namespace-packages --explicit-package-bases packages
	@if [ -d apps ]; then $(MYPY) apps; fi
	$(PNPM) typecheck

test:
	$(PYTEST) -m unit
	$(PNPM) test

test-int:
	$(PYTEST) -m integration

test-e2e:
	$(PNPM) --filter @agent/web exec playwright test

eval:
	$(PYTHON) -m evals.runner --mode mock

manifest:
	$(PYTHON) scripts/check_manifest.py

migrate:
	$(ALEMBIC) -c packages/db/migrations/alembic.ini upgrade head

seed:
	$(PYTHON) -m packages.db.seeds.dev_seed

build:
	$(PNPM) --filter @agent/contracts run build
	$(PNPM) build

sandbox-image:
	docker build -t manus-sandbox:latest -f packages/sandbox/image/Dockerfile .
