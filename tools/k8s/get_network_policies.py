from tools.k8s.describe_pod import trim_describe
from tools.k8s.kube_helper import run_kubectl, validate_namespace

MAX_LINES = 150

GET_NETWORK_POLICIES_TOOL = {
    "name": "get_network_policies",
    "description": (
        "Describe every NetworkPolicy in one namespace: which pods it applies to (PodSelector), "
        "and which ingress/egress traffic it allows. "
        "How to read it: once any policy selects a pod for Ingress, that pod only accepts traffic "
        "the policies explicitly allow; everything else is silently dropped, so callers see timeouts, "
        "not errors, while the pod itself stays Running and Ready. "
        "Use this when a Service has healthy endpoints but requests to it time out. "
        "'No resources found' means no policies exist, so traffic is not being blocked by one. "
        f"Output is cut to {MAX_LINES} lines."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "namespace": {"type": "string", "description": "Kubernetes namespace, e.g. 'shop'."}
        },
        "required": ["namespace"],
    },
}


def get_network_policies(namespace: str) -> str:
    """Describe the NetworkPolicies in one namespace (read-only), capped at MAX_LINES lines."""
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    return trim_describe(run_kubectl(["describe", "networkpolicies", "--namespace", namespace]), max_lines=MAX_LINES)
