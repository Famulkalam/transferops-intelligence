.DEFAULT_GOAL := help

.PHONY: help sync lint format format-check typecheck test coverage verify security build check

help:
	@echo "TransferOps Intelligence - Development commands"
	@echo ""
	@echo "make sync          Synchronise locked dependencies"
	@echo "make lint          Run Ruff linting"
	@echo "make format        Format Python source"
	@echo "make format-check  Verify code formatting"
	@echo "make typecheck     Run strict mypy checks"
	@echo "make test          Execute automated tests"
	@echo "make coverage      Execute tests with coverage"
	@echo "make verify        Run independent foundation checks"
	@echo "make security      Run repository pre-commit checks"
	@echo "make build         Build wheel and source distribution"
	@echo "make check         Run consolidated quality controls"

sync:
	uv sync --locked

lint:
	uv run --locked ruff check .

format:
	uv run --locked ruff check --fix src tests scripts
	uv run --locked ruff format src tests scripts

format-check:
	uv run --locked ruff format --check .

typecheck:
	uv run --locked mypy src tests scripts

test:
	uv run --locked pytest

coverage:
	uv run --locked pytest --cov=transferops --cov-report=term-missing

verify:
	uv run --locked python scripts/verify_foundation.py
	uv run --locked python scripts/verify_domain_specification.py
	uv run --locked python scripts/verify_architecture.py
	uv run --locked python scripts/verify_foundation_plan.py

security:
	uv run --locked pre-commit run --all-files

build:
	uv build --no-sources

check:
	uv lock --check
	uv pip check
	$(MAKE) lint
	$(MAKE) format-check
	$(MAKE) typecheck
	$(MAKE) coverage
	$(MAKE) verify
	$(MAKE) build
	@echo ""
	@echo "ALL ENGINEERING QUALITY CHECKS PASSED"

.PHONY: generate-data verify-data
generate-data:
	uv run --locked python scripts/generate_synthetic_data.py

verify-data:
	uv run --locked python scripts/generate_synthetic_data.py --verify-only

# Stage 2 local database commands; live integration is explicitly opt-in.
.PHONY: db-up db-migrate db-load verify-db test-db db-stop db-status

db-up:
	uv run --locked python scripts/manage_database.py up

db-migrate:
	uv run --locked python scripts/manage_database.py migrate

db-load:
	uv run --locked python scripts/manage_database.py load

verify-db:
	uv run --locked python scripts/manage_database.py verify

test-db:
	TRANSFEROPS_LIVE_DB=1 uv run --locked pytest tests/integration/test_postgres_controls.py -v

db-stop:
	uv run --locked python scripts/manage_database.py stop

db-status:
	uv run --locked python scripts/manage_database.py status

.PHONY: reconcile-baseline

reconcile-baseline:
	uv run --locked python scripts/run_reconciliation.py

.PHONY: test-operations-pilot test-operations-live

test-operations-pilot:
	uv run --locked pytest tests/unit/test_advanced_operations.py tests/unit/test_batch_assessment.py

test-operations-live:
	TRANSFEROPS_LIVE_DB=1 uv run --locked pytest tests/integration/test_batch_postgres.py

.PHONY: persist-assessments verify-assessments

persist-assessments:
	uv run --locked python scripts/persist_operations.py

verify-assessments:
	uv run --locked python scripts/persist_operations.py --verify-only

.PHONY: journal-demo verify-journal verify-assessment-history

journal-demo:
	uv run --locked python scripts/run_journal_demo.py

verify-journal:
	uv run --locked python scripts/run_journal_demo.py --verify-only

verify-assessment-history:
	uv run --locked python scripts/verify_assessment_history.py

.PHONY: monitor-operations

monitor-operations:
	uv run --locked python scripts/run_monitoring.py

.PHONY: api-smoke api-serve

api-smoke:
	uv run --locked python scripts/run_operations_api.py

api-serve:
	uv run --locked python scripts/run_operations_api.py --serve

.PHONY: n8n-pilot

n8n-pilot:
	uv run --locked python scripts/run_n8n_pilot.py

.PHONY: n8n-intake

n8n-intake:
	uv run --locked python scripts/run_n8n_intake.py

.PHONY: n8n-review

n8n-review:
	uv run --locked python scripts/run_n8n_review.py

.PHONY: investigation-baseline verify-investigation-baseline

investigation-baseline:
	uv run --locked python scripts/run_investigation_baseline.py

verify-investigation-baseline:
	uv run --locked python scripts/run_investigation_baseline.py --verify-only

.PHONY: local-model-pilot verify-local-model-pilot

local-model-pilot:
	uv run --locked python scripts/run_local_model_pilot.py

verify-local-model-pilot:
	uv run --locked python scripts/run_local_model_pilot.py --verify-only

.PHONY: verify-console console console-review-demo

verify-console:
	uv run --locked python scripts/run_verified_console.py

console:
	uv run --locked python scripts/run_verified_console.py --serve

console-review-demo:
	uv run --locked python scripts/run_verified_console.py --serve --allow-reviews
