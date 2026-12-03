from tools.k8s.kube_helper import run_kubectl, validate_namespace

GET_SERVICES_TOOL = {
    "name": "get_services",
    "description": (
        "List the Services in one namespace, as a table with columns: "
        "NAME, TYPE, CLUSTER-IP, EXTERNAL-IP, PORT(S), AGE, SELECTOR. "
        "A Service sends traffic to the pods whose labels match its SELECTOR. "
        "Use this when pods look healthy but callers get errors: compare each SELECTOR with the "
        "pods' labels (from describe_pod), and the port with the port the container listens on. "
        "Then use get_endpoints to see which pods each Service actually routes to."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "namespace": {"type": "string", "description": "Kubernetes namespace, e.g. 'shop'."}
        },
        "required": ["namespace"],
    },
}


def get_services(namespace: str) -> str:
    """List Services in one namespace with their selectors (read-only)."""
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    return run_kubectl(["get", "services", "--namespace", namespace, "-o", "wide"])
