"""The infra specialist as an A2A server.

Run from the project root:  uv run python -m specialists.agents.infra.server
  Agent Card:  http://127.0.0.1:9103/.well-known/agent-card.json
  API docs:    http://127.0.0.1:9103/docs
"""
import uvicorn

from specialists.common.app import create_app
from specialists.agents.infra.agent import INFRA

PORT = 9103

app = create_app(name="infra", config=INFRA, port=PORT)

if __name__ == "__main__":
    print(f"infra specialist on http://127.0.0.1:{PORT}  (card: /.well-known/agent-card.json)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
