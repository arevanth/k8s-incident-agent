import functools

import anthropic

from tracing import langfuse, observe

# $ per 1M tokens (input, output), for cost tracking in Langfuse. Update if prices change.
PRICES = {"claude-opus-5-5": (4.00, 20.00)}


@functools.cache
def get_client():
    return anthropic.Anthropic()


@observe(name="claude", as_type="generation", capture_input=False, capture_output=False)
def call_claude(client, model: str, max_tokens: int, system_prompt: str, messages: list[dict],
                tools: list[dict] = None):
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        cache_control={"type": "ephemeral"},
        system=system_prompt,
        messages=messages,
        tools=tools or anthropic.omit,  # omit = leave the field out when there are no tools
    )

    # Record this call in Langfuse: what was sent, what came back, tokens and cost.
    usage = {"input": response.usage.input_tokens, "output": response.usage.output_tokens}
    cost = None
    if model in PRICES:
        in_price, out_price = PRICES[model]
        cost = {"input": usage["input"] * in_price / 1e6, "output": usage["output"] * out_price / 1e6}
    langfuse().update_current_generation(
        model=model,
        input={"system": system_prompt, "messages": messages},
        output=response.content,
        usage_details=usage,
        cost_details=cost,
        metadata={"stop_reason": response.stop_reason},
    )
    return response
