import subprocess
from subprocess import CompletedProcess

from tools.k8s.kube_helper import run_kubectl, validate_namespace

GET_PODS_TOOL = {
    "name": "get_pods",
    "description": (
        "List all pods in one Kubernetes namespace, as a table with columns: "
        "NAME, READY, STATUS, RESTARTS, AGE, IP, NODE. "
        "Use this first to see which pods exist and whether any are not Running, "
        "not ready (e.g. 0/1), or restarting. "
        "It shows current state only, not why it happened; use get_events for causes. "
        "A pod that is Running and 1/1 can still be failing at the application level."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "namespace": {"type": "string", "description": "Kubernetes namespace, e.g. 'shop' or 'observability'."}
        },
        "required": ["namespace"]
    }
}


def get_pods(namespace: str) -> str:
    """List pods in one namespace (read-only). Returns kubectl's table, or an error message."""
    # The model chooses this value, so treat it as untrusted input. Without this check,
    # a namespace like "--all-namespaces" or "-o=json" would be passed to kubectl as a flag.
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    args = ["get", "pods", "--namespace", namespace, "-o", "wide"]
    return run_kubectl(args)
