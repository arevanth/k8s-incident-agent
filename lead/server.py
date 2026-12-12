"""Webhook server: Alertmanager calls it when alerts fire or resolve, and it starts investigations.

Run from the project root:  uv run python -m lead.server   (or: make webhook)
Reports are printed and saved to reports/.

One incident per namespace: the first firing alert in a namespace opens an incident and queues one
investigation. Further alerts in that namespace (side effects, repeats) are ignored until every alert
there has resolved; after that, a new alert opens a new incident.

The webhook payload is only a trigger. The agent reads the alerts fresh from Alertmanager, so nothing in
the request body reaches the prompt.
"""
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from alerts import get_firing_alerts_in
from approve import pending_proposals
from lead.incident import investigate_namespace
from lead import build_lead

HOST = "127.0.0.1"     # local only; Docker Desktop forwards host.docker.internal from the cluster here
PORT = 8090
SETTLE_SECONDS = 60    # wait after the first alert so related alerts can fire too
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"  # project root

# namespace -> "queued" | "running" | "done". None is the key for cluster-level alerts (e.g. NodeNotReady).
incidents: dict[str | None, str] = {}
lock = threading.Lock()
# One worker: investigations run one at a time, because they share one cluster
investigations = ThreadPoolExecutor(max_workers=1)

app = FastAPI(title="alert-webhook")


def log(message: str) -> None:
    print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def save_report(namespace: str | None, report: str) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    path = REPORTS_DIR / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{namespace or 'cluster'}.md"
    path.write_text(report)
    return path


def investigate(namespace: str | None) -> None:
    """One incident: let related alerts fire, then run the lead on everything firing in the namespace."""
    name = namespace or "cluster"
    time.sleep(SETTLE_SECONDS)
    with lock:
        incidents[namespace] = "running"
    try:
        alerts = get_firing_alerts_in(namespace=namespace)
        if not alerts:
            log(f"[{name}] alerts resolved before the investigation started")
            with lock:
                del incidents[namespace]
            return
        log(f"[{name}] investigating {len(alerts)} alert(s)")
        before = {proposal["id"] for proposal in pending_proposals()}
        report = investigate_namespace(namespace=namespace, alerts=alerts, config=build_lead())
        print(report, flush=True)
        log(f"[{name}] report saved to {save_report(namespace=namespace, report=report)}")
        # The lead only proposes; a human decides, whenever they get to it (nobody watches this terminal).
        # In production this would be a Slack/PagerDuty message with a link instead of a log line.
        for proposal in pending_proposals():
            if proposal["id"] not in before:
                log(f"[{name}] fix proposed: {proposal['action']} deployment/{proposal['deployment']}. "
                    f"Review: make approve ID={proposal['id']}")
    except Exception as e:  # keep the server running; this incident stays open until its alerts resolve
        log(f"[{name}] investigation failed: {e}")
    with lock:
        if incidents.get(namespace) == "running":
            incidents[namespace] = "done"


@app.post("/alerts")
def alerts(payload: dict) -> dict:
    """Alertmanager's webhook. Replies at once (it retries if we're slow); investigations run in the worker.
    Opens an incident for each namespace with a new firing alert; closes incidents whose alerts all resolved."""
    for alert in payload.get("alerts", []):
        namespace = alert.get("labels", {}).get("namespace")
        name = namespace or "cluster"
        with lock:
            state = incidents.get(namespace)
            if alert.get("status") == "firing" and state is None:
                incidents[namespace] = "queued"
                investigations.submit(investigate, namespace)
                log(f"[{name}] new incident, investigating in {SETTLE_SECONDS}s")
            elif alert.get("status") == "resolved" and state == "done" and not get_firing_alerts_in(namespace=namespace):
                del incidents[namespace]
                log(f"[{name}] all alerts resolved, incident closed")
    return {}


if __name__ == "__main__":
    log(f"listening on http://{HOST}:{PORT}/alerts")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
