"""Messages, Tasks and Artifacts: the work itself."""
from enum import Enum
from typing import Any

from pydantic import Field

from specialists.models.base import A2AModel


class Part(A2AModel):
    text: str


class Role(str, Enum):
    USER = "ROLE_USER"  # the caller (here: the lead)
    AGENT = "ROLE_AGENT"  # this agent


class Message(A2AModel):
    message_id: str
    role: Role
    parts: list[Part] = Field(min_length=1)
    context_id: str | None = None
    task_id: str | None = None
    metadata: dict[str, Any] | None = None


class TaskState(str, Enum):
    SUBMITTED = "TASK_STATE_SUBMITTED"
    WORKING = "TASK_STATE_WORKING"
    COMPLETED = "TASK_STATE_COMPLETED"
    FAILED = "TASK_STATE_FAILED"


class TaskStatus(A2AModel):
    state: TaskState
    timestamp: str


class Artifact(A2AModel):
    artifact_id: str
    name: str
    parts: list[Part]


class Task(A2AModel):
    id: str
    context_id: str
    status: TaskStatus
    artifacts: list[Artifact] = []
    history: list[Message] = []
