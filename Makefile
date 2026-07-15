# Human Safety Simulator — Codespaces-first developer commands
export PATH := $(HOME)/.local/bin:$(PATH)

.PHONY: setup dev lint format typecheck test build clean migrate seed demo-seed demo-reset api worker web db-up db-down adversarial-ci adversarial-heavy adversarial-artifact

setup:
	npm install
	uv sync --all-packages --group dev --group synthesize
	@if [ ! -f .env ]; then cp .env.example .env; fi
	@mkdir -p .data/storage
	@echo "Setup complete. Start Postgres with: make db-up"

db-up:
	docker compose -f infra/docker-compose.yml up -d

db-down:
	docker compose -f infra/docker-compose.yml down

migrate:
	cd services/api && DATABASE_URL=$${DATABASE_URL:-postgresql+psycopg://hss:hss@localhost:5432/hss} uv run alembic upgrade head

seed:
	cd services/api && uv run python -m hss_api.cli_seed

demo-seed:
	cd services/api && DEMO_SEED_ENABLED=$${DEMO_SEED_ENABLED:-true} uv run python -m hss_api.cli_demo_seed

demo-reset:
	cd services/api && DEMO_SEED_ENABLED=$${DEMO_SEED_ENABLED:-true} uv run python -m hss_api.cli_demo_reset

adversarial-ci:
	uv run pytest tests/adversarial/test_ci_safe.py -q

adversarial-heavy:
	uv run pytest tests/adversarial -m adversarial_heavy -q

adversarial-artifact:
	uv run python -m tests.adversarial.generate_results --suite ci_safe --out tests/adversarial/artifacts/validation-results.json

dev:
	@echo "Start services in separate terminals:"
	@echo "  make db-up"
	@echo "  make migrate"
	@echo "  make seed"
	@echo "  make demo-seed   # optional fictional liver demo"
	@echo "  make api"
	@echo "  make worker"
	@echo "  make web"

api:
	cd services/api && uv run uvicorn hss_api.main:app --reload --host $${API_HOST:-0.0.0.0} --port $${API_PORT:-8000}

worker:
	uv run --package hss-worker python -m hss_worker.main --once

web:
	npm run dev --workspace=web

format:
	npm run format
	uv run ruff format services/api/src services/api/tests services/worker/src services/worker/tests scientific/src scientific/tests tests/adversarial

lint:
	npm run lint
	uv run ruff check services/api/src services/api/tests services/worker/src services/worker/tests scientific/src scientific/tests tests/adversarial

typecheck:
	npm run typecheck
	uv run mypy services/api/src/hss_api services/worker/src/hss_worker scientific/src/hss_scientific

test:
	npm run test
	uv run pytest scientific/tests services/api/tests services/worker/tests tests/adversarial/test_ci_safe.py -q

build:
	npm run build
	uv build --all-packages

clean:
	rm -rf .venv apps/web/.next apps/web/out .data
	find . -type d -name __pycache__ -not -path './node_modules/*' -prune -exec rm -rf {} +
	find . -type d -name .mypy_cache -prune -exec rm -rf {} +
	find . -type d -name .pytest_cache -prune -exec rm -rf {} +
	find . -type d -name dist -not -path './node_modules/*' -prune -exec rm -rf {} +
