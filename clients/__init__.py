"""Tool: what an agent's loop runs. Its definition (what Claude sees) paired with its function (what runs).
The k8s tools come from the MCP server (clients/mcp); the lead's own tools (ask_specialist, propose_fix) from lead/tools."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Tool:
    definition: dict  # sent to Claude: name, description, input_schema
    function: Callable  # run by our code when Claude asks for this tool

    @property
    def name(self) -> str:
        return self.definition["name"]
