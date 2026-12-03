# Incident lab — run `make help`.
SHELL := /bin/bash
SCRIPTS := ./scripts

.PHONY: help tools up down status reset scenarios inject verify alerts selftest
help: ## Show targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'
tools: ## Download pinned kind/kubectl/helm into .bin
	@$(SCRIPTS)/install-tools.sh
up: ## Create cluster + observability + shop app (idempotent)
	@$(SCRIPTS)/up.sh
down: ## Delete the cluster
	@$(SCRIPTS)/down.sh
status: ## Nodes, pods, active scenario, firing alerts
	@$(SCRIPTS)/status.sh
scenarios: ## List fault scenarios
	@$(SCRIPTS)/scenario.sh list
inject: ## Inject a fault: make inject S=<scenario-id>
	@$(SCRIPTS)/scenario.sh inject $(S)
reset: ## Undo any scenario and restore the baseline app
	@$(SCRIPTS)/scenario.sh reset
verify: ## Check a scenario produced its expected signals: make verify S=<id>
	@$(SCRIPTS)/scenario.sh verify $(S)
alerts: ## Show payloads received by the stub alert webhook
	@source ./env.sh && kubectl -n observability logs deploy/alert-sink --tail=50
selftest: ## Inject+verify+reset every scenario (~40 min); or S="id1 id2"
	@$(SCRIPTS)/selftest.sh $(S)
