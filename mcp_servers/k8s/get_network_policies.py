from typing import Annotated

from pydantic import Field

from mcp_servers.k8s.describe_pod import trim_describe
from mcp_servers.common.kube_helper import run_kubectl, validate_namespace

MAX_LINES = 150


def get_network_policies(namespace: Annotated[str, Field(description="Kubernetes namespace, e.g. 'shop'.")]) -> str:
    """Describe every NetworkPolicy in one namespace: which pods it applies to (PodSelector), and which
    ingress/egress traffic it allows. How to read it: once any policy selects a pod for Ingress, that pod
    only accepts traffic the policies explicitly allow; everything else is silently dropped, so callers see
    timeouts, not errors, while the pod itself stays Running and Ready. Use this when a Service has healthy
    endpoints but requests to it time out. 'No resources found' means no policies exist, so traffic is not
    being blocked by one. Output is cut to 150 lines."""
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    return trim_describe(run_kubectl(["describe", "networkpolicies", "--namespace", namespace]), max_lines=MAX_LINES)
