#!/usr/bin/env bash
# Idempotent: creates the kind cluster, installs observability, deploys the shop app.
. "$(dirname "$0")/lib.sh"
"$TESTENV_DIR/scripts/install-tools.sh"
docker info >/dev/null 2>&1 || die "Docker is not running"
mkdir -p "$(dirname "$KUBECONFIG")"

if kind get clusters 2>/dev/null | grep -qx "$CLUSTER_NAME"; then
  log "cluster $CLUSTER_NAME exists"
  kind export kubeconfig --name "$CLUSTER_NAME" >/dev/null
else
  log "creating kind cluster $CLUSTER_NAME"
  kind create cluster --name "$CLUSTER_NAME" --image "$KIND_NODE_IMAGE" \
    --config "$TESTENV_DIR/cluster/kind-config.yaml" --wait 180s
fi
kubectl config use-context "kind-$CLUSTER_NAME" >/dev/null

log "helm repos"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update >/dev/null
helm repo add grafana https://grafana.github.io/helm-charts --force-update >/dev/null
helm repo update >/dev/null

kubectl create namespace observability --dry-run=client -o yaml | kubectl apply -f - >/dev/null
O="$TESTENV_DIR/observability"
install() { # release chart version values
  log "installing $1 ($2 $3)"
  helm upgrade --install "$1" "$2" --version "$3" -n observability -f "$4" --wait --timeout 10m >/dev/null
}
install loki       grafana/loki                    "$LOKI_CHART_VERSION"       "$O/loki-values.yaml"
install alloy      grafana/alloy                   "$ALLOY_CHART_VERSION"      "$O/alloy-values.yaml"
install prometheus prometheus-community/prometheus "$PROMETHEUS_CHART_VERSION" "$O/prometheus-values.yaml"
install grafana    grafana/grafana                 "$GRAFANA_CHART_VERSION"    "$O/grafana-values.yaml"
kubectl apply -f "$O/alert-sink.yaml" -f "$O/loki-nodeport.yaml" >/dev/null
kubectl -n observability rollout status deploy/alert-sink --timeout=120s >/dev/null

log "deploying shop app"
kubectl apply -k "$TESTENV_DIR/app" >/dev/null
wait_app_ready
"$TESTENV_DIR/scripts/status.sh"
