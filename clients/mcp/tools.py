"""Turn the tools an MCP server offers into our Tool objects, so the agent loop can run them."""
from mcp.types import Tool as McpTool

from agent_core.agent import Tool
from clients.mcp.client import call_tool, list_tools


def build_mcp_tool(url: str, mcp_tool: McpTool) -> Tool:
    def call(**args) -> str:
        return call_tool(url=url, name=mcp_tool.name, arguments=args)

    definition = {
        "name": mcp_tool.name,
        "description": mcp_tool.description,
        "input_schema": mcp_tool.input_schema
    }

    return Tool(definition=definition, function=call)


def build_mcp_tools(url: str, names: tuple[str, ...]) -> tuple[Tool, ...]:
    offered = {mcp_tool.name: mcp_tool for mcp_tool in list_tools(url=url)}
    missing = [name for name in names if name not in offered]
    if missing:
        raise Exception(f"the MCP server at {url} doesn't offer {', '.join(missing)}")
    return tuple(build_mcp_tool(url=url, mcp_tool=offered[name]) for name in names)
