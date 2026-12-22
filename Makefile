# Task runner (D-011). Targets run through uv, so only uv and make are needed.
.PHONY: setup test lint format typecheck check demo bench docs

setup:
	uv sync

test:
	uv run pytest -q $(PYTEST_ARGS)

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .

typecheck:
	uv run mypy

check: lint typecheck test

demo:
	@echo "make demo: not built yet, E09 (First demo & README v1) adds it" >&2
	@exit 1

bench:
	@echo "make bench: not built yet, E02-S08 (Benchmark the engine against the GA budget) adds it" >&2
	@exit 1

docs:
	@echo "make docs: not built yet, E21-S02 (Publish the docs site skeleton) adds it" >&2
	@exit 1
