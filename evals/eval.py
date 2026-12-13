"""Step 6: score the agent against every lab scenario, as a Langfuse experiment.

Files:
  evals/eval.py      this runner: one experiment item per scenario
  evals/scenario.py  the task: inject -> wait for alerts -> agent investigates -> reset
  evals/judge.py     the evaluator: the judge grades each report against the ground truth

Run from the project root:
  uv run python -m evals.eval lead      # the lead + specialists (default; start the 3 specialist servers first)
  uv run python -m evals.eval single    # the Phase 1 single agent, for comparison

Results: Langfuse -> Experiments, one run per eval, with the 5 judge scores and a total per scenario.
"""
import sys
from datetime import datetime, timezone

import yaml

from agent_core.agent import AgentConfig
from lead import build_lead
from single_agent import build_single_agent
from evals.judge import JUDGE_LLM, judge_evaluator
from evals.scenario import SCENARIOS_DIR, make_task, run_scenario
from agent_core.tracing import langfuse


def load_items() -> list[dict]:
    """One experiment item per scenario. The ground truth goes only to the judge, never to the agent."""
    items = []
    for path in sorted(SCENARIOS_DIR.glob("*/scenario.yaml")):
        scenario = yaml.safe_load(path.read_text())
        items.append({
            "input": scenario["id"],
            "expected_output": scenario["ground_truth"],
            "metadata": {"difficulty": scenario.get("difficulty")},
        })
    return items


def get_agent(name: str) -> AgentConfig:
    """The agent to evaluate, built once for the whole run: "lead" (with the specialists) or "single"."""
    if name == "lead":
        return build_lead()
    if name == "single":
        return build_single_agent()
    sys.exit(f"unknown agent {name!r}: use lead or single")


def main() -> None:
    config = get_agent(name=sys.argv[1] if len(sys.argv) > 1 else "lead")
    # Start from a healthy lab: a scenario left active (e.g. by a manual run) makes every inject fail
    print("Resetting the lab", flush=True)
    run_scenario(action="reset")
    time_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lf = langfuse()
    try:
        lf.run_experiment(
            name="k8s-incident-agent",
            run_name=f"{config.version}-{time_stamp}",
            data=load_items(),
            task=make_task(config=config),
            evaluators=[judge_evaluator],
            max_concurrency=1,  # every scenario breaks the same cluster, so run them one at a time
            metadata={"agent_version": config.version, "model": config.llm.model,
                      "judge_model": JUDGE_LLM.model},
        )
    finally:
        lf.flush()  # send any buffered traces before exiting
    print("Done", flush=True)


if __name__ == "__main__":
    main()
