"""The network specialist. Pods that look healthy, but traffic doesn't reach them."""
from agent import AgentConfig
from specialists.common.prompt import SPECIALIST_BASE
from tools import DESCRIBE_POD, GET_ENDPOINTS, GET_LOGS, GET_NETWORK_POLICIES, GET_PODS, GET_SERVICES

NETWORK_PROMPT = SPECIALIST_BASE + """
Your area: networking. Why traffic does not reach pods that look Running and Ready.
Check that each Service's selector matches the labels of the pods it should route to, that its endpoints
are not empty, that ports match, and whether a NetworkPolicy blocks the traffic. Callers' logs show
whether requests fail fast (no endpoints, refused) or time out (often a NetworkPolicy).
"""

NETWORK = AgentConfig(
    version="network-specialist-v1",
    model="claude-opus-5-5",
    max_tokens=4096,
    max_turns=8,
    system_prompt=NETWORK_PROMPT,
    tools=(GET_SERVICES, GET_ENDPOINTS, GET_NETWORK_POLICIES, GET_PODS, DESCRIBE_POD, GET_LOGS),
    description=("Pods that look Running and Ready, but callers get errors or timeouts. "
                 "Checks Services, their selectors and endpoints, ports, and NetworkPolicies."),
)
