import functools

import anthropic

from budget import charge
from tracing import langfuse, observe

# $ per 1M tokens (input, output), for cost tracking. Update if prices change.
PRICES = {"claude-opus-5-5": (4.00, 20.00)}
CACHE_READ = 0.05    # reading cached input costs 5% of the input price on Opus 5.5
CACHE_WRITE = 1.25   # writing input to the 5-minute cache costs 125% of the input price

MAX_RETRIES = 4         # retried with backoff: connection errors, 408, 409, 429, 5xx
TIMEOUT_SECONDS = 120   # per request; a 4096-token reply finishes well within this


@functools.cache
def get_client():
    return anthropic.Anthropic(max_retries=MAX_RETRIES, timeout=TIMEOUT_SECONDS)


@observe(name="claude", as_type="generation", capture_input=False, capture_output=False)
def call_claude(client, model: str, max_tokens: int, system_prompt: str, messages: list[dict],
                tools: list[dict] = None, tool_choice: dict = None):
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        cache_control={"type": "ephemeral"},  # cache everything up to the last message for the next turn
        system=system_prompt,
        messages=messages,
        tools=tools or anthropic.omit,              # omit = leave the field out when there are no tools
        tool_choice=tool_choice or anthropic.omit,  # {"type": "none"} = answer now, no more tool calls
    )

    # The three input counts don't overlap: input_tokens is only the uncached part.
    u = response.usage
    usage = {
        "input": u.input_tokens,
        "input_cache_read": u.cache_read_input_tokens or 0,
        "input_cache_creation": u.cache_creation_input_tokens or 0,
        "output": u.output_tokens,
    }
    cost = None
    if model in PRICES:
        in_price, out_price = PRICES[model]
        cost = {
            "input": usage["input"] * in_price / 1e6,
            "input_cache_read": usage["input_cache_read"] * in_price * CACHE_READ / 1e6,
            "input_cache_creation": usage["input_cache_creation"] * in_price * CACHE_WRITE / 1e6,
            "output": usage["output"] * out_price / 1e6,
        }
        charge(sum(cost.values()))  # count it against this incident's budget

    # Record this call in Langfuse: what was sent, what came back, tokens and cost.
    langfuse().update_current_generation(
        model=model,
        input={"system": system_prompt, "messages": messages},
        output=response.content,
        usage_details=usage,
        cost_details=cost,
        metadata={"stop_reason": response.stop_reason},
    )
    return response
