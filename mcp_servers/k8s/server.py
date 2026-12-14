"""The k8s MCP server: serves the read-only kubectl tools in mcp_servers/k8s over MCP (streamable HTTP).
Each tool's name, description and input schema come from its function: name, docstring, signature.

Run from the project root:  uv run python -m mcp_servers.k8s.server
URL: http://127.0.0.1:9201/mcp
"""

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

from mcp_servers.common.auth import StaticTokenVerifier, auth_settings
from mcp_servers.common.errors import report_errors
from mcp_servers.k8s.describe_node import describe_node
from mcp_servers.k8s.describe_pod import describe_pod
from mcp_servers.k8s.get_endpoints import get_endpoints
from mcp_servers.k8s.get_events import get_events
from mcp_servers.k8s.get_logs import get_logs
from mcp_servers.k8s.get_network_policies import get_network_policies
from mcp_servers.k8s.get_nodes import get_nodes
from mcp_servers.k8s.get_pods import get_pods
from mcp_servers.k8s.get_services import get_services

# Every request needs Authorization: Bearer $K8S_MCP_TOKEN; without it the server answers 401.
mcp = MCPServer("k8s", token_verifier=StaticTokenVerifier(env_var="K8S_MCP_TOKEN", client_id="k8s-mcp-client"),
                auth=auth_settings())

for function in (get_pods, get_events, describe_pod, get_logs, get_services, get_endpoints, get_network_policies,
                 get_nodes, describe_node):
    mcp.add_tool(report_errors(function), annotations=ToolAnnotations(read_only_hint=True))

if __name__ == "__main__":
    # Stateless: no session kept between requests, so a server restart doesn't break connected clients
    mcp.run(transport="streamable-http", host="127.0.0.1", port=9201, stateless_http=True)
