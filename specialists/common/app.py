"""The A2A server for any specialist, written with FastAPI. Each specialist's server.py calls create_app().

Two endpoints:
  GET  /.well-known/agent-card.json   the Agent Card
  POST /                              JSON-RPC (needs Authorization: Bearer $A2A_TOKEN), methods:
                                        SendMessage  a question in -> a Task. With returnImmediately the
                                                     Task comes back at once and the agent runs in the
                                                     background; otherwise it comes back finished.
                                        GetTask      look up a Task by id (how callers poll)
"""
import hmac
import os
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from agent_core.agent import AgentConfig, run_agent
from specialists.db.db import create_db_engine
from specialists.db.task_repository import TaskRepository
from specialists.models.agent import AgentCard, AgentInterface, AgentSkill
from specialists.models.rpc import (INVALID_PARAMS, INVALID_REQUEST, METHOD_NOT_FOUND, PARSE_ERROR, TASK_NOT_FOUND,
                                    GetTaskParams, JsonRpcRequest, SendMessageParams)
from specialists.models.task import Message, Task, TaskState

MAX_PARALLEL_TASKS = 4  # background investigations at once; more requests wait in a queue


def build_agent_card(name: str, config: AgentConfig, url: str) -> AgentCard:
    """The A2A version of config.description: what callers read to decide whether to ask this agent."""
    return AgentCard(
        name=f"{name}-specialist",
        description=config.description,
        version=config.version,
        supported_interfaces=[AgentInterface(url=url)],
        skills=[AgentSkill(id=f"investigate-{name}", name=f"Investigate {name} problems",
                           description=config.description, tags=["kubernetes", "incident", name])],
    )


def rpc_result(request_id, result: dict) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": result})


def rpc_error(request_id, code: int, message: str) -> JSONResponse:
    # JSON-RPC reports errors in the body; the HTTP status stays 200.
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def is_authorized(request: Request, token: str) -> bool:
    """Is the caller's Authorization header Bearer <token>? compare_digest so timing doesn't leak it."""
    return hmac.compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {token}".encode())


def create_app(name: str, config: AgentConfig, port: int, host: str = "127.0.0.1") -> FastAPI:
    token = os.environ.get("A2A_TOKEN")
    if not token:
        raise RuntimeError("A2A_TOKEN is not set: refusing to start without auth")
    app = FastAPI(title=f"{name}-specialist")
    card = build_agent_card(name=name, config=config, url=f"http://{host}:{port}/")
    tasks = TaskRepository(engine=create_db_engine(agent_name=name))
    failed = tasks.fail_unfinished(reason="the server restarted while this task was running")
    if failed:
        print(f"⚠️ {name}: marked {failed} unfinished task(s) from before the restart as failed", flush=True)
    workers = ThreadPoolExecutor(max_workers=MAX_PARALLEL_TASKS, thread_name_prefix=f"{name}-task")

    # Public, as A2A intends: callers read the card to discover the agent before they authenticate.
    @app.get("/.well-known/agent-card.json")
    def agent_card() -> dict:
        return card.to_json()

    @app.post("/")
    async def json_rpc(request: Request) -> JSONResponse:
        if not is_authorized(request=request, token=token):
            return JSONResponse({"detail": "missing or invalid bearer token"}, status_code=401,
                                headers={"WWW-Authenticate": "Bearer"})
        # Read the envelope by hand (not as a typed parameter) so that bad input gets a JSON-RPC
        # error in the body, as the spec requires, instead of FastAPI's HTTP 422.
        try:
            body = await request.json()
        except ValueError:
            return rpc_error(None, PARSE_ERROR, "body is not valid JSON")
        try:
            rpc = JsonRpcRequest.model_validate(body)
        except ValidationError:
            return rpc_error(body.get("id") if isinstance(body, dict) else None, INVALID_REQUEST,
                             "not a JSON-RPC request: needs jsonrpc, id, method, params")

        if rpc.method == "SendMessage":
            return await receive_message(tasks, workers, config, rpc.id, rpc.params)

        if rpc.method == "GetTask":
            return await get_task(tasks, rpc.id, rpc.params)

        return rpc_error(rpc.id, METHOD_NOT_FOUND, f"unknown method {rpc.method}; this agent supports "
                                                   "SendMessage and GetTask")

    return app


async def receive_message(tasks: TaskRepository, workers: ThreadPoolExecutor, config: AgentConfig, request_id: str,
                          params: dict[str, Any]):
    try:
        params = SendMessageParams.model_validate(params)
    except ValidationError as e:
        return rpc_error(request_id, INVALID_PARAMS, f"invalid params: {e.errors()[0]['msg']}")
    task = await run_in_threadpool(tasks.create, message=params.message)  # state: submitted
    if params.configuration.return_immediately:
        # Reply now with the task id; the agent runs on a background worker.
        future = workers.submit(run_task, tasks=tasks, config=config, task_id=task.id, message=params.message)
        future.add_done_callback(log_crash)
        return rpc_result(request_id, {"task": task.to_json()})
    # Reply when finished. The agent is blocking code, so it runs on a thread, not the event loop.
    task = await run_in_threadpool(run_task, tasks=tasks, config=config, task_id=task.id, message=params.message)
    return rpc_result(request_id, {"task": task.to_json()})


async def get_task(tasks: TaskRepository, request_id: str, params: dict[str, Any]):
    try:
        params = GetTaskParams.model_validate(params)
    except ValidationError:
        return rpc_error(request_id, INVALID_PARAMS, "params.id (the task id) is required")
    task = await run_in_threadpool(tasks.get, params.id)
    if task is None:
        return rpc_error(request_id, TASK_NOT_FOUND, f"no task with id {params.id}")
    return rpc_result(request_id, {"task": task.to_json()})


def run_task(tasks: TaskRepository, config: AgentConfig, task_id: str, message: Message) -> Task:
    """Run the specialist on an already-created task: working -> completed (findings) or failed (error)."""
    tasks.set_state(task_id=task_id, state=TaskState.WORKING)  # state: working
    question = "\n".join(part.text for part in message.parts)
    metadata = message.metadata or {}
    try:
        findings = run_agent(user_message=question, config=config, langfuse_trace_id=metadata.get("traceId"),
                             langfuse_parent_observation_id=metadata.get("parentSpanId"))
        tasks.add_artifact(task_id=task_id, name="findings",
                           text=findings or "No findings (the specialist hit a limit).")
        tasks.set_state(task_id=task_id, state=TaskState.COMPLETED)
    except Exception as e:  # the caller gets a failed task with the reason, not a crash
        tasks.add_artifact(task_id=task_id, name="error", text=f"investigation failed: {e}")
        tasks.set_state(task_id=task_id, state=TaskState.FAILED)
    return tasks.get(task_id)  # the stored task, with its final state and artifacts


def log_crash(future: Future) -> None:
    """A background task that crashed outside run_task's own error handling (e.g. the database went away).
    Without this, the thread pool would swallow the exception silently."""
    if future.exception() is not None:
        print(f"⚠️ background task crashed: {future.exception()!r}", flush=True)
