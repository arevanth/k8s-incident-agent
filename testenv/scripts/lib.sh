# Shared helpers. Sourced by the other scripts.
set -euo pipefail
. "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/env.sh"
log()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }
require_cluster() {
  kind get clusters 2>/dev/null | grep -qx "$CLUSTER_NAME" || die "cluster '$CLUSTER_NAME' not found — run 'make up'"
}
wait_app_ready() {
  for d in redis backend frontend loadgen; do
    kubectl -n shop rollout status deploy/$d --timeout=180s >/dev/null || die "deploy/$d not ready"
  done
}
