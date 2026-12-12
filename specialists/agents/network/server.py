"""The network specialist as an A2A server.

Run from the project root:  uv run python -m specialists.agents.network.server
  Agent Card:  http://127.0.0.1:9102/.well-known/agent-card.json
  API docs:    http://127.0.0.1:9102/docs
"""
from dataclasses import replace

import uvicorn

from specialists.agents.network.agent import NETWORK, NETWORK_TOOLS
from specialists.common.app import create_app
from clients.mcp.client import investigation_mcp_tools_server_url
from clients.mcp.tools import build_mcp_tools

PORT = 9102

config = replace(NETWORK, tools=build_mcp_tools(url=investigation_mcp_tools_server_url(), names=NETWORK_TOOLS))
app = create_app(name="network", config=config, port=PORT)

if __name__ == "__main__":
    print(f"network specialist on http://127.0.0.1:{PORT}  (card: /.well-known/agent-card.json)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
