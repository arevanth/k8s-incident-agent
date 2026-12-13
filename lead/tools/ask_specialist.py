"""ask_specialist: the tool the lead uses to delegate, built from the specialists' Agent Cards.

It's built fresh for each investigation, from whichever specialists answered discovery, so the
lead only ever sees specialists that are actually up.
"""
from clients.a2a.client import RemoteAgent, send_message, wait_for_task
from specialists.models.task import TaskState
from agent_core.agent import Tool


def build_ask_specialist(agents: list[RemoteAgent]) -> Tool:
    by_name = {agent.name: agent for agent in agents}
    # One line per specialist, straight from its card, e.g. "- network-specialist: Pods that look ..."
    team = "\n".join(f"- {agent.name}: {agent.description}" for agent in agents)

    definition = {
        "name": "ask_specialist",
        "description": (
            "Ask a specialist agent ONE question and get back its findings: Finding, Evidence, Not checked, "
            "Confidence. The specialist investigates with its own read-only tools and may take a minute.\n"
            f"Pick the specialist whose area fits:\n{team}\n"
            "The specialist sees ONLY your question: not the alerts, not your other tool results, not other "
            "specialists' answers. So make the question self-contained: include the namespace, the exact pod, "
            "deployment, Service or node names, what the alerts say, and what you already know or ruled out. "
            "You can ask several specialists, or ask the same one a follow-up question."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "specialist": {"type": "string", "enum": list(by_name), "description": "Which specialist to ask."},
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
        """Send the question over A2A, poll until the task is done, and return its findings as the tool result."""
        agent = by_name[specialist]  # the enum keeps this to discovered names
        print(f"[lead -> {agent.name} @ {agent.url}] {question}", flush=True)
        task = send_message(agent=agent, text=question)        # returns at once, task not finished
        task = wait_for_task(agent=agent, task=task)           # polls GetTask until completed or failed
        text = "\n".join(part.text for artifact in task.artifacts for part in artifact.parts)
        if task.status.state != TaskState.COMPLETED:
            return f"The {agent.name} task ended as {task.status.state.value}: {text or 'no details'}"
        return text or f"The {agent.name} returned no findings."

    return Tool(definition=definition, function=ask_specialist)
