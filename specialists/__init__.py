"""Specialist agents: each answers one question from the lead, in one area, with only its own tools."""
from specialists.infra import INFRA
from specialists.network import NETWORK
from specialists.workload import WORKLOAD

# The lead picks a specialist by name (see the enum in specialists/ask.py).
SPECIALISTS = {"workload": WORKLOAD, "network": NETWORK, "infra": INFRA}
