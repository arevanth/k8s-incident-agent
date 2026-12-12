"""What defines one agent: its model, limits, system prompt and tools."""
from dataclasses import dataclass

from clients import Tool


@dataclass(frozen=True)
class AgentConfig:
    version: str               # shows up in Langfuse traces and eval run names
    model: str
    max_tokens: int
    max_turns: int
    system_prompt: str
    tools: tuple[Tool, ...]    # the only tools this agent can see or run
    # For agents other agents can call: when to use this agent. The caller reads it, not this agent.
    # (A2A calls this the agent's card.)
    description: str = ""
