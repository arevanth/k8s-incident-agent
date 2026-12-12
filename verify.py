"""Check that an applied fix actually fixed the deployment. "kubectl succeeded" is not "the incident is over".

Called by approve.py after a fix is applied. No model is involved: plain checks against the cluster.
  1. The rollout finished: every replica updated, Ready and available (polled for up to ROLLOUT_TIMEOUT).
  2. It stays healthy: after SOAK seconds no pod has restarted (catches an OOM or crash loop coming back).
  3. Alerts still firing for the deployment are recorded, but don't fail the check: Prometheus can
     take minutes to resolve an alert after the cause is gone.
"""
import json
import time

from alerts import get_firing_alerts_in
from mcp_servers.common.kube_helper import run_kubectl

ROLLOUT_TIMEOUT_SECONDS = 120
POLL_SECONDS = 5
SOAK_SECONDS = 30


def get_json(args: list[str]) -> dict:
    return json.loads(run_kubectl(args + ["-o", "json"]))


def rollout_done(deployment: dict) -> bool:
    """The controller has seen the change, and every replica is on the new version, Ready and available."""
    want = deployment["spec"].get("replicas", 1)
    status = deployment.get("status", {})
    return (
        status.get("observedGeneration", 0) >= deployment["metadata"]["generation"]
        and status.get("updatedReplicas", 0) == want
        and status.get("readyReplicas", 0) == want
        and status.get("availableReplicas", 0) == want
        and status.get("replicas", 0) == want  # no old pods left
    )


def get_pods(namespace: str, deployment: dict) -> list[dict]:
    """The deployment's pods (by its label selector), without the ones already terminating."""
    selector = ",".join(f"{key}={value}" for key, value in deployment["spec"]["selector"]["matchLabels"].items())
    pods = get_json(["get", "pods", "--namespace", namespace, "-l", selector])["items"]
    return [pod for pod in pods if "deletionTimestamp" not in pod["metadata"]]


def is_ready(pod: dict) -> bool:
    return any(c["type"] == "Ready" and c["status"] == "True" for c in pod.get("status", {}).get("conditions", []))


def restarts(pod: dict) -> int:
    return sum(c.get("restartCount", 0) for c in pod.get("status", {}).get("containerStatuses", []))


def verify(namespace: str, deployment: str) -> tuple[bool, str]:
    """(verified, what was checked). Raises only if kubectl itself fails."""
    name = f"deployment/{deployment}"

    # 1. Wait for the rollout to finish
    deadline = time.monotonic() + ROLLOUT_TIMEOUT_SECONDS
    while not rollout_done(get_json(["get", name, "--namespace", namespace])):
        if time.monotonic() > deadline:
            return False, f"rollout of {name} did not finish within {ROLLOUT_TIMEOUT_SECONDS}s"
        time.sleep(POLL_SECONDS)

    # 2. Soak: same pods, all still Ready, no new restarts
    deployment_json = get_json(["get", name, "--namespace", namespace])
    before = {pod["metadata"]["name"]: restarts(pod) for pod in get_pods(namespace, deployment_json)}
    print(f"rollout finished; watching {len(before)} pod(s) for {SOAK_SECONDS}s ...", flush=True)
    time.sleep(SOAK_SECONDS)
    after = get_pods(namespace, deployment_json)

    problems = []
    for pod in after:
        pod_name = pod["metadata"]["name"]
        if not is_ready(pod):
            problems.append(f"{pod_name} is not Ready")
        if restarts(pod) > before.get(pod_name, 0):
            problems.append(f"{pod_name} restarted {restarts(pod) - before.get(pod_name, 0)} time(s)")
    if not after:
        problems.append("no pods")
    if problems:
        return False, f"rollout finished, but after {SOAK_SECONDS}s: " + "; ".join(problems)

    # 3. Alerts (information only)
    firing = [alert["name"] for alert in get_firing_alerts_in(namespace=namespace)
              if alert["labels"].get("deployment") == deployment
              or alert["labels"].get("pod", "").startswith(f"{deployment}-")]
    alert_note = (f"; still firing (may just be slow to resolve): {', '.join(sorted(set(firing)))}"
                  if firing else "; no alerts firing for it")
    return True, f"{len(after)} pod(s) Ready, no restarts in {SOAK_SECONDS}s{alert_note}"
