"""The lead agent. It reads the alerts, delegates to specialists over A2A, and writes the one report."""
from dataclasses import replace

from agent import AgentConfig
from tools.a2a import build_ask_specialist, discover
from tools.mcp.client import server_url
from tools.mcp.mcp_tools import build_mcp_tools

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
root cause by delegating to specialists, and write the final report. You do not fix anything.

# The environment
Namespace shop runs frontend (user facing, calls backend), backend, redis (cache) and loadgen (simulated
user traffic). Namespace observability runs the monitoring stack.
Normally every pod is Running and Ready with 0 restarts, and every node is Ready.

# Your team
Your specialists are listed in the ask_specialist tool, each with what it is good at.
They see only the question you send them, so every question must stand on its own.
You also have get_pods and get_nodes for a quick first look. Leave the deep digging to the specialists.

# How to work
1. Read the alerts. They are symptoms, not the root cause.
2. Take a quick look with get_pods (and get_nodes if a node or Pending pod is involved).
3. Ask the specialist whose area fits best. Include namespace, exact names, what the alerts say,
   and what you have already ruled out.
4. Check the answer. If it is low confidence, points to another area, or leaves the alerts unexplained,
   ask a follow-up or another specialist. When two specialists disagree, prefer the one with
   concrete evidence.
5. Stop when one root cause explains every alert. Usually one or two questions are enough.

# Rules
Every claim in your report must come from tool output or a specialist's evidence. If you are guessing,
say so.

# The report
""" + REPORT_FORMAT

LEAD_TOOLS = ("get_pods", "get_nodes")

LEAD = AgentConfig(
    version="lead-v1",
    model="claude-opus-5-5",
    max_tokens=4096,
    max_turns=8,
    system_prompt=LEAD_PROMPT,
    tools=(),  # filled in per investigation by build_lead(): the MCP tools, plus ask_specialist
)


def build_lead() -> AgentConfig:
    """The lead for one investigation, with an ask_specialist tool built from the specialists that are up right now."""
    agents = discover()
    mcp_tools = build_mcp_tools(url=server_url(), names=LEAD_TOOLS)
    if not agents:
        print("⚠️ no specialists reachable; the lead will investigate with get_pods and get_nodes only", flush=True)
        return replace(LEAD, tools=mcp_tools)
    print(f"[lead] specialists: {', '.join(a.name for a in agents)}", flush=True)
    return replace(LEAD,
                   tools=(build_ask_specialist(agents=agents),) + mcp_tools)
