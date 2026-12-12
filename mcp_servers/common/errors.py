"""Shared by the MCP servers: turn tool errors into errors the client can read."""
import functools

from mcp.server.mcpserver.exceptions import ToolError


def report_errors(function):
    """MCP hides the message of an ordinary exception from the client; a ToolError's message is sent.
    Turn our tools' errors into ToolErrors, so the caller (an agent, or the executor) sees the real reason,
    e.g. "invalid namespace name".
    functools.wraps keeps the name, docstring and signature, which the SDK builds the tool from."""

    @functools.wraps(function)
    def wrapper(**kwargs):
        try:
            return function(**kwargs)
        except Exception as e:
            raise ToolError(str(e)) from e

    return wrapper
