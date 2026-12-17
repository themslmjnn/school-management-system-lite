dev:
	uv run uvicorn school_management_system_lite.main:app --reload

format:
	uv run ruff format .

check-format:
	uv run ruff format --check .

lint-all:
	uv run ruff check .

typecheck-all:
	uv run mypy .

mig-auto:
	uv run alembic revision --autogenerate -m "$(m)"

mig-empty:
	uv run alembic revision -m "$(m)"

migrate:
	uv run alembic upgrade head