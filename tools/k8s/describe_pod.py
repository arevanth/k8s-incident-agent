from tools.k8s.kube_helper import run_kubectl, validate_namespace, validate_pod_name

# describe output can be long; every tool result is re-sent on each later turn.
MAX_LINES = 150

DESCRIBE_POD_TOOL = {
    "name": "describe_pod",
    "description": (
        "Show full details of ONE pod: its labels and annotations, node, and for each container the "
        "image, command/args, environment sources, resource requests and limits, liveness/readiness "
        "probes, current State, Last State (with termination Reason and Exit Code) and Restart Count. "
        "Use this after get_pods shows a pod that is restarting, crash looping, Pending or not ready, "
        "to find out why. Take the exact pod name from get_pods. "
        "How to read it: Last State 'Terminated' with Reason 'OOMKilled' / Exit Code 137 means the "
        "container used more memory than its memory limit; Exit Code 1 or another non-zero code usually "
        "means the app itself exited with an error (check its logs). "
        "The pod's Events section is removed (use get_events for events). "
        f"Output is cut to {MAX_LINES} lines, with a note if anything was cut."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "namespace": {"type": "string", "description": "Kubernetes namespace, e.g. 'shop'."},
            "pod_name": {"type": "string", "description": "Exact pod name as shown by get_pods, e.g. 'backend-6d94549f7b-2nrvk'."},
        },
        "required": ["namespace", "pod_name"],
    },
}


def describe_pod(namespace: str, pod_name: str) -> str:
    """Describe one pod (read-only), without its Events section, capped at MAX_LINES lines."""
    # Both values come from the model, so treat them as untrusted input.
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    if not validate_pod_name(pod_name):
        raise Exception(f"ERROR: invalid pod name {pod_name!r}")

    output = run_kubectl(["describe", "pod", pod_name, "--namespace", namespace])
    return trim_describe(output)


def trim_describe(text: str, max_lines: int = MAX_LINES) -> str:
    """Drop the trailing 'Events:' section (get_events covers it) and cap the length."""
    lines = text.splitlines()
    # 'Events:' starts at column 0 near the end of `kubectl describe` output.
    for i, line in enumerate(lines):
        if line.startswith("Events:"):
            lines = lines[:i]
            break
    if len(lines) > max_lines:
        cut = len(lines) - max_lines
        lines = lines[:max_lines] + [f"(truncated: {cut} more lines omitted)"]
    return "\n".join(lines).rstrip()
