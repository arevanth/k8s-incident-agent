"""propose_fix: the tool the lead uses to suggest a fix. It changes nothing in the cluster.

It saves the proposal to proposals/<id>.json with status "pending". A human reviews it later
(approve.py), and only then does code run the action on the remediation MCP server.

The actions come from the remediation server's tools/list, like ask_specialist's specialists come
from the Agent Cards: the lead sees each action's name and description, so it can choose one,
but it never gets the actions as tools, so it can't run them.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from mcp.types import Tool as McpTool

from agent_core.agent import Tool

PROPOSALS_DIR = Path(__file__).resolve().parent.parent.parent / "proposals"


def build_propose_fix(actions: list[McpTool]) -> Tool:
    # One line per action, straight from its docstring, e.g. "- rollout_undo: Roll a deployment back ..."
    menu = "\n".join(f"- {action.name}: {action.description}" for action in actions)

    definition = {
        "name": "propose_fix",
        "description": (
            "Propose ONE fix for a human to review. This does NOT change the cluster: it records the "
            "proposal, and a human decides later whether to apply it.\n"
            "Call it only after the root cause is confirmed with evidence, and only if one of these "
            f"actions fixes that root cause:\n{menu}\n"
            "If none of them fixes it, don't call this tool; say in the report what a human must do."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [action.name for action in actions],
                    "description": "The action to apply.",
                },
                "namespace": {"type": "string", "description": "Namespace of the deployment, e.g. 'shop'."},
                "deployment": {"type": "string", "description": "The deployment to fix, e.g. 'backend'."},
                "reason": {
                    "type": "string",
                    "description": "Why this action fixes the root cause, e.g. 'The latest rollout lowered "
                                   "the memory limit to 64Mi and the pods are OOMKilled; rolling back "
                                   "restores the previous limit.'",
                },
                "evidence": {
                    "type": "string",
                    "description": "The tool output that proves the root cause, quoted, e.g. 'describe_pod "
                                   "backend-7f9: Last State Terminated, Reason OOMKilled, limits memory 64Mi'.",
                },
                "risk": {
                    "type": "string",
                    "description": "What could go wrong if this is applied, e.g. 'Reverts every change in "
                                   "the latest revision, not only the memory limit.'",
                },
            },
            "required": ["action", "namespace", "deployment", "reason", "evidence", "risk"],
        },
    }

    def propose_fix(action: str, namespace: str, deployment: str, reason: str, evidence: str, risk: str) -> str:
        """Save the proposal as pending and tell the lead it was NOT applied."""
        now = datetime.now(timezone.utc)
        proposal_id = f"{now:%Y%m%d-%H%M%S}-{deployment}"
        proposal = {
            "id": proposal_id,
            "status": "pending",
            "created_at": now.isoformat(timespec="seconds"),
            "action": action,
            "namespace": namespace,
            "deployment": deployment,
            "reason": reason,
            "evidence": evidence,
            "risk": risk,
        }
        PROPOSALS_DIR.mkdir(exist_ok=True)
        # "x": fail rather than overwrite, if two proposals ever get the same id
        with open(PROPOSALS_DIR / f"{proposal_id}.json", "x") as file:
            json.dump(proposal, file, indent=2)
        print(f"[lead] proposed {action} on deployment/{deployment} in {namespace}: {proposal_id}", flush=True)
        return (
            f"Proposal {proposal_id} recorded: {action} on deployment/{deployment} in {namespace}. "
            "It has NOT been applied. A human will review it. "
            "In the report, say the fix is proposed (with this id), not that it was done."
        )

    return Tool(definition=definition, function=propose_fix)
