.PHONY: install format lint typecheck test coverage check build clean

install:
	python -m pip install -e ".[dev]"

format:
	ruff format .
	ruff check --fix .

lint:
	ruff format --check .
	ruff check .

typecheck:
	mypy src

test:
	pytest

coverage:
	pytest --cov=acoes --cov-report=term-missing --cov-fail-under=85

check: lint typecheck coverage

build:
	python -m build

clean:
	rm -rf build dist .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
