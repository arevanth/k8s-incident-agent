"""Running one scenario: inject the fault -> wait for its alerts to fire -> agent investigates -> reset."""
import subprocess
from pathlib import Path


from agent_core.agent import AgentConfig
from alerts import get_firing_alerts
from lead.incident import investigate_namespace

ROOT = Path(__file__).resolve().parent.parent  # project root (this file is in evals/)
ALERT_TIMEOUT = 420  # max seconds to wait for a scenario's expected alerts to fire
SCENARIOS_DIR = ROOT / "testenv" / "scenarios"
SCENARIO_SH = ROOT / "testenv" / "scripts" / "scenario.sh"


def run_scenario(action: str, scenario_id: str | None = None, alert_timeout: int | None = None,
                 timeout: int = 900) -> None:
    """Run testenv/scripts/scenario.sh: action="inject"/"verify" with a scenario_id, or action="reset"; raise if it fails."""
    command = [str(SCENARIO_SH), action] + ([scenario_id] if scenario_id else [])
    if alert_timeout is not None:
        command.append(str(alert_timeout))
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-5:])
        raise RuntimeError(f"scenario.sh {action} {scenario_id or ''} failed:\n{tail}")


def investigate(config: AgentConfig) -> str:
    """Investigate everything firing now, one investigation per namespace. Returns the report(s), or "".
    (The webhook server does this as alerts arrive; the eval does it once the scenario's alerts fire.)"""
    grouped_alerts = {}
    for alert in get_firing_alerts():
        grouped_alerts.setdefault(alert["namespace"], []).append(alert)
    reports = [investigate_namespace(namespace=namespace, alerts=alerts, config=config)
               for namespace, alerts in grouped_alerts.items()]
    return "\n\n".join(reports)


def make_task(config: AgentConfig):
    """Build the Langfuse experiment task for one agent (the single agent or the lead)."""
    def task(item: dict) -> str:
        """Break the lab for one scenario, let the agent investigate, return its report."""
        return run_one(scenario_id=item["input"], config=config)
    return task


def run_one(scenario_id: str, config: AgentConfig) -> str:
    sid = scenario_id
    print(f"[{sid}] Running scenario", flush=True)
    run_scenario(action="inject", scenario_id=sid)
    try:
        # Wait until every alert the scenario expects is firing (checks every 15s; raises on timeout,
        # so Langfuse marks the item as failed instead of grading an empty report).
        print(f"[{sid}] Waiting for alerts", flush=True)
        run_scenario(action="verify", scenario_id=sid, alert_timeout=ALERT_TIMEOUT)
        print(f"[{sid}] Investigating", flush=True)
        return investigate(config=config)
    finally:
        print(f"[{sid}] Resetting the lab", flush=True)
        run_scenario(action="reset")
