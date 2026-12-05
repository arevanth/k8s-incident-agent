"""The Agent Card: who an agent is, where to reach it, and what it's good at."""
from specialists.models.base import A2AModel


class AgentInterface(A2AModel):
    url: str
    protocol_binding: str = "JSONRPC"
    protocol_version: str = "1.0"


class AgentCapabilities(A2AModel):
    streaming: bool = False


class AgentSkill(A2AModel):
    id: str
    name: str
    description: str
    tags: list[str] = []


class AgentCard(A2AModel):
    name: str
    description: str
    version: str
    supported_interfaces: list[AgentInterface]
    capabilities: AgentCapabilities = AgentCapabilities()
    default_input_modes: list[str] = ["text/plain"]
    default_output_modes: list[str] = ["text/plain"]
    skills: list[AgentSkill]
