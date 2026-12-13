# Makefile für die häufigsten Entwicklungsaufgaben
UV ?= uv
PYTEST_ARGS ?=

.PHONY: help install test test-all cov lint fmt fix docs build check clean

help:  ## Zeigt diese Hilfe
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Abhängigkeiten (inkl. Dev-Gruppe) installieren
	$(UV) sync

test:  ## Unit-Tests ohne einvoice-Binary (mit Coverage)
	$(UV) run pytest -m "not integration" $(PYTEST_ARGS)

test-all:  ## Alle Tests inkl. Integration (braucht einvoice)
	$(UV) run pytest $(PYTEST_ARGS)

cov:  ## Coverage-Bericht im Terminal
	$(UV) run pytest -m "not integration" --cov-report=term-missing $(PYTEST_ARGS)

lint:  ## ruff check + Formatprüfung
	$(UV) run ruff check .
	$(UV) run ruff format --check .

fmt:  ## Code formatieren
	$(UV) run ruff format .
	$(UV) run ruff check --fix .

fix: fmt  ## Alias für fmt

docs:  ## Doku lokal anzeigen (http://127.0.0.1:8000)
	$(UV) run --group docs mkdocs serve

build:  ## Wheel und SDist nach dist/ bauen
	$(UV) build
	$(UV) run --with twine twine check dist/*

check: lint test  ## Was CI prüft

clean:  ## Build-Artefakte und Caches entfernen
	rm -rf dist site .pytest_cache .ruff_cache .coverage htmlcov
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
