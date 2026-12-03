"""Running one scenario: inject the fault -> wait 120s -> agent investigates -> reset."""
import subprocess
import time
from pathlib import Path

from step5_incident import investigate

ROOT = Path(__file__).resolve().parent.parent  # project root (this file is in evals/)
WAIT_SECONDS = 120  # time for the fault to develop and its alerts to fire
SCENARIOS_DIR = ROOT / "testenv" / "scenarios"
SCENARIO_SH = ROOT / "testenv" / "scripts" / "scenario.sh"


def run_scenario(action: str, scenario_id: str | None = None, timeout: int = 900) -> None:
    """Run testenv/scripts/scenario.sh, e.g. action="inject" with a scenario_id, or action="reset"; raise if it fails."""
    command = [str(SCENARIO_SH), action] + ([scenario_id] if scenario_id else [])
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-5:])
        raise RuntimeError(f"scenario.sh {action} {scenario_id or ''} failed:\n{tail}")


def task(item: dict) -> str:
    """Langfuse experiment task: break the lab for one scenario, let the agent investigate, return its report."""
    sid = item["input"]
    print(f"[{sid}] Running scenario", flush=True)
    run_scenario(action="inject", scenario_id=sid)
    try:
        print(f"[{sid}] Sleeping {WAIT_SECONDS}s", flush=True)
        time.sleep(WAIT_SECONDS)
        print(f"[{sid}] Investigating", flush=True)
        return investigate()
    finally:
        print(f"[{sid}] Resetting the lab", flush=True)
        run_scenario(action="reset")
