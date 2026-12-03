from tools.k8s.kube_helper import run_kubectl, validate_namespace

# Every tool result is re-sent on each later turn, so keep this small.
MAX_EVENTS = 40

GET_EVENTS_TOOL = {
    "name": "get_events",
    "description": (
        "List recent Kubernetes events in one namespace, oldest first, as a table with columns: "
        "LAST SEEN, TYPE (Normal or Warning), REASON, OBJECT, MESSAGE. "
        "Events are Kubernetes' own record of why things happened: container restarts and "
        "OOMKilled, BackOff (crash loops), FailedScheduling (e.g. insufficient CPU/memory), "
        "Unhealthy (failed liveness/readiness probes), image pull errors, and scaling or rollout "
        "activity. Use this after get_pods to find the cause behind a pod's state. "
        "Focus on Warning events first. "
        "Limits: only the 40 most recent events are returned (a note says when older ones were "
        "cut), and Kubernetes deletes events after about 1 hour, so an empty or short list does "
        "not prove nothing happened earlier."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "namespace": {"type": "string", "description": "Kubernetes namespace, e.g. 'shop' or 'observability'."}
        },
        "required": ["namespace"]
    }
}


def get_events(namespace: str) -> str:
    """List the newest MAX_EVENTS events in one namespace (read-only), oldest first."""
    # The model chooses this value, so treat it as untrusted input. Without this check,
    # a namespace like "--all-namespaces" or "-o=json" would be passed to kubectl as a flag.
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")

    # run_kubectl handles timeouts and kubectl errors, and returns "No resources found ..." as is
    # (a one-line string with no event rows, which truncate_events leaves unchanged).
    output = run_kubectl(["get", "events", "--namespace", namespace, "--sort-by=.lastTimestamp"])
    return truncate_events(output)


def truncate_events(table: str, limit: int = MAX_EVENTS) -> str:
    """Keep the header and the newest `limit` rows. Rows are sorted oldest-first, so the newest are at the end."""
    lines = table.strip().splitlines()
    header, events = lines[0], lines[1:]
    if len(events) <= limit:
        return "\n".join(lines)
    # Tell the model something was cut, or it will assume it saw the whole history.
    note = f"(showing newest {limit} of {len(events)} events; {len(events) - limit} older events omitted)"
    return "\n".join([note, header] + events[-limit:])
