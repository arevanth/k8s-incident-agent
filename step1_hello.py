from claude import get_client, call_claude

from agent_config import AgentConfig, DEFAULT_CONFIG


def main(config: AgentConfig = DEFAULT_CONFIG):
    client = get_client()
    messages = [{"role": "user", "content": "In one sentence, what does CrashLoopBackOff mean in Kubernetes?"}]
    response = call_claude(client, config.model, config.max_tokens, config.system_prompt, messages)

    print(response.content)

    for block in response.content:
        if block.type == "text":
            print(block.text)


if __name__ == "__main__":
    main()
