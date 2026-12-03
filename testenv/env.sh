# Source this file to use the lab's pinned tools and isolated kubeconfig:
#   source testenv/env.sh
# It never touches ~/.kube/config.
_TESTENV_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")" && pwd)"
export TESTENV_DIR="$_TESTENV_DIR"
set -a; . "$TESTENV_DIR/versions.env"; set +a
export PATH="$TESTENV_DIR/.bin:$HOME/.docker/bin:$PATH"
export KUBECONFIG="$TESTENV_DIR/.kube/config"
unset _TESTENV_DIR
export HELM_CONFIG_HOME="$TESTENV_DIR/.helm/config"
export HELM_CACHE_HOME="$TESTENV_DIR/.helm/cache"
export HELM_DATA_HOME="$TESTENV_DIR/.helm/data"
