# Lab plumbing: always use the lab's pinned kubectl and isolated kubeconfig,
# resolved relative to this file so it works no matter which directory you run from.
import os
import re
import subprocess
from pathlib import Path

TESTENV = Path(__file__).resolve().parent.parent.parent / "testenv"
KUBECTL = str(TESTENV / ".bin" / "kubectl")
KUBE_ENV = dict(os.environ) | {"KUBECONFIG": str(TESTENV / ".kube" / "config")}

# Kubernetes namespace names: lowercase letters, digits and '-', max 63 chars.
NAMESPACE_RE = re.compile(r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$")


def run_kubectl(args: list[str]) -> str:
    """Run the lab's kubectl and return its output. Raises on timeout or a non-zero exit."""
    try:
        result = subprocess.run(
            [KUBECTL] + args,
            capture_output=True,
            text=True,
            timeout=15,
            env=KUBE_ENV,
        )
    except subprocess.TimeoutExpired:
        raise Exception("ERROR: kubectl timed out after 15s (is the lab cluster running? try `make -C testenv status`)")

    if result.returncode != 0:
        raise Exception(f"ERROR: kubectl failed: {result.stderr.strip()}")

    # kubectl prints "No resources found ..." to stderr with an empty stdout.
    return result.stdout.strip() or result.stderr.strip()


def validate_namespace(namespace: str) -> bool:
    if not NAMESPACE_RE.fullmatch(namespace):
        return False
    return True


# Pod names (DNS subdomain): lowercase letters, digits, '-' and '.', max 253 chars.
# Must start and end with a letter or digit, so a name can never look like a flag ("--...").
POD_NAME_RE = re.compile(r"^[a-z0-9]([-a-z0-9.]{0,251}[a-z0-9])?$")


def validate_pod_name(pod_name: str) -> bool:
    return bool(POD_NAME_RE.fullmatch(pod_name))


def validate_node_name(node_name: str) -> bool:
    # Node names follow the same DNS-subdomain rules as pod names.
    return bool(POD_NAME_RE.fullmatch(node_name))


def validate_deployment_name(deployment: str) -> bool:
    # Deployment names follow the same DNS-subdomain rules as pod names.
    return bool(POD_NAME_RE.fullmatch(deployment))


# Container names (DNS label): lowercase letters, digits and '-', max 63 chars.
CONTAINER_NAME_RE = re.compile(r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$")


def validate_container_name(container: str) -> bool:
    return bool(CONTAINER_NAME_RE.fullmatch(container))
