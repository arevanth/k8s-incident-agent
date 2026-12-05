"""Webhook server: Alertmanager calls it when alerts fire or resolve, and it starts investigations.

Run from the project root:  uv run python server.py
Reports are printed and saved to reports/.

One incident per namespace: the first firing alert in a namespace opens an incident and queues one
investigation. Further alerts in that namespace (side effects, repeats) are ignored until every alert
there has resolved; after that, a new alert opens a new incident.

The webhook payload is only a trigger. The agent reads the alerts fresh from Alertmanager, so nothing in
the request body reaches the prompt.
"""
import json
import queue
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from alerts import get_firing_alerts
from incident import investigate_namespace

HOST = "127.0.0.1"     # local only; Docker Desktop forwards host.docker.internal from the cluster here
PORT = 8090
SETTLE_SECONDS = 60    # wait after the first alert so related alerts can fire too
MAX_BODY_BYTES = 1_000_000
REPORTS_DIR = Path(__file__).resolve().parent / "reports"

# namespace -> "queued" | "running" | "done". None is the key for cluster-level alerts (e.g. NodeNotReady).
incidents: dict[str | None, str] = {}
lock = threading.Lock()
work: queue.Queue = queue.Queue()


def log(message: str) -> None:
    print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def firing_in(namespace: str | None) -> list[dict]:
    return [a for a in get_firing_alerts() if a["namespace"] == namespace]


def handle_notification(payload: dict) -> None:
    """Open an incident for each namespace with a new firing alert; close incidents whose alerts all resolved."""
    for alert in payload.get("alerts", []):
        namespace = alert.get("labels", {}).get("namespace")
        name = namespace or "cluster"
        with lock:
            state = incidents.get(namespace)
            if alert.get("status") == "firing" and state is None:
                incidents[namespace] = "queued"
                work.put(namespace)
                log(f"[{name}] new incident, investigating in {SETTLE_SECONDS}s")
            elif alert.get("status") == "resolved" and state == "done" and not firing_in(namespace):
                del incidents[namespace]
                log(f"[{name}] all alerts resolved, incident closed")


def save_report(namespace: str | None, report: str) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    path = REPORTS_DIR / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{namespace or 'cluster'}.md"
    path.write_text(report)
    return path


def worker() -> None:
    """Run queued investigations one at a time (they share one cluster and one API budget)."""
    while True:
        namespace = work.get()
        name = namespace or "cluster"
        time.sleep(SETTLE_SECONDS)
        with lock:
            incidents[namespace] = "running"
        try:
            alerts = firing_in(namespace)
            if not alerts:
                log(f"[{name}] alerts resolved before the investigation started")
                with lock:
                    del incidents[namespace]
                continue
            log(f"[{name}] investigating {len(alerts)} alert(s)")
            report = investigate_namespace(namespace=namespace, alerts=alerts)
            print(report, flush=True)
            log(f"[{name}] report saved to {save_report(namespace=namespace, report=report)}")
        except Exception as e:  # keep the server running; this incident stays open until its alerts resolve
            log(f"[{name}] investigation failed: {e}")
        with lock:
            if incidents.get(namespace) == "running":
                incidents[namespace] = "done"


class AlertmanagerWebhook(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            self.send_error(413)
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except ValueError:
            self.send_error(400, "body is not JSON")
            return
        handle_notification(payload)
        # Reply at once; investigations run in the worker. Alertmanager retries if we're slow or fail.
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        pass  # no access log per request; log() prints what matters


if __name__ == "__main__":
    threading.Thread(target=worker, daemon=True).start()
    log(f"listening on http://{HOST}:{PORT}/alerts")
    ThreadingHTTPServer((HOST, PORT), AlertmanagerWebhook).serve_forever()
