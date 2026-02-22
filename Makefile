PY ?= .venv/bin/python

.PHONY: venv install lint fmt test typecheck demo check

venv:
	python3 -m venv .venv

install:
	$(PY) -m pip install -e ".[dev,chain,llm,pdf]"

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

demo:
	$(PY) -m stablecoin_agent.cli pay examples/invoice-acme.txt --offline --fake-chain

check: lint typecheck test
