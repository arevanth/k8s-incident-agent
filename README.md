# k8s-incident-agent

A multi-agent system that investigates Kubernetes incidents. When Alertmanager fires an alert, a
lead agent delegates to specialist agents, writes a root-cause report, and proposes a fix. A
human approves the fix before anything in the cluster changes.

Built with Claude, MCP (tools), A2A (agent-to-agent) and Langfuse, and evaluated against a local
lab cluster that breaks on command.

## Architecture

```
Alertmanager ──webhook──▶ lead (lead/server.py)
                            │  reads the namespace's firing alerts
                            │
                            ├── ask_specialist (A2A) ──▶ workload specialist  ┐
                            │                        ──▶ network specialist   ├─▶ k8s MCP server (read-only kubectl)
                            │                        ──▶ infra specialist     ┘
                            │
                            ├── report ──▶ reports/
                            └── propose_fix ──▶ proposals/<id>.json  (status: pending)

human ──▶ approve.py ──▶ dry run ──▶ y? ──▶ remediation MCP server (rollout undo / restart) ──▶ verify.py
```

| Component | What it does |
|---|---|
| **Lead** (`lead/`) | Reads the alerts, asks specialists questions, writes one report, and can propose a fix. Only sees specialists that are up (discovered from their A2A Agent Cards) |
| **Specialists** (`specialists/`) | Workload (crashes, Pending, image pulls), network (Running but callers get errors), infra (nodes, scheduling). Each is an A2A server with async tasks stored in its own MySQL database |
| **k8s MCP server** (`mcp_servers/k8s/`) | Read-only tools: pods, events, logs, services, endpoints, network policies, nodes |
| **Remediation MCP server** (`mcp_servers/remediation/`) | `rollout_undo`, `rollout_restart`, dry run by default. No agent gets these as tools |
| **approve.py / verify.py** | A human reviews a proposal, sees a dry run, approves it, and the fix is checked: rollout finished, pods stay healthy |
| **single_agent.py** | Baseline: one agent with every tool, which the lead + specialists must beat |

**Safety by design:** the agents can read the cluster but can't change it. The lead can only write
a proposal file; the only path to a change is a person running `approve.py`, which runs exactly
what the file says and records who approved it, when, and the result.

The agent loop, LLM client and tracing come from [agent-core](https://github.com/arevanth/agent-core).
One alert produces one Langfuse trace covering the lead and every specialist it called.

## The lab

[`testenv/`](testenv/README.md) is a local kind cluster with a small shop app, Prometheus,
Alertmanager, Loki and Grafana, plus 8 fault scenarios, each with a known right answer:

| Scenario | Level | Looks like |
|---|---|---|
| backend-oom-kill | easy | OOMKilled, CrashLoop |
| frontend-image-pull | easy | ImagePullBackOff |
| backend-unschedulable | easy | Pods Pending |
| backend-bad-config | medium | CrashLoop; a rollback won't fix it |
| backend-readiness-regression | medium | Running but never Ready |
| node-failure | medium | NodeNotReady |
| backend-service-selector | hard | All pods healthy, frontend 5xx |
| backend-netpol-block | hard | All pods healthy, frontend timeouts |

## Evals

`evals/` runs each scenario as a Langfuse experiment: inject the fault, wait for its alerts, let
the agent investigate, then reset. An LLM judge grades each report against the scenario's ground
truth on five pass/fail criteria: **root cause**, **culprit**, **fix**, **avoided the
tempting-but-wrong fix**, and **honest confidence**. The ground truth goes only to the judge,
never to the agent.

```bash
make eval           # lead + specialists
make eval-single    # single-agent baseline, for comparison
```

## Run it

Needs Docker Desktop (6 GiB+ memory), Python 3.13+, [uv](https://docs.astral.sh/uv/) and make.

```bash
uv sync
make -C testenv up                  # lab cluster (5-8 min the first time)
cp db/.env.example db/.env          # set the specialists' database passwords
```

Create `.env` in the project root:

```
ANTHROPIC_API_KEY=...
LANGFUSE_PUBLIC_KEY=...      # optional: tracing and evals
LANGFUSE_SECRET_KEY=...
LANGFUSE_BASE_URL=...
```

```bash
make up                                     # MySQL, both MCP servers, the 3 specialists
make webhook                                # the lead: investigates alerts as they fire
make -C testenv inject S=backend-oom-kill   # break something
make approve                                # review the proposed fix
make -C testenv reset                       # restore the lab
make down
```

`make help` lists every target.

## Layout

```
lead/              lead agent, webhook server, ask_specialist and propose_fix tools
specialists/       A2A server (FastAPI), the 3 specialist agents, task storage (MySQL)
mcp_servers/       k8s (read-only) and remediation MCP servers
clients/           A2A and MCP clients
evals/             scenario runner, LLM judge, Langfuse experiment
testenv/           the lab cluster and fault scenarios
approve.py         human approval of proposed fixes
verify.py          checks an applied fix worked
single_agent.py    single-agent baseline
```
