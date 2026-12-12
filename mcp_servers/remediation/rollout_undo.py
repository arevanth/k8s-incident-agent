from typing import Annotated

from pydantic import Field

from mcp_servers.common.kube_helper import run_kubectl, validate_deployment_name, validate_namespace


def rollout_undo(
        namespace: Annotated[str, Field(description="Kubernetes namespace, e.g. 'shop'.")],
        deployment: Annotated[str, Field(description="Deployment name, e.g. 'backend'.")],
        dry_run: Annotated[bool, Field(description="true = only check that the rollback would succeed; "
                                                   "change nothing. false = really roll back.")] = True,
) -> str:
    """Roll a Deployment back to its previous revision (kubectl rollout undo). Use it when the latest rollout
    broke the app (crash loop, OOMKilled, failing probes, bad image) and the previous revision was healthy.
    With dry_run=true (the default) the API server checks the rollback without applying it. Not idempotent:
    running it twice rolls back the rollback, to the broken revision again. Fails if the Deployment has no
    earlier revision."""
    # Both values come from the caller, so treat them as untrusted input.
    if not validate_namespace(namespace):
        raise Exception(f"ERROR: invalid namespace name {namespace!r}")
    if not validate_deployment_name(deployment):
        raise Exception(f"ERROR: invalid deployment name {deployment!r}")

    args = ["rollout", "undo", f"deployment/{deployment}", "--namespace", namespace]
    if dry_run:
        # Server-side dry run: the API server runs every check (permissions, admission, history) but
        # stores nothing. That catches "no rollout history found" before a human approves anything.
        args.append("--dry-run=server")
    return run_kubectl(args)
