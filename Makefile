.DEFAULT_GOAL := help

PYTHON ?= python3
REPRO_DIR ?= reproduced
SPRINT7_WORKERS ?= 4

.PHONY: help setup up check sprint7 report-figures reproduce replay-sprint6 replay-sprint7

help:
	@printf '%s\n' \
	    'make setup   Create .venv and install project dependencies' \
	    'make up      Open Bash with .venv active (type exit to return)' \
	    'make check   Set up the environment, check dependencies, and run tests' \
	    'make sprint7 Resume all 30-seed experiments and regenerate the figures' \
	    'make report-figures  Rebuild the supplementary data and single-message report figures' \
	    'make -j2 reproduce  Check the environment and replay Sprints 6 and 7 in reproduced/' \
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

report-figures: setup
	.venv/bin/python -m src.report_data
	.venv/bin/python -m src.report_figures

reproduce: replay-sprint6 replay-sprint7

replay-sprint6: check
	.venv/bin/python -m src.sprint6 --stage initial --output "$(REPRO_DIR)/sprint6_initial.csv"
	.venv/bin/python -m src.sprint6 --stage tune --alpha 0.25 --output "$(REPRO_DIR)/sprint6_tuning.csv"
	.venv/bin/python -m src.sprint6 --stage resweep --hello 5 --output "$(REPRO_DIR)/sprint6_alpha_h5.csv"
	.venv/bin/python -m src.sprint6 --stage final --alpha 0.25 --hello 5 --output "$(REPRO_DIR)/sprint6_trial.csv"

replay-sprint7: check
	.venv/bin/python -m src.sprint7 all --workers "$(SPRINT7_WORKERS)" --output-dir "$(REPRO_DIR)/sprint7"
