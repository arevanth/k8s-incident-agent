"""The connection to this agent's own MySQL database.

Each agent has its own database (<name>_agent) and its own user (<name>), which can't see the
other agents' data. The password comes from the environment (<NAME>_DB_PASSWORD), set in db/.env.
"""
import os

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL

DB_HOST = os.environ.get("AGENTS_DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("AGENTS_DB_PORT", "3306"))


def create_db_engine(agent_name: str) -> Engine:
    password_var = f"{agent_name.upper()}_DB_PASSWORD"
    password = os.environ.get(password_var)
    if not password:
        raise RuntimeError(f"{password_var} is not set. Start the server with:  "
                           f"uv run --env-file db/.env python -m specialists.agents.{agent_name}.server")
    url = URL.create("mysql+pymysql", username=agent_name, password=password,
                     host=DB_HOST, port=DB_PORT, database=f"{agent_name}_agent")
    # pool_pre_ping: check a pooled connection still works before using it (MySQL drops idle ones).
    return create_engine(url, pool_pre_ping=True)
