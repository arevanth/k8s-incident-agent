"""ask_specialist: the tool the lead uses to delegate. A specialist is just a tool whose function runs a whole agent.

The tool's text is built from SPECIALISTS, so each specialist describes itself (in its own file)
and adding one needs no change here.
"""
from agent import run_agent
from specialists import SPECIALISTS
from tools import Tool

# One line per specialist, e.g. "- network: Pods that look Running and Ready, but ..."
TEAM = "\n".join(f"- {name}: {config.description}" for name, config in SPECIALISTS.items())

ASK_SPECIALIST_TOOL = {
    "name": "ask_specialist",
    "description": (
        "Ask a specialist agent ONE question and get back its findings: Finding, Evidence, Not checked, "
        "Confidence. The specialist investigates with its own read-only tools and may take a minute.\n"
        f"Pick the specialist whose area fits:\n{TEAM}\n"
        "The specialist sees ONLY your question: not the alerts, not your other tool results, not other "
        "specialists' answers. So make the question self-contained: include the namespace, the exact pod, "
        "deployment, Service or node names, what the alerts say, and what you already know or ruled out. "
        "You can ask several specialists, or ask the same one a follow-up question."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "specialist": {
                "type": "string",
                "enum": list(SPECIALISTS),
                "description": "Which specialist to ask.",
            },
            "question": {
                "type": "string",
                "description": "A self-contained question, e.g. 'In namespace shop, frontend returns 502 when "
                               "calling Service backend, but backend pods are Running and 1/1 Ready. "
                               "Why does traffic not reach them?'",
            },
        },
        "required": ["specialist", "question"],
    },
}


def ask_specialist(specialist: str, question: str) -> str:
    """Run one specialist agent on the lead's question and return its findings as the tool result."""
    config = SPECIALISTS[specialist]  # the enum in the schema keeps this to known names
    print(f"[lead -> {specialist}] {question}", flush=True)
    findings = run_agent(user_message=question, config=config)
    return findings or f"The {specialist} specialist returned no findings (it may have hit its turn limit)."


ASK_SPECIALIST = Tool(definition=ASK_SPECIALIST_TOOL, function=ask_specialist)
