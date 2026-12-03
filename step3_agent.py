import sys

from agent_config import AgentConfig, DEFAULT_CONFIG
from claude import get_client, call_claude
from tools import TOOL_FUNCTIONS, TOOLS


def main(question: str, config: AgentConfig = DEFAULT_CONFIG):
    client = get_client()
    messages = [{"role": "user", "content": question}]
    response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages, TOOLS)
    turn = 0

    while response.stop_reason == 'tool_use' and turn < config.max_turns:
        messages.append({"role": "assistant", "content": response.content})
        tool_content = []
        for block in response.content:
            if block.type == 'tool_use':
                try:
                    print(f"[turn {turn}] Running {block.name}({block.input})")
                    tool_result = TOOL_FUNCTIONS[block.name](**block.input)
                    tool_content.append({"type": "tool_result", "tool_use_id": block.id, "content": tool_result})
                except KeyError as e:
                    tool_content.append(
                        {"type": "tool_result", "tool_use_id": block.id, "is_error": True, "content": "unknown tool"})
                except Exception as e:
                    tool_content.append(
                        {"type": "tool_result", "tool_use_id": block.id, "is_error": True,
                         "content": f"tool failed: {e}"})
        messages.append({"role": "user", "content": tool_content})
        response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages, TOOLS)
        turn = turn + 1

    if response.stop_reason == "tool_use":
        print("⚠️ stopped early: hit max_turns")
    elif response.stop_reason == "max_tokens":
        print("⚠️ stopped early: ran out of max_tokens")

    for block in response.content:
        if block.type == 'text':
            print(block.text)


if __name__ == "__main__":
    question = sys.argv[1]
    main(question)
