"""A cost budget for one incident, shared by every agent working on it (the lead and its specialists).

    with incident_budget(limit_usd=2.00) as b:
        run_agent(...)          # every Claude call inside adds its cost to b
    print(b.spent_usd)

It's a soft limit: once it's used up, each agent stops calling tools and writes its answer with what it
has. That last call still costs a little, so the total can go slightly over.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class Budget:
    limit_usd: float
    spent_usd: float = 0.0


# The budget of the incident being investigated right now (None = no budget, e.g. a one-off script).
# A ContextVar instead of a global, so two incidents in different threads each see their own.
_current: ContextVar[Budget | None] = ContextVar("incident_budget", default=None)


@contextmanager
def incident_budget(limit_usd: float):
    budget = Budget(limit_usd=limit_usd)
    token = _current.set(budget)
    try:
        yield budget
    finally:
        _current.reset(token)


def charge(cost_usd: float) -> None:
    """Add one Claude call's cost to the current incident's budget."""
    budget = _current.get()
    if budget is not None:
        budget.spent_usd += cost_usd


def over_budget() -> bool:
    budget = _current.get()
    return budget is not None and budget.spent_usd >= budget.limit_usd
