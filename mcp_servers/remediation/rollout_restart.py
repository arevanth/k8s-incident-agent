from typing import Annotated

from pydantic import Field

from mcp_servers.common.kube_helper import run_kubectl, validate_deployment_name, validate_namespace


def rollout_restart(
        namespace: Annotated[str, Field(description="Kubernetes namespace, e.g. 'shop'.")],
        deployment: Annotated[str, Field(description="Deployment name, e.g. 'backend'.")],
        dry_run: Annotated[bool, Field(description="true = only check that the Deployment exists and say what "
                                                   "would happen; change nothing. false = really restart.")] = True,
) -> str:
    """Restart every pod of a Deployment with the same spec (kubectl rollout restart): new pods replace the old
    ones one by one. Use it when the pods must pick up a changed ConfigMap or Secret, or are stuck in a bad
    runtime state. It does not fix a bad image, bad arguments or too-small limits: the new pods get the same
    spec and fail the same way. With dry_run=true (the default) nothing is restarted."""
    # Both values come from the caller, so treat them as untrusted input.
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    if not validate_deployment_name(deployment):
        raise Exception(f"ERROR: invalid deployment name {deployment!r}")

    if dry_run:
        # kubectl rollout restart has no --dry-run flag. Reading the Deployment proves it exists
        # (kubectl fails with NotFound otherwise) and tells us how many pods would be replaced.
        replicas = run_kubectl(["get", f"deployment/{deployment}", "--namespace", namespace,
                                "-o", "jsonpath={.spec.replicas}"])
        return f"dry run: would restart deployment/{deployment} in {namespace}, replacing its {replicas} pod(s)"
    return run_kubectl(["rollout", "restart", f"deployment/{deployment}", "--namespace", namespace])
