from tools.k8s.kube_helper import run_kubectl, validate_namespace

GET_ENDPOINTS_TOOL = {
    "name": "get_endpoints",
    "description": (
        "Show which pod IPs each Service in one namespace currently routes traffic to, as a table with "
        "columns: SERVICE, ADDRESSES (pod IPs), READY (one true/false per address), PORTS. "
        "How to read it: ADDRESSES '<none>' means the Service has no backends at all, so every request "
        "to it fails; usually its selector matches no pods (check get_services) or no matching pod "
        "exists. READY 'false' means the pod exists but fails its readiness probe, so it gets no "
        "traffic. Match the IPs to pods with get_pods (IP column)."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "namespace": {"type": "string", "description": "Kubernetes namespace, e.g. 'shop'."}
        },
        "required": ["namespace"],
    },
}

# EndpointSlices replace the deprecated Endpoints API; these columns keep the output short.
COLUMNS = (
    r"custom-columns=SERVICE:.metadata.labels.kubernetes\.io/service-name,"
    "ADDRESSES:.endpoints[*].addresses[0],"
    "READY:.endpoints[*].conditions.ready,"
    "PORTS:.ports[*].port"
)


def get_endpoints(namespace: str) -> str:
    """List each Service's backend pod IPs and their readiness (read-only)."""
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    return run_kubectl(["get", "endpointslices", "--namespace", namespace, "-o", COLUMNS])
