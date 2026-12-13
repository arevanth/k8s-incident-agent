"""The workload specialist. Pods that crash, restart, are Pending, not ready, or can't pull their image."""
from agent_core.agent import AgentConfig
from agent_core.llm import ClaudeClient
from specialists.common.prompt import SPECIALIST_BASE

WORKLOAD_PROMPT = SPECIALIST_BASE + """
Your area: workloads. Why a pod is crashing, restarting, Pending, not ready, or failing to pull its image.
Compare a broken pod with a healthy one of the same app. Check Last State, exit codes, resource limits,
probes, image, config and env, and the previous container's logs for crashed pods.
"""

WORKLOAD_TOOLS = ("get_pods", "get_events", "describe_pod", "get_logs")

WORKLOAD = AgentConfig(
    version="workload-specialist-v1",
    llm=ClaudeClient(model="claude-opus-5-5"),
    max_tokens=4096,
    max_turns=8,
    system_prompt=WORKLOAD_PROMPT,
    tools=(),
    description=("Pods that crash, restart, are Pending or not ready, or cannot pull their image. "
                 "Finds why from pod state, exit codes, limits, probes, events and logs."),
)
