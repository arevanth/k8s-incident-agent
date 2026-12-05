"""The A2A server for any specialist, written with FastAPI. Each specialist's server.py calls create_app().

Two endpoints:
  GET  /.well-known/agent-card.json   the Agent Card
  POST /                              JSON-RPC, methods:
                                        SendMessage  a question in -> runs the agent -> the finished Task
                                        GetTask      look up a Task by id
"""
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from agent import AgentConfig, run_agent
from specialists.db.db import create_db_engine
from specialists.db.task_repository import TaskRepository
from specialists.models.agent import AgentCard, AgentInterface, AgentSkill
from specialists.models.rpc import (INVALID_PARAMS, INVALID_REQUEST, METHOD_NOT_FOUND, PARSE_ERROR, TASK_NOT_FOUND,
                                    GetTaskParams, JsonRpcRequest, SendMessageParams)
from specialists.models.task import Task, TaskState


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


def create_app(name: str, config: AgentConfig, port: int, host: str = "127.0.0.1") -> FastAPI:
    app = FastAPI(title=f"{name}-specialist")
    card = build_agent_card(name=name, config=config, url=f"http://{host}:{port}/")
    tasks = TaskRepository(engine=create_db_engine(agent_name=name))

    @app.get("/.well-known/agent-card.json")
    def agent_card() -> dict:
        return card.to_json()

    @app.post("/")
    async def json_rpc(request: Request) -> JSONResponse:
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
            try:
                params = SendMessageParams.model_validate(rpc.params)
            except ValidationError as e:
                return rpc_error(rpc.id, INVALID_PARAMS, f"invalid params: {e.errors()[0]['msg']}")
            # The agent is ordinary blocking code: run it in a worker thread so the server stays responsive.
            task = await run_in_threadpool(send_message, tasks=tasks, config=config, params=params)
            return rpc_result(rpc.id, {"task": task.to_json()})

        if rpc.method == "GetTask":
            try:
                params = GetTaskParams.model_validate(rpc.params)
            except ValidationError:
                return rpc_error(rpc.id, INVALID_PARAMS, "params.id (the task id) is required")
            task = tasks.get(params.id)
            if task is None:
                return rpc_error(rpc.id, TASK_NOT_FOUND, f"no task with id {params.id}")
            return rpc_result(rpc.id, {"task": task.to_json()})

        return rpc_error(rpc.id, METHOD_NOT_FOUND, f"unknown method {rpc.method}; this agent supports SendMessage and GetTask")

    return app


def send_message(tasks: TaskRepository, config: AgentConfig, params: SendMessageParams) -> Task:
    """One A2A request = one Task = one run of the specialist."""
    task = tasks.create(message=params.message)           # state: submitted
    tasks.set_state(task_id=task.id, state=TaskState.WORKING)   # state: working
    question = "\n".join(part.text for part in params.message.parts)
    try:
        findings = run_agent(user_message=question, config=config)
        tasks.add_artifact(task_id=task.id, name="findings", text=findings or "No findings (the specialist hit a limit).")
        tasks.set_state(task_id=task.id, state=TaskState.COMPLETED)
    except Exception as e:  # the caller gets a failed task with the reason, not a crash
        tasks.add_artifact(task_id=task.id, name="error", text=f"investigation failed: {e}")
        tasks.set_state(task_id=task.id, state=TaskState.FAILED)
    return tasks.get(task.id)  # the stored task, with its final state and artifacts
