"""Tools that talk to other agents over A2A.

Unlike the k8s tools, ask_specialist is built per investigation from the specialists' Agent Cards
(build_ask_specialist), so it is not in ALL_TOOLS.
"""
from tools.a2a.ask_specialist import build_ask_specialist
from tools.a2a.client import RemoteAgent, discover, get_task, send_message, wait_for_task
