from agent import build_incident_prompt, run_agent
from agent_config import DEFAULT_CONFIG
from alerts import get_firing_alerts


def investigate() -> str:
    """Investigate the firing alerts, one investigation per namespace. Returns the report(s), or "" if none."""
    firing_alerts = get_firing_alerts()
    grouped_alerts = {}
    for alert in firing_alerts:
        grouped_alerts.setdefault(alert["namespace"], []).append(alert)

    reports = []
    for namespace, alerts in grouped_alerts.items():
        incident_prompt = build_incident_prompt(alerts, namespace)
        reports.append(run_agent(incident_prompt, DEFAULT_CONFIG) or "")
    return "\n\n".join(reports)


if __name__ == "__main__":
    print(investigate() or "no incidents")
