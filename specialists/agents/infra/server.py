"""The infra specialist as an A2A server.

Run from the project root:  uv run python -m specialists.agents.infra.server
  Agent Card:  http://127.0.0.1:9103/.well-known/agent-card.json
  API docs:    http://127.0.0.1:9103/docs
"""
from dataclasses import replace

import uvicorn

from specialists.agents.infra.agent import INFRA, INFRA_TOOLS
from specialists.common.app import create_app
from clients.mcp.client import investigation_mcp_tools_server_url
from clients.mcp.tools import build_mcp_tools

PORT = 9103

config = replace(INFRA, tools=build_mcp_tools(url=investigation_mcp_tools_server_url(), names=INFRA_TOOLS))
app = create_app(name="infra", config=config, port=PORT)

if __name__ == "__main__":
    print(f"infra specialist on http://127.0.0.1:{PORT}  (card: /.well-known/agent-card.json)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
