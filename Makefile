.DEFAULT_GOAL := help

PYTHON ?= python3

.PHONY: help setup up check sprint7

help:
	@printf '%s\n' \
	    'make setup   Create .venv and install project dependencies' \
	    'make up      Open Bash with .venv active (type exit to return)' \
	    'make check   Set up the environment, check dependencies, and run tests' \
	    'make sprint7 Resume all 30-seed experiments and regenerate the figures' \
	    'make help    List available targets' \
	    'Set PYTHON=python3.11 to select an interpreter when creating .venv.'

setup:
	"$(PYTHON)" -m src.bootstrap --setup-only

up: setup
	@bash --rcfile .venv/bin/activate -i

check:
	"$(PYTHON)" -m src.bootstrap --check-only

sprint7: setup
	.venv/bin/python -m src.sprint7 all
