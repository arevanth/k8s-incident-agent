#!/usr/bin/env bash
# Runs every scenario (or the ones named): inject → verify expected alerts → reset.
# Exits non-zero if any scenario fails. Takes ~5 min per scenario.
. "$(dirname "$0")/lib.sh"
# macOS: sleeping freezes Docker's VM mid-test and skews timings. Keep the Mac awake while we run.
if [[ "$(uname)" == Darwin && -z "${LAB_CAFFEINATED:-}" ]] && command -v caffeinate >/dev/null; then
  LAB_CAFFEINATED=1 exec caffeinate -i "$0" "$@"
fi
ids=("$@"); [[ ${#ids[@]} -gt 0 ]] || ids=($(ls "$TESTENV_DIR/scenarios"))
R="$TESTENV_DIR/scripts/scenario.sh"; pass=(); fail=()
for id in "${ids[@]}"; do
  log "──────── $id ────────"
  if "$R" inject "$id" && "$R" verify "$id"; then pass+=("$id"); else
    fail+=("$id"); kubectl -n shop get pods -o wide || true; fi
  "$R" reset || die "reset failed after $id — environment needs attention"
done
log "passed: ${#pass[@]}  ${pass[*]:-}"
[[ ${#fail[@]} -eq 0 ]] || die "failed: ${fail[*]}"
