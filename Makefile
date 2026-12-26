.DEFAULT_GOAL := help

PYTHON ?= python3
REPRO_DIR ?= reproduced
SPRINT7_WORKERS ?= 4
FINAL_WORKERS ?= 8
LOG_DIR ?= logs
WEB_DIR ?= ../mophongwsn
WATCH = .venv/bin/python -m src.progress --log-dir "$(LOG_DIR)"

.PHONY: help setup up check sprint7 report-figures reproduce replay-sprint6 replay-sprint7 reproduce-final final-figures web-data package

help:
	@printf '%s\n' \
	    'make setup   Create .venv and install project dependencies' \
	    'make up      Open Bash with .venv active (type exit to return)' \
	    'make check   Set up the environment, check dependencies, and run tests' \
	    'make sprint7 Resume all 30-seed experiments and regenerate the figures' \
	    'make report-figures  Rebuild the supplementary data and single-message report figures' \
	    'make -j2 reproduce  Check the environment and replay Sprints 6 and 7 in reproduced/' \
	    'make final-figures  Redraw the five-protocol figures from the published CSV files' \
	    'make reproduce-final  Rerun every five-protocol experiment in reproduced/final (about 3.5 hours)' \
	    'make web-data  Record the simulation traces used by the web page in WEB_DIR' \
	    'make package SEMESTER=... REPORT=...  Collect the submission folder and zip in nop_bai/' \
	    'make help    List available targets' \
	    'Long runs show a progress bar and write a log file to logs/ (set LOG_DIR to change it)' \
	    'Set PYTHON=python3.11 to select an interpreter when creating .venv.'

setup:
	"$(PYTHON)" -m src.bootstrap --setup-only

up: setup
	@bash --rcfile .venv/bin/activate -i

check:
	"$(PYTHON)" -m src.bootstrap --check-only

sprint7: setup
	$(WATCH) sprint7 all

report-figures: setup
	$(WATCH) report_data
	.venv/bin/python -m src.report_figures

reproduce: replay-sprint6 replay-sprint7

replay-sprint6: check
	$(WATCH) sprint6 --stage initial --output "$(REPRO_DIR)/sprint6_initial.csv"
	$(WATCH) sprint6 --stage tune --alpha 0.25 --output "$(REPRO_DIR)/sprint6_tuning.csv"
	$(WATCH) sprint6 --stage resweep --hello 5 --output "$(REPRO_DIR)/sprint6_alpha_h5.csv"
	$(WATCH) sprint6 --stage final --alpha 0.25 --hello 5 --output "$(REPRO_DIR)/sprint6_trial.csv"

replay-sprint7: check
	$(WATCH) sprint7 all --workers "$(SPRINT7_WORKERS)" --output-dir "$(REPRO_DIR)/sprint7"

final-figures: setup
	.venv/bin/python -m src.final_figures

reproduce-final: check
	$(WATCH) extended --workers "$(FINAL_WORKERS)" --output-dir "$(REPRO_DIR)/final/extended"
	$(WATCH) arpees_message_size --workers "$(FINAL_WORKERS)" --reference-dir "$(REPRO_DIR)/final/extended" --output-dir "$(REPRO_DIR)/final/arpees_64bit"
	$(WATCH) gear_checks --workers "$(FINAL_WORKERS)" --output-dir "$(REPRO_DIR)/final/gear_checks"
	$(WATCH) report_data --workers "$(FINAL_WORKERS)" --output-dir "$(REPRO_DIR)/final/report"
	$(WATCH) final --workers "$(FINAL_WORKERS)" --output-dir "$(REPRO_DIR)/final" --checkpoints "$(REPRO_DIR)/final/extended/.checkpoints"
	.venv/bin/python -m src.final_figures --data-dir "$(REPRO_DIR)/final" --output-dir "$(REPRO_DIR)/final/figures"

web-data: setup
	$(WATCH) web_traces --output "$(WEB_DIR)/src/data"

package: setup
	.venv/bin/python -m src.package --semester "$(SEMESTER)" --report "$(REPORT)"
