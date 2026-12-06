"""Tool: what an agent's loop runs. Its definition (what Claude sees) paired with its function (what runs).
The k8s tools come from the MCP server (tools/mcp), ask_specialist from tools/a2a."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Tool:
    definition: dict  # sent to Claude: name, description, input_schema
    function: Callable  # run by our code when Claude asks for this tool

    @property
    def name(self) -> str:
        return self.definition["name"]
