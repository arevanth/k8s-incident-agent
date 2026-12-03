from tools.k8s.kube_helper import run_kubectl

GET_NODES_TOOL = {
    "name": "get_nodes",
    "description": (
        "List the cluster's nodes, as a table with columns: NAME, STATUS, ROLES, AGE, VERSION, "
        "INTERNAL-IP, and OS/runtime details. "
        "STATUS 'NotReady' means the node is unhealthy or has stopped reporting; pods on it become "
        "unreachable and are evicted after about 5 minutes. "
        "Use this when several pods on different deployments fail at once, or pods are Pending. "
        "Compare with the NODE column of get_pods, then use describe_node for the reason."
    ),
    "input_schema": {"type": "object", "properties": {}},
}


def get_nodes() -> str:
    """List cluster nodes and their status (read-only)."""
    return run_kubectl(["get", "nodes", "-o", "wide"])
