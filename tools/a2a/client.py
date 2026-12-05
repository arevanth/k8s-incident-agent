"""The A2A client: find specialists by their Agent Cards, and send them questions.

The lead knows only URLs. Everything else (name, what it's good at, where to send work) comes
from each specialist's card, so specialists can move, change or be added without touching the lead.
"""
import os
import uuid
from dataclasses import dataclass

import httpx

from specialists.models.task import Task

# Where to look for specialists. Override with SPECIALIST_URLS="http://host1:9101,http://host2:9102".
DEFAULT_URLS = "http://127.0.0.1:9101,http://127.0.0.1:9102,http://127.0.0.1:9103"
CARD_PATH = "/.well-known/agent-card.json"
CARD_TIMEOUT_SECONDS = 3      # a card is tiny; a slow answer means the server is unwell
TASK_TIMEOUT_SECONDS = 600    # an investigation can take minutes


@dataclass(frozen=True)
class RemoteAgent:
    name: str          # from the card, e.g. "network-specialist"
    description: str   # from the card: when to ask this agent
    url: str           # from the card: where to send work


def discover() -> list[RemoteAgent]:
    """Read the card at each URL. A specialist that doesn't answer is skipped, not fatal."""
    urls = os.environ.get("SPECIALIST_URLS", DEFAULT_URLS).split(",")
    agents = []
    for base_url in urls:
        try:
            card = httpx.get(base_url.rstrip("/") + CARD_PATH, timeout=CARD_TIMEOUT_SECONDS).raise_for_status().json()
            agents.append(RemoteAgent(name=card["name"], description=card["description"],
                                      url=card["supportedInterfaces"][0]["url"]))
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            print(f"⚠️ no specialist at {base_url}: {type(e).__name__}; continuing without it", flush=True)
    return agents


def send_message(agent: RemoteAgent, text: str) -> Task:
    """A2A SendMessage: one question in, one Task back (finished, since our servers answer when done)."""
    request = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "SendMessage",
        "params": {"message": {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": text}]}},
    }
    reply = httpx.post(agent.url, json=request, timeout=TASK_TIMEOUT_SECONDS).raise_for_status().json()
    if "error" in reply:
        raise RuntimeError(f"{agent.name} returned error {reply['error']['code']}: {reply['error']['message']}")
    return Task.model_validate(reply["result"]["task"])
