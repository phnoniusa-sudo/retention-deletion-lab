"""36.2 / 36.4: turn the schedule into decisions per record as of a date."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .common import LabError


def d(value: str | None) -> date | None:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError as exc:
        raise LabError(f"not an ISO date: {value!r}") from exc


def hold_covers(h: dict[str, Any], rec: dict[str, Any], on: date) -> bool:
    if d(h.get("released")) and d(h["released"]) <= on:
        return False
    if rec["system"] not in h.get("systems", []) or rec.get("subject") not in h.get("subjects", []):
        return False
    when = d(rec.get("created"))
    lo, hi = d(h.get("period_from")), d(h.get("period_to"))
    return not (when and ((lo and when < lo) or (hi and when > hi)))


def plan(sc: dict[str, Any]) -> list[dict[str, Any]]:
    as_of = d(sc["as_of"])
    classes = {c["id"]: c for c in sc["schedule"]}
    holds = {h["id"]: h for h in sc.get("holds", [])}
    kinds = {s["id"]: s.get("kind") for s in sc.get("systems", [])}
    out = []
    for r in sc["records"]:
        c = classes.get(r.get("class"))
        row = {"record": r["id"], "class": r.get("class"), "system": r["system"], "status": r.get("status", "present"),
               "due": None, "decision": "keep (not due)", "reason": ""}
        if kinds.get(r["system"]) == "backup":
            row.update(decision="backup cycle", reason="expires with the backup cycle (see backups gate)")
            out.append(row)
            continue
        if c is None:
            row.update(decision="unscheduled", reason="no record class")
            out.append(row)
            continue
        days = (c.get("retention") or {}).get("period_days")
        trig = d(r.get("trigger_date"))
        if days is not None and trig:
            row["due"] = (trig + timedelta(days=int(days))).isoformat()
        if row["status"] == "deleted":
            when = d(r.get("deleted_on"))
            active = [h["id"] for h in holds.values() if when and hold_covers(h, r, when)]
            row.update(decision="deleted", reason=f"deleted {r.get('deleted_on')}" + (f" while under {', '.join(active)}" if active else ""))
            row["violated_holds"] = active
            out.append(row)
            continue
        cover = [h["id"] for h in holds.values() if hold_covers(h, r, as_of)]
        if cover:
            row.update(decision="preserve (legal hold)", reason=", ".join(cover))
        elif row["due"] and d(row["due"]) < as_of:
            why = r.get("retained_reason") or {}
            row.update(decision="dispose now", reason=f"due {row['due']}")
            if why:
                row["claimed_reason"] = why
        elif trig is None and c.get("dormant_review_days") and r.get("last_activity"):
            if (as_of - d(r["last_activity"])).days > int(c["dormant_review_days"]):
                row.update(decision="review dormant", reason=f"no activity since {r['last_activity']}")
        out.append(row)
    return out
