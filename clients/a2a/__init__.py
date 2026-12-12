"""Tools that talk to other agents over A2A.

ask_specialist is built per investigation from the specialists' Agent Cards (build_ask_specialist),
so the lead only sees specialists that are up.
"""
from clients.a2a.client import RemoteAgent, discover, get_task, send_message, wait_for_task
