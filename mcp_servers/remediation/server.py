"""The remediation MCP server: actions that CHANGE the cluster (rollout undo, rollout restart), over MCP
(streamable HTTP). No agent is given these tools: only the executor calls them, after a human approves a
proposal. Every action defaults to dry_run=true. Each tool's name, description and input schema come from
its function: name, docstring, signature.

Run from the project root:  uv run python -m mcp_servers.remediation.server
URL: http://127.0.0.1:9202/mcp
"""

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

from mcp_servers.common.errors import report_errors
from mcp_servers.remediation.rollout_restart import rollout_restart
from mcp_servers.remediation.rollout_undo import rollout_undo

mcp = MCPServer("remediation")

for function in (rollout_restart, rollout_undo):
    mcp.add_tool(report_errors(function),
                 annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False))

if __name__ == "__main__":
    # Stateless: no session kept between requests, so a server restart doesn't break connected clients
    mcp.run(transport="streamable-http", host="127.0.0.1", port=9202, stateless_http=True)
