.DEFAULT_GOAL := help

PYTHON ?= python3
VENV_PYTHON := .venv/bin/python

.PHONY: help setup up check

help:
	@printf '%s\n' \
	    'make setup   Create .venv and install project dependencies' \
	    'make up      Open Bash with .venv active (type exit to return)' \
	    'make check   Set up the environment, check dependencies, and run tests' \
	    'make help    List available targets' \
	    'Set PYTHON=python3.11 to select an interpreter when creating .venv.'

setup: .venv/.requirements-installed

up: setup
	@bash --rcfile .venv/bin/activate -i

.venv/.created:
	@"$(PYTHON)" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else "WSN requires Python 3.11 or newer")'
	"$(PYTHON)" -m venv .venv
	@touch $@

.venv/.requirements-installed: requirements.txt .venv/.created
	$(VENV_PYTHON) -m pip install -r requirements.txt
	@touch $@

check: setup
	$(VENV_PYTHON) -m pip check
	$(VENV_PYTHON) -m pytest
