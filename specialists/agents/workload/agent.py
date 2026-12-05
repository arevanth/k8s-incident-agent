"""The workload specialist. Pods that crash, restart, are Pending, not ready, or can't pull their image."""
from agent import AgentConfig
from specialists.common.prompt import SPECIALIST_BASE
from tools import DESCRIBE_POD, GET_EVENTS, GET_LOGS, GET_PODS

WORKLOAD_PROMPT = SPECIALIST_BASE + """
Your area: workloads. Why a pod is crashing, restarting, Pending, not ready, or failing to pull its image.
Compare a broken pod with a healthy one of the same app. Check Last State, exit codes, resource limits,
probes, image, config and env, and the previous container's logs for crashed pods.
"""

WORKLOAD = AgentConfig(
    version="workload-specialist-v1",
    model="claude-opus-5-5",
    max_tokens=4096,
    max_turns=8,
    system_prompt=WORKLOAD_PROMPT,
    tools=(GET_PODS, GET_EVENTS, DESCRIBE_POD, GET_LOGS),
    description=("Pods that crash, restart, are Pending or not ready, or cannot pull their image. "
                 "Finds why from pod state, exit codes, limits, probes, events and logs."),
)
