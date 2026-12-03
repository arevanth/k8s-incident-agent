#!/usr/bin/env bash
. "$(dirname "$0")/lib.sh"
kind delete cluster --name "$CLUSTER_NAME"
rm -f "$KUBECONFIG"
