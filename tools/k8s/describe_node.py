from tools.k8s.describe_pod import trim_describe
from tools.k8s.kube_helper import run_kubectl, validate_node_name

MAX_LINES = 150

DESCRIBE_NODE_TOOL = {
    "name": "describe_node",
    "description": (
        "Show details of ONE node: labels, Taints, Conditions (Ready, MemoryPressure, DiskPressure, "
        "PIDPressure, with reason and message), capacity and allocatable CPU/memory, the pods running "
        "on it with their requests, and the total resources already requested. "
        "How to read it: Ready 'Unknown' with 'Kubelet stopped posting node status' means the node "
        "went dark; a 'node.kubernetes.io/unreachable' or 'not-ready' taint follows. "
        "For Pending pods, compare 'Allocated resources' with the pod's requests to see if it fits. "
        "Take the exact node name from get_nodes or get_pods. "
        f"The Events section is removed (use get_events); output is cut to {MAX_LINES} lines."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {"type": "string", "description": "Exact node name, e.g. 'incident-lab-worker'."}
        },
        "required": ["node_name"],
    },
}


def describe_node(node_name: str) -> str:
    """Describe one node (read-only), without its Events section, capped at MAX_LINES lines."""
    if not validate_node_name(node_name):
        raise Exception(f"ERROR: invalid node name {node_name!r}")
    return trim_describe(run_kubectl(["describe", "node", node_name]), max_lines=MAX_LINES)
