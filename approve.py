"""Review a fix the lead proposed: show it, dry-run it, and apply it only if a human types y.

Run from the project root:
  uv run python approve.py            # list the pending proposals
  uv run python approve.py <id>       # review one

No model is involved here. The lead can only write proposals (propose_fix); this script, run by a
person, is the only thing that calls the remediation MCP server, and it runs exactly what the file
says. The proposal file doubles as the audit record: who approved it, when, what kubectl said, and
whether the fix was verified (verify.py).

  pending → rejected                  the human said no
  pending → approved → applied        the human said yes, and the action worked (then verified: true/false)
  pending → approved → failed         the human said yes, and the action errored
"""
import getpass
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from clients.mcp.client import call_tool, remediation_mcp_tools_server_url
from lead.tools.propose_fix import PROPOSALS_DIR
from verify import verify


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save(path: Path, proposal: dict) -> None:
    path.write_text(json.dumps(proposal, indent=2))


def run_action(proposal: dict, dry_run: bool) -> str:
    """Call the proposed action on the remediation server, with the arguments from the file only."""
    return call_tool(
        url=remediation_mcp_tools_server_url(),
        name=proposal["action"],
        arguments={"namespace": proposal["namespace"], "deployment": proposal["deployment"], "dry_run": dry_run},
    )


def pending_proposals() -> list[dict]:
    """Every proposal no human has reviewed yet, oldest first."""
    proposals = [json.loads(path.read_text()) for path in sorted(PROPOSALS_DIR.glob("*.json"))]
    return [proposal for proposal in proposals if proposal["status"] == "pending"]


def list_pending() -> None:
    pending = pending_proposals()
    if not pending:
        print("no pending proposals")
    for proposal in pending:
        print(f"{proposal['id']}  {proposal['action']} deployment/{proposal['deployment']} in {proposal['namespace']}")


def review(proposal_id: str) -> None:
    path = PROPOSALS_DIR / f"{proposal_id}.json"
    # The id is used in a path, so it must be a plain file name, not e.g. "../something"
    if path.parent != PROPOSALS_DIR or not path.exists():
        print(f"no proposal {proposal_id!r}")
        return
    proposal = json.loads(path.read_text())

    # Only a pending proposal can be applied: a second rollout_undo would put the broken version back
    if proposal["status"] != "pending":
        print(f"proposal {proposal_id} is {proposal['status']}, not pending; nothing to do")
        return

    print(f"Proposal {proposal['id']} (created {proposal['created_at']})")
    print(f"  action:    {proposal['action']} deployment/{proposal['deployment']} in {proposal['namespace']}")
    print(f"  reason:    {proposal['reason']}")
    print(f"  evidence:  {proposal['evidence']}")
    print(f"  risk:      {proposal['risk']}")

    print("\nDry run:")
    try:
        print(f"  {run_action(proposal=proposal, dry_run=True)}")
    except Exception as e:
        # Stays pending: the human can retry once the cause (e.g. the server is down) is fixed
        print(f"  dry run failed, nothing applied: {e}")
        return

    if input("\nApply it? [y/N]: ").strip().lower() != "y":
        proposal.update(status="rejected", reviewed_by=getpass.getuser(), reviewed_at=now())
        save(path=path, proposal=proposal)
        print("Rejected. Nothing was changed.")
        return

    # Record the approval before running, so the file shows it even if the run crashes halfway
    proposal.update(status="approved", reviewed_by=getpass.getuser(), reviewed_at=now())
    save(path=path, proposal=proposal)

    try:
        result = run_action(proposal=proposal, dry_run=False)
        proposal.update(status="applied", result=result, finished_at=now())
        print(f"Applied: {result}")
    except Exception as e:
        proposal.update(status="failed", result=str(e), finished_at=now())
        print(f"Failed: {e}")
    save(path=path, proposal=proposal)
    if proposal["status"] != "applied":
        return

    # Applied is not fixed: check that the deployment is healthy and stays healthy
    print("\nVerifying ...", flush=True)
    try:
        verified, details = verify(namespace=proposal["namespace"], deployment=proposal["deployment"])
    except Exception as e:
        verified, details = False, f"could not verify: {e}"
    proposal.update(verified=verified, verification=details, verified_at=now())
    save(path=path, proposal=proposal)
    print(f"{'Verified' if verified else 'NOT verified'}: {details}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        review(proposal_id=sys.argv[1])
    else:
        list_pending()
