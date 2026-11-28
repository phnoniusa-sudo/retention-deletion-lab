"""Run the retention gates; deletion simulations; disposition plan; schedule export."""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any

from .checks import GATES
from .common import DISCLAIMER, PASS, LabError
from .disposition import plan
from .plugins import load_core
from .propagate import run_deletion

DEFAULT_K = 2  # public default: no unique quasi-identifier combinations


def default_assess(report: dict[str, Any]) -> dict[str, Any]:
    failed = [g["id"] for g in report["gates"] if g["status"] == "FAIL"]
    return {"verdict": "RETENTION GAPS" if failed else "RETENTION CONTROLS SOUND", "failed_gates": failed,
            "method": "public default: every gate must pass"}


def check_expectations(sc: dict[str, Any], report: dict[str, Any]) -> list[dict[str, Any]]:
    exp = sc.get("expect", {})
    rows = []
    status = {g["id"]: g["status"] for g in report["gates"]}
    for gid, want in exp.get("gates", {}).items():
        rows.append({"check": f"gate {gid}", "expected": want, "observed": status.get(gid), "ok": status.get(gid) == want})
    have = {f"{f['code']}@{f['subject']}" for f in report["findings"]}
    if "findings" in exp:
        want_f = set(exp["findings"])
        for item in sorted(want_f):
            rows.append({"check": f"finding {item}", "expected": "present", "observed": "present" if item in have else "absent", "ok": item in have})
        for item in sorted(have - want_f):
            rows.append({"check": f"finding {item}", "expected": "absent", "observed": "present", "ok": False})
    if "verdict" in exp:
        got = report["assessment"]["verdict"]
        rows.append({"check": "verdict", "expected": exp["verdict"], "observed": got, "ok": got == exp["verdict"]})
    return rows


def validate(sc: dict[str, Any]) -> date:
    try:
        as_of = date.fromisoformat(sc["as_of"])
    except (TypeError, ValueError) as exc:
        raise LabError(f"as_of is not an ISO date: {sc.get('as_of')!r}") from exc
    sids = {s["id"] for s in sc["systems"]}
    for coll in ("schedule", "records"):
        ids = [x.get("id") for x in sc[coll]]
        if len(ids) != len(set(ids)) or None in ids:
            raise LabError(f"{coll} ids must be present and unique")
    for c in sc["schedule"]:
        bad = [s for s in c.get("systems", []) if s not in sids]
        if bad:
            raise LabError(f"record class {c['id']}: unknown systems {bad}")
    for r in sc["records"]:
        if r.get("system") not in sids:
            raise LabError(f"record {r.get('id')}: unknown system {r.get('system')!r}")
    for ev in sc.get("deletion_events", []):
        if not any(r.get("subject") == ev.get("subject") for r in sc["records"]):
            raise LabError(f"deletion event {ev.get('id')}: no records for subject {ev.get('subject')!r}")
    return as_of


def run_scenario(sc: dict[str, Any], use_core: bool = True) -> dict[str, Any]:
    as_of = validate(sc)
    core = load_core(use_core)
    kfor = getattr(core, "k_threshold_for", None)
    k = sc.get("k_threshold", DEFAULT_K)
    if kfor and sc.get("datasets"):
        k = max(k, max(kfor(ds) for ds in sc["datasets"]))
    deletions = [run_deletion(sc, ev) for ev in sc.get("deletion_events", [])]
    ctx = {"as_of": as_of, "plan": plan(sc), "deletions": deletions, "evidence": sc.get("evidence", {}), "k_threshold": k}
    gates = [fn(sc, ctx) for fn in GATES]
    findings = [dict(f.to_dict(), gate=g.id) for g in gates for f in g.findings]
    report: dict[str, Any] = {
        "scenario": sc["id"], "title": sc.get("title", sc["id"]), "as_of": sc["as_of"],
        "organization": sc["organization"].get("name"), "book_refs": sc.get("book_refs", []), "core": bool(core),
        "k_threshold": k, "gates": [g.to_dict() for g in gates], "findings": findings,
        "plan": ctx["plan"], "deletions": deletions, "disclaimer": DISCLAIMER,
    }
    assess = getattr(core, "assess", None)
    report["assessment"] = assess(report) if assess else default_assess(report)
    triage = getattr(core, "triage", None)
    if triage:
        report["triage"] = triage(report)
    report["expectations"] = check_expectations(sc, report)
    report["expectations_met"] = all(r["ok"] for r in report["expectations"])
    report["gates_passed"] = sum(1 for g in report["gates"] if g["status"] == PASS)
    return report


SCHEDULE_COLUMNS = ["id", "category", "purpose", "trigger", "retention", "authority", "legal_hold_exception",
                    "archive_location", "deletion_method", "backup_treatment", "owner", "review_date", "systems", "job"]


def schedule_csv(sc: dict[str, Any]) -> str:
    """Appendix G retention schedule as CSV."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=SCHEDULE_COLUMNS, lineterminator="\n")
    w.writeheader()
    for c in sc["schedule"]:
        ret = c.get("retention") or {}
        row = {k: c.get(k, "") for k in SCHEDULE_COLUMNS}
        row["retention"] = ret.get("rule") or (f"{ret.get('period_days')} days" if ret.get("period_days") else "")
        row["systems"] = ";".join(c.get("systems", []))
        row["job"] = (c.get("job") or {}).get("id", "")
        w.writerow(row)
    return buf.getvalue()
