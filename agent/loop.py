"""The agent loop, shared by every agent: call Claude, run the tools it asks for, repeat."""
from agent.config import AgentConfig
from budget import over_budget
from claude import call_claude, get_client
from tools import Tool
from tracing import langfuse, observe


@observe(name="tool", as_type="tool", capture_input=False)
def run_tool(tool_id: str, tool_name: str, params: dict, allowed_tools: tuple[Tool, ...]) -> dict:
    """Run one tool Claude asked for and wrap the output (or the error) as a tool_result block."""
    langfuse().update_current_span(name=tool_name, input=params)  # show e.g. "describe_pod" in the trace
    try:
        # Only this agent's own tools can be found, so a tool outside its list is refused.
        tool = next((t for t in allowed_tools if t.name == tool_name), None)
        if tool is None:
            return {"type": "tool_result", "tool_use_id": tool_id, "is_error": True,
                    "content": f"tool {tool_name} is not available to you"}
        tool_result = tool.function(**params)
        return {"type": "tool_result", "tool_use_id": tool_id, "content": tool_result}
    except Exception as e:
        return {"type": "tool_result", "tool_use_id": tool_id, "is_error": True, "content": f"tool failed: {e}"}


WRAP_UP = ("Stop investigating now: your {reason} is used up. The tools above were not run. "
           "Write your answer with the evidence you already have, and say what you could not check.")


@observe(name="agent", as_type="agent")
def run_agent(user_message: str, config: AgentConfig) -> str | None:
    """Run one agent until it stops asking for tools; return its final text."""
    langfuse().update_current_span(name=config.version)  # e.g. "lead-v1" or "network-specialist-v1"
    client = get_client()
    messages = [{"role": "user", "content": user_message}]
    tool_definitions = [t.definition for t in config.tools]  # what Claude sees
    response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages, tool_definitions)
    turn = 0

    while response.stop_reason == "tool_use" and turn < config.max_turns and not over_budget():
        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"[{config.version} turn {turn}] {block.name}({block.input})", flush=True)
                tool_results.append(run_tool(tool_id=block.id, tool_name=block.name, params=block.input,
                                             allowed_tools=config.tools))
        messages.append({"role": "user", "content": tool_results})
        response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages, tool_definitions)
        turn = turn + 1

    if response.stop_reason == "tool_use":
        # Out of turns or budget while Claude still wants tools. Every tool_use needs a tool_result,
        # so answer each with "not run", ask for the final answer, and forbid more tool calls.
        reason = "cost budget for this incident" if over_budget() else "turn limit"
        print(f"⚠️ {config.version} stopped early: {reason}; asking for its answer", flush=True)
        messages.append({"role": "assistant", "content": response.content})
        # All the tools that were not run
        not_run = [{"type": "tool_result", "tool_use_id": b.id, "is_error": True, "content": "not run"}
                   for b in response.content if b.type == "tool_use"]
        messages.append({"role": "user", "content": not_run + [{"type": "text", "text": WRAP_UP.format(reason=reason)}]})
        response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages,
                               tool_definitions, tool_choice={"type": "none"})

    if response.stop_reason == "max_tokens":
        print(f"⚠️ {config.version} stopped early: ran out of max_tokens", flush=True)

    return "\n".join(b.text for b in response.content if b.type == "text") or None
