"""Fetch firing alerts from the lab's Alertmanager.

This is the agent's *trigger*, not a tool: your code calls it to decide what to investigate.
Claude never calls it.
"""
import json
import urllib.parse
import urllib.request

ALERTMANAGER_URL = "http://127.0.0.1:30093"


def get_firing_alerts() -> list[dict]:
    """Return every active, non-silenced alert, oldest first.

    Each alert is simplified to:
      {"name", "severity", "namespace", "labels", "summary", "starts_at"}
    """
    query = urllib.parse.urlencode({"active": "true", "silenced": "false", "inhibited": "false"})
    with urllib.request.urlopen(f"{ALERTMANAGER_URL}/api/v2/alerts?{query}", timeout=10) as resp:
        raw = json.load(resp)

    alerts = []
    for a in raw:
        labels = a.get("labels", {})
        alerts.append({
            "name": labels.get("alertname", "unknown"),
            "severity": labels.get("severity", "unknown"),
            "namespace": labels.get("namespace"),  # None for cluster-level alerts like NodeNotReady
            "labels": labels,
            "summary": a.get("annotations", {}).get("summary", ""),
            "starts_at": a.get("startsAt", ""),
        })

    return sorted(alerts, key=lambda a: a["starts_at"])


def get_firing_alerts_in(namespace: str | None) -> list[dict]:
    """The firing alerts of one namespace. None means cluster-level alerts (e.g. NodeNotReady), which
    have no namespace label; it does not mean "every namespace" (that's get_firing_alerts())."""
    return [a for a in get_firing_alerts() if a["namespace"] == namespace]


if __name__ == "__main__":
    # Quick manual check: `uv run python alerts.py`
    for alert in get_firing_alerts():
        print(json.dumps(alert, indent=2))
    print("(no alerts firing)" if not get_firing_alerts() else "")
