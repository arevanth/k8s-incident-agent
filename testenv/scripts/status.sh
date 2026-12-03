#!/usr/bin/env bash
# Quick health summary of the lab.
. "$(dirname "$0")/lib.sh"
require_cluster
log "nodes";        kubectl get nodes -o wide | awk '{print $1, $2, $3, $5}' | column -t
log "observability"; kubectl -n observability get pods --no-headers | awk '{print $1, $2, $3}' | column -t
log "shop";         kubectl -n shop get pods -o wide --no-headers | awk '{print $1, $2, $3, $4, $7}' | column -t
log "active scenario: $(cat "$TESTENV_DIR/.state/active" 2>/dev/null || echo none)"
log "firing alerts"
if json=$(curl -fsS "http://127.0.0.1:30093/api/v2/alerts?active=true" 2>/dev/null); then
  python3 -c '
import json, sys
alerts = json.loads(sys.argv[1])
for a in alerts:
    print("  %s: %s" % (a["labels"]["alertname"], a.get("annotations", {}).get("summary", "")))
if not alerts:
    print("  (none)")
' "$json"
else
  warn "alertmanager not reachable on :30093"
fi
cat <<URLS

  Prometheus   http://127.0.0.1:30090
  Alertmanager http://127.0.0.1:30093
  Loki API     http://127.0.0.1:30100
  Grafana      http://127.0.0.1:30300   (anonymous admin)
  Shop         http://127.0.0.1:30080
  kubectl      source testenv/env.sh   (KUBECONFIG=$KUBECONFIG)
URLS
