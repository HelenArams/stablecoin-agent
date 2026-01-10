PY ?= .venv/bin/python

.PHONY: venv install lint fmt test typecheck

venv:
	python3 -m venv .venv

install:
	$(PY) -m pip install -e ".[dev]"

lint:
	$(PY) -m ruff check src tests
	$(PY) -m ruff format --check src tests

fmt:
	$(PY) -m ruff format src tests
	$(PY) -m ruff check --fix src tests

typecheck:
	$(PY) -m mypy src

test:
	$(PY) -m pytest
