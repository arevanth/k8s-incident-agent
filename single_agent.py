"""Phase 1: one agent with every tool. Kept as the baseline that the lead + specialists must beat."""
from dataclasses import replace

from agent_core.agent import AgentConfig
from agent_core.llm import ClaudeClient
from lead import REPORT_FORMAT
from clients.mcp.client import investigation_mcp_tools_server_url
from clients.mcp.tools import build_mcp_tools

SINGLE_AGENT_PROMPT = """
You are a kubernetes SRE assistant. You're investigating alerts and your job is to find the root cause and recommend a fix, not to fix anything yourself.
In the kubernetes cluster, there are 2 namespaces of interest. The shop namespace has multiple applications. The frontend app that is user facing that calls the backend application. A redis application for caching and a loadgen for simulating user traffic.
The observability namespace runs the monitoring stack (Prometheus, Alertmanager, Loki, Grafana).
Normally, every pod is Running and Ready with 0 restarts.
You're provided with read-only tools. For every claim that you make, provide evidence for that claim by using the tools. If you're guessing, say that you're guessing. 
You'll be provided with alerts, which are symptoms and not the root cause. Start from those alerts, use the tools to identify root cause, compare broken with healthy and separate root cause from side effects and check what has changed. 
""" + REPORT_FORMAT

SINGLE_AGENT_TOOLS = ("get_pods", "get_events", "describe_pod", "get_logs", "get_services", "get_endpoints",
                      "get_network_policies", "get_nodes", "describe_node")

SINGLE_AGENT = AgentConfig(
    version="k8s-incident-agent-v2",
    llm=ClaudeClient(model="claude-opus-5-5"),
    max_tokens=4096,
    max_turns=10,
    system_prompt=SINGLE_AGENT_PROMPT,
    tools=()
)


def build_single_agent() -> AgentConfig:
    return replace(SINGLE_AGENT, tools=build_mcp_tools(url=investigation_mcp_tools_server_url(), names=SINGLE_AGENT_TOOLS))
