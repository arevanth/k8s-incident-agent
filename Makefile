# Run the agent system from the project root.  `make help` lists the targets.
#
#   make up                 MySQL + both MCP servers + the 3 specialists, in the background
#   make webhook            investigate alerts as Alertmanager sends them (the lead)
#   make approve            list pending fix proposals;  make approve ID=<id>  reviews one
#   make down               stop everything make up started
#
# The lab cluster itself is managed by testenv/Makefile (make -C testenv up / inject / reset).

SHELL := /bin/bash
export PATH := $(HOME)/.docker/bin:$(PATH)

# .env has the Anthropic and Langfuse keys; db/.env the specialists' database passwords.
RUN            := uv run --env-file .env
RUN_SPECIALIST := uv run --env-file .env --env-file db/.env
LOGS           := .run/logs

.PHONY: help up down status logs db db-down mcp specialists approve webhook eval eval-single

help: ## Show targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

# $(call start,<name>,<port>,<command>): run the command in the background, log to .run/logs/<name>.log,
# and wait until its port listens. A service that is already up is left alone.
define start
	@mkdir -p $(LOGS)
	@if lsof -iTCP:$(2) -sTCP:LISTEN >/dev/null 2>&1; then \
		echo "  $(1) already running on :$(2)"; \
	else \
		nohup $(3) > $(LOGS)/$(1).log 2>&1 & \
		for i in $$(seq 30); do lsof -iTCP:$(2) -sTCP:LISTEN >/dev/null 2>&1 && break; sleep 1; done; \
		if lsof -iTCP:$(2) -sTCP:LISTEN >/dev/null 2>&1; then echo "  $(1) started on :$(2)"; \
		else echo "  $(1) FAILED to start; last lines of $(LOGS)/$(1).log:"; tail -5 $(LOGS)/$(1).log; exit 1; fi; \
	fi
endef

up: db mcp specialists ## Start MySQL, both MCP servers and the 3 specialists

mcp: ## Start the k8s (read-only) and remediation MCP servers
	$(call start,k8s-mcp,9201,$(RUN) python -m mcp_servers.k8s.server)
	$(call start,remediation-mcp,9202,$(RUN) python -m mcp_servers.remediation.server)

specialists: db ## Start the workload, network and infra specialists (A2A)
	$(call start,workload,9101,$(RUN_SPECIALIST) python -m specialists.agents.workload.server)
	$(call start,network,9102,$(RUN_SPECIALIST) python -m specialists.agents.network.server)
	$(call start,infra,9103,$(RUN_SPECIALIST) python -m specialists.agents.infra.server)

db: ## Start MySQL (the specialists' task stores) and wait until it is healthy
	@docker compose -f db/compose.yaml up -d --wait >/dev/null && echo "  mysql running on :3306"

down: ## Stop the MCP servers and specialists (MySQL keeps running; make db-down stops it)
	@for port in 9201 9202 9101 9102 9103; do \
		pids=$$(lsof -tiTCP:$$port -sTCP:LISTEN); \
		if [ -n "$$pids" ]; then kill $$pids && echo "  stopped :$$port"; fi; \
	done

db-down: ## Stop MySQL (the data is kept)
	@docker compose -f db/compose.yaml down

status: ## Which services are up
	@for s in k8s-mcp:9201 remediation-mcp:9202 workload:9101 network:9102 infra:9103 mysql:3306; do \
		if lsof -iTCP:$${s#*:} -sTCP:LISTEN >/dev/null 2>&1; then echo "  up    $${s%:*} :$${s#*:}"; \
		else echo "  down  $${s%:*} :$${s#*:}"; fi; \
	done

logs: ## Follow the logs of everything make up started
	@tail -n 20 -f $(LOGS)/*.log

approve: ## List pending fix proposals; make approve ID=<id> reviews one
	@$(RUN) python approve.py $(ID)

webhook: ## Run the Alertmanager webhook server (investigates alerts as they fire)
	@$(RUN) python -m lead.server

eval: ## Run the evals with the lead (takes a while, costs API calls)
	@$(RUN) python -m evals.eval lead

eval-single: ## Run the evals with the single agent, for comparison
	@$(RUN) python -m evals.eval single
