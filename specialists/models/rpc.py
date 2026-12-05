"""JSON-RPC: the envelope every A2A request and response travels in, and its error codes."""
from typing import Any

from specialists.models.base import A2AModel
from specialists.models.task import Message


class JsonRpcRequest(A2AModel):
    jsonrpc: str = "2.0"
    id: str | int | None = None
    method: str
    params: dict[str, Any] = {}


class SendMessageConfiguration(A2AModel):
    # false: answer when the task is finished (the request stays open while the agent works).
    # true:  answer at once with the task id; the caller polls GetTask until it's finished.
    return_immediately: bool = False


class SendMessageParams(A2AModel):
    message: Message
    configuration: SendMessageConfiguration = SendMessageConfiguration()


class GetTaskParams(A2AModel):
    id: str


# Standard JSON-RPC error codes, plus the A2A one for an unknown task.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
TASK_NOT_FOUND = -32001
