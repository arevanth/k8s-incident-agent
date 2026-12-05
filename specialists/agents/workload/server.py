"""The workload specialist as an A2A server.

Run from the project root:  uv run python -m specialists.agents.workload.server
  Agent Card:  http://127.0.0.1:9101/.well-known/agent-card.json
  API docs:    http://127.0.0.1:9101/docs
"""
import uvicorn

from specialists.common.app import create_app
from specialists.agents.workload.agent import WORKLOAD

PORT = 9101

app = create_app(name="workload", config=WORKLOAD, port=PORT)

if __name__ == "__main__":
    print(f"workload specialist on http://127.0.0.1:{PORT}  (card: /.well-known/agent-card.json)", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
