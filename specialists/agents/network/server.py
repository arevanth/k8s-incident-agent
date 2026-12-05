"""The network specialist as an A2A server.

Run from the project root:  uv run python -m specialists.agents.network.server
  Agent Card:  http://127.0.0.1:9102/.well-known/agent-card.json
  API docs:    http://127.0.0.1:9102/docs
"""
import uvicorn

from specialists.common.app import create_app
from specialists.agents.network.agent import NETWORK

PORT = 9102

app = create_app(name="network", config=NETWORK, port=PORT)

if __name__ == "__main__":
    print(f"network specialist on http://127.0.0.1:{PORT}  (card: /.well-known/agent-card.json)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
