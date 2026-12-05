"""The infra specialist. Nodes that are down, and pods that can't be scheduled."""
from agent import AgentConfig
from specialists.common.prompt import SPECIALIST_BASE
from tools import DESCRIBE_NODE, GET_EVENTS, GET_NODES, GET_PODS

INFRA_PROMPT = SPECIALIST_BASE + """
Your area: nodes and capacity. Whether a node is down or unhealthy, and whether pods cannot be scheduled.
Check node status, conditions and taints, which pods run on which node, and for Pending pods whether
any node has enough allocatable CPU and memory for the pod's requests.
"""

INFRA = AgentConfig(
    version="infra-specialist-v1",
    model="claude-opus-5-5",
    max_tokens=4096,
    max_turns=8,
    system_prompt=INFRA_PROMPT,
    tools=(GET_NODES, DESCRIBE_NODE, GET_PODS, GET_EVENTS),
    description=("A node that is NotReady or unhealthy, or pods that cannot be scheduled. "
                 "Checks node status, conditions and taints, and whether pods fit the nodes' free CPU and memory."),
)
