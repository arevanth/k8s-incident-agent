from agent_config import AgentConfig, DEFAULT_CONFIG
from claude import get_client, call_claude
from tools.k8s.get_pods import GET_PODS_TOOL, get_pods


def main(config: AgentConfig = DEFAULT_CONFIG):
    client = get_client()
    messages = [{"role": "user", "content": "Are all the pods in the shop namespace healthy?"}]
    tools = [GET_PODS_TOOL]
    response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages, tools)

    print(f"---{response.stop_reason}---")
    print(response.content)
    messages.append({"role": "assistant", "content": response.content})

    for block in response.content:
        if block.type == "tool_use":
            print(f"Calling tool {block.name}")
            tool_result = get_pods(**block.input)
            print(tool_result)
            messages.append(
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": block.id, "content": tool_result}]})

    next_response = call_claude(client, model=config.model, max_tokens=config.max_tokens,
                                system_prompt=config.system_prompt, messages=messages, tools=tools)

    for block in next_response.content:
        if block.type == "text":
            print(block.text)


if __name__ == "__main__":
    main()
