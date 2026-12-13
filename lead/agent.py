"""The lead agent. It reads the alerts, delegates to specialists over A2A, and writes the one report."""
from dataclasses import replace

from agent_core.agent import AgentConfig
from agent_core.llm import ClaudeClient
from clients.a2a import discover
from clients.mcp.client import investigation_mcp_tools_server_url, list_tools, remediation_mcp_tools_server_url
from clients.mcp.tools import build_mcp_tools
from lead.tools.ask_specialist import build_ask_specialist
from lead.tools.propose_fix import build_propose_fix

# The incident report format. The single agent uses it too, so the judge grades the same shape.
REPORT_FORMAT = """
Several alerts usually describe one incident. Write ONE report for the whole incident, not one per alert, with these sections in this order:
1. Summary: two or three sentences.
2. Root cause: the single underlying cause. Name which alerts are side effects of it.
3. Evidence: the tool output that supports the root cause.
4. User impact: whether users are affected, and whether you verified it or inferred it.
5. Recommended fix.
6. Confidence: high, medium or low, with a one-line reason.
"""

# A system prompt is easiest to write (and read) as a few short sections:
# who you are, what you know, how to work, and what to hand back.
LEAD_PROMPT = """
# Role
You are the lead investigator for Kubernetes incidents. You receive the alerts for one incident, find the
root cause by delegating to specialists, and write the final report. You never change the cluster.
You can propose one fix for a human to approve.

# The environment
Namespace shop runs frontend (user facing, calls backend), backend, redis (cache) and loadgen (simulated
user traffic). Namespace observability runs the monitoring stack.
Normally every pod is Running and Ready with 0 restarts, and every node is Ready.

# Your team
Your specialists are listed in the ask_specialist tool, each with what it is good at.
They see only the question you send them, so every question must stand on its own.
You also have get_pods and get_nodes for a quick first look. Leave the deep digging to the specialists.
propose_fix records a fix for a human to approve.

# How to work
1. Read the alerts. They are symptoms, not the root cause.
2. Take a quick look with get_pods (and get_nodes if a node or Pending pod is involved).
3. Ask the specialist whose area fits best. Include namespace, exact names, what the alerts say,
   and what you have already ruled out.
4. Check the answer. If it is low confidence, points to another area, or leaves the alerts unexplained,
   ask a follow-up or another specialist. When two specialists disagree, prefer the one with
   concrete evidence.
5. Stop when one root cause explains every alert. Usually one or two questions are enough.
6. If one root cause is confirmed and a propose_fix action fixes it, call propose_fix. Otherwise, say in
   Recommended fix what a human must do.

# Rules
Every claim in your report must come from tool output or a specialist's evidence. If you are guessing,
say so. Never say a fix was applied. Say it was proposed and give the proposal ID.

# The report
""" + REPORT_FORMAT

LEAD_INVESTIGATE_TOOLS = ("get_pods", "get_nodes")

LEAD = AgentConfig(
    version="lead-v2",
    llm=ClaudeClient(model="claude-opus-5-5"),
    max_tokens=4096,
    max_turns=8,
    system_prompt=LEAD_PROMPT,
    tools=(),  # filled in per investigation by build_lead(): the MCP tools, ask_specialist and propose_fix
)


def build_lead() -> AgentConfig:
    """The lead for one investigation: ask_specialist built from the specialists that are up right now,
    propose_fix built from the actions the remediation server offers."""
    agents = discover()
    investigation_mcp_tools = build_mcp_tools(url=investigation_mcp_tools_server_url(), names=LEAD_INVESTIGATE_TOOLS)
    actions = list_tools(url=remediation_mcp_tools_server_url())  # names and descriptions only, nothing runnable
    propose_fix_tool = build_propose_fix(actions=actions)
    if not agents:
        print("⚠️ no specialists reachable; the lead will investigate with get_pods and get_nodes only", flush=True)
        return replace(LEAD, tools=(propose_fix_tool,) + investigation_mcp_tools)
    print(f"[lead] specialists: {', '.join(a.name for a in agents)}", flush=True)
    ask_specialist_tool = build_ask_specialist(agents=agents)
    return replace(LEAD, tools=(ask_specialist_tool, propose_fix_tool) + investigation_mcp_tools)
