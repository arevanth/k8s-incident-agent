"""Step 6: score the agent against every lab scenario, as a Langfuse experiment.

Files:
  evals/eval.py      this runner: one experiment item per scenario
  evals/scenario.py  the task: inject -> wait for alerts -> agent investigates -> reset
  evals/judge.py     the evaluator: the judge grades each report against the ground truth

Run from the project root:
  uv run python -m evals.eval lead      # the lead + specialists (default)
  uv run python -m evals.eval single    # the Phase 1 single agent, for comparison

Results: Langfuse -> Experiments, one run per eval, with the 5 judge scores and a total per scenario.
"""
import os
import sys
from datetime import datetime, timezone

import yaml

from lead import LEAD
from single_agent import SINGLE_AGENT
from evals.judge import JUDGE_MODEL, judge_evaluator
from evals.scenario import SCENARIOS_DIR, make_task
from tracing import langfuse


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


AGENTS = {"lead": LEAD, "single": SINGLE_AGENT}


def main() -> None:
    config = AGENTS[sys.argv[1] if len(sys.argv) > 1 else "lead"]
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
            metadata={"agent_version": config.version, "model": config.model,
                      "judge_model": JUDGE_MODEL},
        )
    finally:
        lf.flush()  # send any buffered traces before exiting
    print("Done", flush=True)


if __name__ == "__main__":
    main()
