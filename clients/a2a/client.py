"""The A2A client: find specialists by their Agent Cards, and send them questions.

The lead knows only URLs. Everything else (name, what it's good at, where to send work) comes
from each specialist's card, so specialists can move, change or be added without touching the lead.
"""
import os
import time
import uuid
from dataclasses import dataclass

import httpx

from specialists.models.task import Task, TaskState
from agent_core.tracing import langfuse

# Where to look for specialists. Override with SPECIALIST_URLS="http://host1:9101,http://host2:9102".
DEFAULT_URLS = "http://127.0.0.1:9101,http://127.0.0.1:9102,http://127.0.0.1:9103"
CARD_PATH = "/.well-known/agent-card.json"
CARD_TIMEOUT_SECONDS = 3  # a card is tiny; a slow answer means the server is unwell
REQUEST_TIMEOUT_SECONDS = 10  # each request is quick now: no request waits for the investigation
POLL_SECONDS = 5             # how often to ask "done yet?"
TASK_TIMEOUT_SECONDS = 600   # give up on a task after this long; an investigation can take minutes
FINISHED = {TaskState.COMPLETED, TaskState.FAILED}


@dataclass(frozen=True)
class RemoteAgent:
    name: str  # from the card, e.g. "network-specialist"
    description: str  # from the card: when to ask this agent
    url: str  # from the card: where to send work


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


def call(agent: RemoteAgent, method: str, params: dict) -> dict:
    """One JSON-RPC call to a specialist. Returns the result, or raises with the specialist's error."""
    request = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method, "params": params}
    headers = {"Authorization": f"Bearer {os.environ['A2A_TOKEN']}"}  # the specialists answer 401 without it
    reply = httpx.post(agent.url, json=request, headers=headers,
                       timeout=REQUEST_TIMEOUT_SECONDS).raise_for_status().json()
    if "error" in reply:
        raise RuntimeError(f"{agent.name} returned error {reply['error']['code']}: {reply['error']['message']}")
    return reply["result"]


def send_message(agent: RemoteAgent, text: str) -> Task:
    """A2A SendMessage with returnImmediately: the specialist replies at once with the new task (not finished)."""
    trace_id = langfuse().get_current_trace_id()
    parent_span_id = langfuse().get_current_observation_id()
    message = {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": text}],
               "metadata": {"traceId": trace_id, "parentSpanId": parent_span_id}}
    result = call(agent=agent, method="SendMessage",
                  params={"message": message, "configuration": {"returnImmediately": True}})
    return Task.model_validate(result["task"])


def get_task(agent: RemoteAgent, task_id: str) -> Task:
    """A2A GetTask: the task's current state, and its artifacts once it has any."""
    return Task.model_validate(call(agent=agent, method="GetTask", params={"id": task_id})["task"])


def wait_for_task(agent: RemoteAgent, task: Task) -> Task:
    """Poll GetTask until the task is completed or failed. A failed poll (network blip, specialist
    restarting) is retried on the next round; only the overall timeout gives up."""
    deadline = time.monotonic() + TASK_TIMEOUT_SECONDS
    state = task.status.state
    while task.status.state not in FINISHED:
        if time.monotonic() > deadline:
            raise TimeoutError(f"{agent.name} task {task.id} still {task.status.state.value} "
                               f"after {TASK_TIMEOUT_SECONDS}s")
        time.sleep(POLL_SECONDS)
        try:
            task = get_task(agent=agent, task_id=task.id)
        except httpx.HTTPError as e:
            print(f"⚠️ polling {agent.name} failed ({type(e).__name__}); retrying in {POLL_SECONDS}s", flush=True)
            continue
        if task.status.state != state:  # print each state change, e.g. SUBMITTED -> WORKING
            state = task.status.state
            print(f"[{agent.name}] task {task.id[:8]} is {state.value}", flush=True)
    return task
