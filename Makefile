 .DEFAULT_GOAL := help
VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(PYTHON) -m pip

.PHONY: help venv install auth sync dry-run clean distclean

help: ## Show available make targets (grouped)
	@echo "Available targets:"
	@awk 'BEGIN {FS = ":.*##"} \
	  /^##@/ {printf "\n\033[1m%s\033[0m\n", substr($$0, 5); next} \
	  /^[a-zA-Z0-9_.-]+:.*##/ { printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

##@ Setup
venv: ## Create Python virtual environment
	python -m venv $(VENV)

install: venv ## Install project dependencies into venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

##@ Auth
auth: install ## Run authentication flow for TickTick/Jira
	$(PYTHON) -m ticktick_sync.auth

##@ Sync
sync: install ## Run full sync between TickTick and Jira
	$(PYTHON) -m ticktick_sync.cli

dry-run: install ## Run sync in dry-run mode (no changes)
	$(PYTHON) -m ticktick_sync.cli --dry-run

##@ Maintenance
clean: install ## Remove synced artifacts (cleanup)
	$(PYTHON) -m ticktick_sync.cli --clean

distclean: ## Remove venv and cached bytecode
	rm -rf $(VENV)
	rm -rf .data/__pycache__ ticktick_sync/__pycache__
