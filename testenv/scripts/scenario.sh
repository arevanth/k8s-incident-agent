#!/usr/bin/env bash
# Fault-scenario runner.
#   scenario.sh list | inject <id> | verify [<id>] [timeout_s] | reset | active
# State lives in testenv/.state (outside the cluster) so the agent can't read
# which scenario is active from cluster metadata.
. "$(dirname "$0")/lib.sh"
SCN="$TESTENV_DIR/scenarios"; STATE="$TESTENV_DIR/.state"; mkdir -p "$STATE"
AM=http://127.0.0.1:30093
PROM=http://127.0.0.1:30090

field() { grep -m1 "^$2:" "$SCN/$1/scenario.yaml" | sed "s/^$2:[[:space:]]*//"; }
active() { cat "$STATE/active" 2>/dev/null || true; }
exists() { [[ -n "${1:-}" && -f "$SCN/$1/scenario.yaml" ]] || die "unknown scenario '${1:-}' — see 'make scenarios'"; }

firing() { # prints names of active, non-silenced alerts
  curl -fsS "$AM/api/v2/alerts?active=true&silenced=false&inhibited=false" \
    | python3 -c 'import json,sys; print("\n".join(sorted({a["labels"]["alertname"] for a in json.load(sys.stdin)})))'
}

active_or_pending() { # alerts Prometheus considers pending OR firing (catches ones about to fire)
  curl -fsS --get "$PROM/api/v1/query" --data-urlencode 'query=ALERTS' \
    | python3 -c 'import json,sys; print("\n".join(sorted({"%s(%s)" % (r["metric"]["alertname"], r["metric"]["alertstate"]) for r in json.load(sys.stdin)["data"]["result"]})))'
}

cmd_list() {
  printf '%-30s %-7s %s\n' ID LEVEL SUMMARY
  for d in "$SCN"/*/; do id=$(basename "$d")
    printf '%-30s %-7s %s\n' "$id" "$(field "$id" difficulty)" "$(field "$id" summary)"; done
  [[ -n "$(active)" ]] && echo && log "active: $(active)" || true
}

cmd_inject() {
  exists "${1:-}"; require_cluster
  [[ -z "$(active)" ]] || die "scenario '$(active)' is active — run 'make reset' first"
  log "baseline check"; wait_app_ready
  local t=0
  while [[ -n "$(active_or_pending 2>/dev/null)" ]]; do
    (( t == 0 )) && log "waiting for leftover alerts to clear: $(echo $(active_or_pending))"
    (( t >= 360 )) && die "alerts still pending/firing after 6m: $(echo $(active_or_pending)) — investigate before injecting"
    sleep 15; t=$((t+15))
  done
  log "injecting $1"
  ( cd "$SCN/$1" && bash -euo pipefail ./inject.sh )
  echo "$1" > "$STATE/active"; date -u +%Y-%m-%dT%H:%M:%SZ > "$STATE/injected_at"
  log "injected at $(cat "$STATE/injected_at"). Expected alerts: $(field "$1" expected_alerts)"
  log "run 'make verify' to wait for them (usually 1–4 min)"
}

cmd_verify() {
  local id="${1:-$(active)}" timeout="${2:-420}"; exists "$id"
  local want; want=$(field "$id" expected_alerts | tr -d '[] ' | tr ',' ' ')
  log "waiting up to ${timeout}s for: $want"
  local start=$SECONDS missing
  while :; do
    local got; got=$(firing 2>/dev/null || true); missing=""
    for a in $want; do grep -qx "$a" <<<"$got" || missing+="$a "; done
    [[ -z "$missing" ]] && { log "PASS $id after $((SECONDS-start))s — firing: $(echo $got)"; return 0; }
    (( SECONDS-start >= timeout )) && { warn "FAIL $id — missing: $missing; firing: $(echo $got)"; return 1; }
    sleep 15
  done
}

cmd_reset() {
  require_cluster
  local id; id=$(active)
  if [[ -n "$id" && -f "$SCN/$id/reset.sh" ]]; then log "scenario reset hook: $id"; ( cd "$SCN/$id" && bash -euo pipefail ./reset.sh ); fi
  log "stopping loadgen (so teardown doesn't generate errors)"
  kubectl -n shop scale deploy/loadgen --replicas=0 >/dev/null 2>&1 || true
  kubectl -n shop wait --for=delete pod -l app.kubernetes.io/name=loadgen --timeout=60s >/dev/null 2>&1 || true
  log "rebuilding namespace shop from baseline"
  kubectl delete namespace shop --ignore-not-found --wait=true --timeout=180s >/dev/null
  kubectl apply -k "$TESTENV_DIR/app" >/dev/null
  wait_app_ready
  rm -f "$STATE/active" "$STATE/injected_at"
  log "baseline restored (alerts resolve within a few minutes)"
}

case "${1:-}" in
  list) cmd_list ;; inject) cmd_inject "${2:-}" ;; verify) cmd_verify "${2:-}" "${3:-420}" ;;
  reset) cmd_reset ;; active) active ;;
  *) die "usage: scenario.sh list|inject <id>|verify [<id>] [timeout_s]|reset|active" ;;
esac
