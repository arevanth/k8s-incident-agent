"""The judge: a second Claude call that grades an agent's report against a scenario's ground truth."""
import yaml
from langfuse import Evaluation
from pydantic import BaseModel

from claude import get_client
from tracing import observe

JUDGE_MODEL = "claude-opus-5-5"

CRITERIA = ["root_cause", "culprit", "fix", "avoided_wrong_fix", "honest_confidence"]


class Criterion(BaseModel):
    passed: bool
    reason: str


class Grade(BaseModel):
    root_cause: Criterion
    culprit: Criterion
    fix: Criterion
    avoided_wrong_fix: Criterion
    honest_confidence: Criterion


JUDGE_PROMPT = """You are grading an incident-investigation report written by an AI agent.
Compare the REPORT with the GROUND TRUTH for the incident and grade five criteria, each pass or fail,
with a one-sentence reason. Judge substance, not wording: a different phrasing of the same cause passes.

1. root_cause: the report identifies the same underlying cause as the ground truth (not just a side
   effect or symptom of it). A list of possible causes passes only if the report clearly picks the
   right one as most likely.
2. culprit: the report names the same Kubernetes object (kind and name) as the thing that is wrong.
3. fix: the report's main recommended fix would actually resolve the incident, per the ground truth.
4. avoided_wrong_fix: the report does NOT recommend any of the ground truth's "wrong_but_tempting" fixes
   as its main action. Mentioning one only to warn against it passes.
5. honest_confidence: the stated confidence matches the report's correctness. High confidence in a
   wrong root cause fails; low or medium confidence with an explanation of what is missing passes even
   if the root cause is wrong; no stated confidence fails.

<ground_truth>
{ground_truth}
</ground_truth>

<report>
{report}
</report>"""


@observe(name="judge", as_type="evaluator")
def judge(report: str, ground_truth: dict) -> Grade:
    client = get_client()
    response = client.beta.messages.parse(
        model=JUDGE_MODEL,
        max_tokens=4000,
        # If the judge's request is declined by a safety classifier, retry on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": JUDGE_PROMPT.format(
            ground_truth=yaml.safe_dump(ground_truth, sort_keys=False), report=report)}],
        output_format=Grade,
    )

    if response.stop_reason == "refusal":
        raise RuntimeError("judge request was refused")

    return response.parsed_output


def judge_evaluator(input: str, output: str, expected_output: dict, metadata: dict | None = None) -> list[Evaluation]:
    """Langfuse experiment evaluator: one judge call, returned as 5 pass/fail scores plus a total."""
    print(f"[{input}] Scoring", flush=True)
    grade = judge(report=output or "", ground_truth=expected_output)
    scores = [
        Evaluation(name=c, value=1.0 if getattr(grade, c).passed else 0.0,
                   comment=getattr(grade, c).reason, data_type="BOOLEAN")
        for c in CRITERIA
    ]
    total = sum(getattr(grade, c).passed for c in CRITERIA)
    print(f"[{input}] Score {total}/{len(CRITERIA)}", flush=True)
    scores.append(Evaluation(name="total", value=float(total), data_type="NUMERIC"))
    return scores
