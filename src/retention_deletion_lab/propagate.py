"""38.7 / 36.4 deletion workflow simulator.

Given the systems that hold a subject's records, the lineage, legal holds and
the workflow configuration, decide and "execute" the action per system,
including retries for unavailable systems, backup expiry, model artifacts and
suppression.  Everything is in memory; nothing touches a real system.
"""

from __future__ import annotations

from typing import Any

from .disposition import d, hold_covers
from .schema import DELETE_KINDS


def held(record: dict[str, Any], holds: list[dict[str, Any]], on: str) -> dict[str, Any] | None:
    return next((h for h in holds if hold_covers(h, record, d(on))), None)


def run_deletion(sc: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    wf = sc.get("deletion_workflow", {})
    systems = {s["id"]: s for s in sc["systems"]}
    include = set(wf.get("include_kinds", sorted(DELETE_KINDS)))
    retries = int(wf.get("retries", 0))
    unavailable = {u["system"]: int(u.get("failures", 1)) for u in event.get("unavailable", [])}
    subject = event["subject"]
    recs = [r for r in sc["records"] if r.get("subject") == subject and r.get("status", "present") == "present"]
    steps: list[dict[str, Any]] = []
    for sid in sorted({r["system"] for r in recs}, key=lambda s: (systems.get(s, {}).get("order", 50), s)):
        s = systems.get(sid, {})
        kind = s.get("kind")
        rec = next(r for r in recs if r["system"] == sid)
        h = held(rec, sc.get("holds", []), event["received"])
        if h:
            steps.append({"system": sid, "kind": kind, "action": "preserve (legal hold)", "status": "held", "ref": h["id"]})
            continue
        exc = next((e for e in sc.get("exceptions", []) if sid in e.get("systems", []) and e.get("applies_to_requests")), None)
        if exc:
            steps.append({"system": sid, "kind": kind, "action": "retain limited record (exception)", "status": "exception", "ref": exc["id"]})
            continue
        if kind == "backup":
            guard = bool(wf.get("restore_guard"))
            steps.append({"system": sid, "kind": kind, "action": "expire by cycle" + (" + restore guard" if guard else ""),
                          "status": "scheduled" if guard else "unguarded", "cycle_days": s.get("cycle_days")})
            continue
        if kind == "model_checkpoint" or kind == "training_set":
            approach = wf.get("model_approach")
            steps.append({"system": sid, "kind": kind, "action": approach or "none", "status": "documented" if approach else "untreated"})
            continue
        if kind not in include:
            steps.append({"system": sid, "kind": kind, "action": "not in workflow", "status": "residue"})
            continue
        fails = unavailable.get(sid, 0)
        attempts = min(fails, retries + 1) if fails else 0
        if fails > retries:
            steps.append({"system": sid, "kind": kind, "action": "delete", "status": "pending", "attempts": retries + 1})
        else:
            steps.append({"system": sid, "kind": kind, "action": "delete" + (" (vendor instruction)" if s.get("vendor") else ""),
                          "status": "confirmed", "attempts": attempts + 1})
    open_steps = [x for x in steps if x["status"] in ("pending", "residue", "unguarded", "untreated")]
    complete = not open_steps
    status = "complete" if (complete or not wf.get("confirm_before_complete")) else "in progress (exceptions surfaced)"
    suppressed = bool(wf.get("suppress_reingestion"))
    return {"event": event["id"], "subject": subject, "steps": steps, "status": status, "told_complete": status == "complete",
            "open": [x["system"] for x in open_steps], "suppressed": suppressed}
