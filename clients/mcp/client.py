"""The MCP client: ask an MCP server which tools it has, and run them.

The counterpart of clients/a2a/client.py. A2A: discover agents, send them tasks.
MCP: discover tools (tools/list), call them (tools/call).

The SDK's client is async; our agent loop is not. So each function opens a short session inside
asyncio.run(): connect, handshake (initialize), one request, close. On localhost that costs a few
milliseconds, and nothing has to stay open between calls.
"""
import asyncio
import os

from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.types import Tool as McpTool

# Where the k8s tool server is. Override with K8S_MCP_URL="http://host:port/mcp".
DEFAULT_URL = "http://127.0.0.1:9201/mcp"
REMEDIATION_DEFAULT_URL = "http://127.0.0.1:9202/mcp"
CALL_TIMEOUT_SECONDS = 60  # one kubectl command; describe/logs can take a few seconds


def investigation_mcp_tools_server_url() -> str:
    return os.environ.get("K8S_MCP_URL", DEFAULT_URL)


def remediation_mcp_tools_server_url() -> str:
    return os.environ.get("REMEDIATION_MCP_URL", REMEDIATION_DEFAULT_URL)


def token_for(url: str) -> str:
    """The bearer token for this server, from .env. Each MCP server has its own."""
    env_var = "REMEDIATION_MCP_TOKEN" if url == remediation_mcp_tools_server_url() else "K8S_MCP_TOKEN"
    token = os.environ.get(env_var)
    if not token:
        raise RuntimeError(f"{env_var} is not set")
    return token


def http_client(url: str):
    """An HTTP client that sends Authorization: Bearer <token> on every request to this server.
    We pass it to the MCP transport, which leaves closing it to us (hence the async with)."""
    return create_mcp_http_client(headers={"Authorization": f"Bearer {token_for(url=url)}"})


def list_tools(url: str) -> list[McpTool]:
    """tools/list: every tool the server offers, with name, description and input_schema.
    (Paging via next_cursor is ignored: a server with a handful of tools sends them in one page.)"""

    async def run() -> list[McpTool]:
        async with http_client(url=url) as http, Client(streamable_http_client(url, http_client=http)) as client:
            result = await client.list_tools()
            return result.tools

    return asyncio.run(run())


def call_tool(url: str, name: str, arguments: dict) -> str:
    """tools/call: run one tool and return its text. A tool error is raised, so run_tool
    reports it to Claude as a failed tool call, the same as a local tool that raises."""

    async def run() -> str:
        async with (http_client(url=url) as http,
                    Client(streamable_http_client(url, http_client=http),
                           read_timeout_seconds=CALL_TIMEOUT_SECONDS) as client):
            result = await client.call_tool(name, arguments)
            text = "\n".join(part.text for part in result.content if part.type == "text")
            if result.is_error:
                raise Exception(text or f"{name} failed")
            return text

    return asyncio.run(run())
