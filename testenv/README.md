# Incident Lab — Phase 0 test environment

A local, reproducible Kubernetes cluster that **breaks on command** and has a known right answer for
every break. It is the environment (and ground truth) the incident agent is built and evaluated against.

Everything lives in this directory: pinned tool binaries (`.bin/`), an isolated kubeconfig (`.kube/`),
isolated Helm config (`.helm/`). Nothing touches `~/.kube/config` or your global Helm repos.

## Prerequisites
- Docker Desktop running (≥ 6 GiB memory allocated; the lab uses ~3–4 GiB)
- `curl`, `python3`, `make` (macOS defaults are fine)

## Quick start
```bash
cd testenv
make up                      # ~5–8 min first time: tools, kind cluster, observability, app
make status                  # nodes, pods, firing alerts, URLs
make scenarios               # list faults
make inject S=backend-oom-kill
make verify                  # waits until the scenario's expected alerts fire
make alerts                  # payloads that reached the stub webhook (what the agent will receive)
make reset                   # restore baseline
make selftest                # inject+verify+reset all scenarios (~25 min) — run after changing the lab
make down                    # delete everything
```
For ad-hoc `kubectl`/`helm`: `source testenv/env.sh` (uses the pinned binaries + lab kubeconfig).

## What's in the cluster
```
kind "incident-lab" (k8s v1.37): 1 control-plane (observability) + 2 workers (app)

ns shop                                        ns observability
┌──────────┐   ┌───────────┐  /api/echo  ┌──────────┐   ┌───────┐   Prometheus + kube-state-metrics
│ loadgen  │──▶│ frontend  │────────────▶│ backend  │──▶│ redis │   + node-exporter  ─▶ Alertmanager ─▶ alert-sink
│ (busybox)│   │storefront×2│            │ podinfo×2│   └───────┘   Loki ◀─ Alloy (pod logs + k8s events)
└────┬─────┘   └───────────┘             └──────────┘               Grafana
     └──────────────── /cache/{key} ───────────▲
```
| Endpoint (localhost only) | |
|---|---|
| Prometheus | http://127.0.0.1:30090 |
| Alertmanager | http://127.0.0.1:30093 |
| Grafana (anonymous admin) | http://127.0.0.1:30300 |
| Loki | http://127.0.0.1:30100 |
| Shop frontend | http://127.0.0.1:30080 |

**Why a custom frontend?** podinfo's `/api/echo` returns `200 OK` even when its backend call fails, which
hides outages from metrics. `app/storefront.py` (stdlib Python, mounted from a ConfigMap) returns **502** on
connection errors and **504** on timeouts, logs one JSON line per request with the upstream error, and
exports podinfo-compatible metrics. Its health checks don't depend on the backend.

These are the same data sources the agent's tools will use in Phase 1: Prometheus (metrics), Loki (logs
**and** Kubernetes events — kept beyond the API server's ~1h event TTL), the Kubernetes API, and
Alertmanager (trigger).

### Alerts
Defined in `observability/prometheus-values.yaml`, in two deliberate flavours:
- **Cause-shaped** (`PodCrashLooping`, `ContainerOOMKilled`, `ImagePullFailing`, `PodPendingTooLong`,
  `DeploymentRolloutStuck`, `NodeNotReady`): tell you *what* broke at the Kubernetes layer.
- **Symptom-shaped** (`ShopHighErrorRate`, `ShopHighLatency`, `ShopTrafficDropped`): tell you users are
  hurting, not why. These are the interesting ones for an agent.

## Scenarios
Each `scenarios/<id>/` has `inject.sh`, optional `reset.sh`, and `scenario.yaml` with
`expected_alerts` and a **`ground_truth`** block (culprit, root cause, key evidence, correct remediation,
tempting-but-wrong remediations) for scoring the agent.

| id | level | what breaks | looks like |
|---|---|---|---|
| backend-oom-kill | easy | release allocates 200MB, limit 128Mi | OOMKilled, CrashLoop, stuck rollout |
| frontend-image-pull | easy | image tag doesn't exist | ImagePullBackOff, stuck rollout |
| backend-unschedulable | easy | requests 16 CPU | Pending, stuck rollout |
| backend-bad-config | medium | ConfigMap typo → invalid port | CrashLoop; **rollback won't fix it** |
| backend-readiness-regression | medium | readiness probe → 404 path | Running but never Ready |
| node-failure | medium | worker frozen (`docker pause`) | NodeNotReady, placement-dependent impact |
| backend-service-selector | hard | Service selector matches nothing | all pods healthy, frontend 5xx |
| backend-netpol-block | hard | NetworkPolicy forgets frontend | all pods healthy, frontend 504s + high latency |

Realism details that matter for the agent:
- Rollouts use `maxUnavailable: 0`, so most "bad deploy" faults **don't** cause user impact — the agent
  should say so rather than panic.
- Each bad change carries a `kubernetes.io/change-cause` / change annotation, like a real deploy
  pipeline would, so a "what changed?" investigator has something to find.
- The active scenario is tracked in `.state/` on your machine, **not** in the cluster, so the agent
  can't cheat by reading cluster metadata.

### Rules for evaluation
- **Never give the agent access to `scenarios/`** — `ground_truth` is the answer key.
- Always `make reset` between runs; one scenario at a time.
- After reset, previous alerts take a few minutes to resolve; wait for `make status` to show none
  before the next scored run.

## Adding a scenario
1. `mkdir scenarios/<id>`; write `inject.sh` (runs with `set -euo pipefail`, lab `kubectl` on PATH).
2. Write `scenario.yaml` — copy an existing one; keep `expected_alerts` as a one-line flow list.
3. If it changes anything outside namespace `shop`, add a `reset.sh` that undoes it.
4. `make inject S=<id> && make verify && make reset`.

## Layout
```
testenv/
├── Makefile, env.sh, versions.env      # entry points + pinned versions
├── cluster/kind-config.yaml
├── observability/                      # Helm values + alert rules + stub webhook
├── app/                                # kustomize baseline for ns shop
├── scenarios/<id>/                     # inject.sh, reset.sh?, scenario.yaml (ground truth)
├── scripts/                            # up, down, status, scenario runner, install-tools
└── .bin/ .kube/ .helm/ .state/         # generated, git-ignored
```

## Troubleshooting
- **Pods Pending/evicted everywhere**: give Docker Desktop more memory.
- **Mac slept mid-test**: sleep freezes Docker's VM; pods can sit in `Terminating` until it wakes. `make selftest`
  runs under `caffeinate`, but closing the lid on battery still sleeps the Mac.
- **`make up` fails mid-way**: it's idempotent; re-run it.
- **Cluster wedged**: `make down && make up`.
- **Grafana/anonymous admin, NodePorts**: bound to 127.0.0.1 and intended for a local lab only.
