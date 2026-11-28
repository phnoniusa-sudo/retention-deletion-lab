"""Retention and deletion gates (Ch. 36, 38.7, Appendix G)."""

from __future__ import annotations

from typing import Any, Callable

from .common import Finding, Gate, blank
from .deid import k_anonymity, release_view
from .disposition import d
from .schema import (AI_KINDS, AS_NEEDED, CONTENT_MARKERS, EVIDENCE_FIELDS, EXCEPTION_FIELDS, HOLD_FIELDS,
                     SCHEDULE_FIELDS, VAGUE_RATIONALE, VENDOR_TERMS)


def _f(g: Gate, code: str, subject: str, msg: str, ref: str, sev: str = "medium") -> None:
    g.findings.append(Finding(code, subject, msg, ref, sev))


def _text(v: Any) -> str:
    return str(v).lower() if v is not None else ""


def gate_schedule(sc, ctx) -> Gate:
    g = Gate("schedule", "Each record class has the Appendix G fields, a real period or decision rule, and a current review", "36.2; App. G")
    for c in sc["schedule"]:
        g.checked += 1
        missing = [f for f in SCHEDULE_FIELDS if blank(c.get(f))]
        if missing:
            _f(g, "SCHED-FIELD", c["id"], f"missing {', '.join(missing)}", "36.2; App. G")
        ret = c.get("retention") or {}
        txt = _text(ret.get("rule"))
        if ret.get("period_days") is None and (not ret.get("decision_rule") or any(a in txt for a in AS_NEEDED)):
            _f(g, "SCHED-VAGUE", c["id"], f"retention {ret.get('rule') or 'unspecified'!r} has no period or decision rule (who decides, criteria, when revisited)", "36.2", "high")
        if any(v in _text(c.get("rationale")) for v in VAGUE_RATIONALE):
            _f(g, "SCHED-RATIONALE", c["id"], f"rationale {c.get('rationale')!r}: never set a period because storage is cheap or data might be useful someday", "App. G; 36.9", "high")
        rv = d(c.get("review_date")) if c.get("review_date") else None
        if rv and rv < ctx["as_of"]:
            _f(g, "SCHED-REVIEW-OVERDUE", c["id"], f"review date {c['review_date']} has passed", "36.2", "low")
    return g


def gate_coverage(sc, ctx) -> Gate:
    g = Gate("coverage", "Every system, including AI stores and vendors, maps to a record class", "36.8; 36.12; 36.13")
    covered = {s for c in sc["schedule"] for s in c.get("systems", [])}
    for s in sc["systems"]:
        if s.get("kind") in ("suppression", "backup"):  # backups follow each class's backup_treatment (36.5)
            continue
        g.checked += 1
        if s["id"] not in covered:
            ai = s.get("kind") in AI_KINDS
            _f(g, "COVER-MISSING", s["id"], f"{s.get('name', s['id'])} is on no retention schedule" + (" (AI data overlooked)" if ai else ""), "36.8; 36.12", "high" if ai else "medium")
    return g


def gate_disposition(sc, ctx) -> Gate:
    g = Gate("disposition", "Expired records are disposed of by a job, not just by policy", "36.4; 36.12")
    for c in sc["schedule"]:
        g.checked += 1
        if not c.get("job"):
            _f(g, "RET-NO-JOB", c["id"], "no deletion job executes this class (retention without execution)", "36.12", "high")
    for row in ctx["plan"]:
        if row["status"] != "present":
            continue
        g.checked += 1
        if row["decision"] == "dispose now" and not row.get("claimed_reason"):
            _f(g, "RET-OVERDUE", row["record"], f"{row['class']} record in {row['system']} past its {row['due']} disposal date", "36.4", "high")
        elif row["decision"] == "review dormant":
            _f(g, "RET-DORMANT", row["record"], f"{row['reason']}; an open account doesn't justify keeping every historical event", "36.2", "low")
        elif row["decision"] == "unscheduled":
            _f(g, "RET-UNSCHEDULED", row["record"], "record has no class on the schedule", "36.2", "medium")
    return g


def gate_holds(sc, ctx) -> Gate:
    g = Gate("legal_holds", "Holds are authorized, scoped, reviewed, honored and released", "36.5")
    holds = {h["id"]: h for h in sc.get("holds", [])}
    for h in holds.values():
        g.checked += 1
        missing = [f for f in HOLD_FIELDS if blank(h.get(f))]
        if missing:
            _f(g, "HOLD-FIELD", h["id"], f"hold missing {', '.join(missing)}", "36.5", "medium")
        if not h.get("released") and d(h.get("review_date")) and d(h["review_date"]) < ctx["as_of"] and \
                (not h.get("last_reviewed") or d(h["last_reviewed"]) < d(h["review_date"])):
            _f(g, "HOLD-STALE", h["id"], f"review due {h['review_date']} not done (last reviewed {h.get('last_reviewed') or 'never'})", "36.5; 36.12", "medium")
    for row in ctx["plan"]:
        if row.get("violated_holds"):
            g.checked += 1
            _f(g, "HOLD-VIOLATED", row["record"], f"routine deletion ran while {', '.join(row['violated_holds'])} covered this record", "36.5; 36.12", "high")
        claim = row.get("claimed_reason") or {}
        if claim.get("type") == "hold":
            g.checked += 1
            h = holds.get(claim.get("ref"))
            if h and h.get("released"):
                _f(g, "HOLD-RELEASE", row["record"], f"{h['id']} was released {h['released']} but the record never returned to normal disposition", "36.5", "medium")
            else:
                _f(g, "HOLD-OVERBROAD", row["record"], f"kept past {row['due']} citing {claim.get('ref')}, but the hold's scope doesn't cover it", "36.5", "medium")
    return g


def gate_exceptions(sc, ctx) -> Gate:
    g = Gate("exceptions", "Retention exceptions name a purpose, authority, elements, period, safeguards and owner", "36.9")
    exc = {e["id"]: e for e in sc.get("exceptions", [])}
    for e in exc.values():
        g.checked += 1
        missing = [f for f in EXCEPTION_FIELDS if blank(e.get(f))]
        if missing:
            _f(g, "EXC-FIELD", e["id"], f"exception missing {', '.join(missing)}", "36.9")
        if any(v in _text(e.get("purpose")) for v in VAGUE_RATIONALE):
            _f(g, "EXC-VAGUE", e["id"], f"purpose {e.get('purpose')!r} is a broad 'we may need this someday' claim", "36.9", "high")
    for row in ctx["plan"]:
        claim = row.get("claimed_reason") or {}
        if claim.get("type") == "exception":
            g.checked += 1
            e = exc.get(claim.get("ref"))
            if e is None or row["class"] not in e.get("classes", []):
                _f(g, "EXC-UNMATCHED", row["record"], f"kept citing {claim.get('ref')}, which doesn't cover {row['class']}", "36.9", "medium")
    return g


def gate_propagation(sc, ctx) -> Gate:
    g = Gate("propagation", "Deletion reaches every copy, retries failures, suppresses re-ingestion, and is verified with evidence", "38.7; 36.4")
    for run in ctx["deletions"]:
        g.checked += 1
        ev = run["event"]
        for st in run["steps"]:
            if st["status"] == "residue":
                _f(g, "PROP-RESIDUE", f"{ev}:{st['system']}", f"{st['kind']} copy left in place (deleted only the systems in the workflow)", "36.12; 38.7", "high")
            elif st["status"] == "pending":
                _f(g, "PROP-PENDING", f"{ev}:{st['system']}", f"still pending after {st.get('attempts')} attempts; surfaced as an exception", "38.7", "medium")
        if run["open"] and run["told_complete"]:
            _f(g, "PROP-FALSE-COMPLETE", ev, f"reported complete while {', '.join(run['open'])} remain", "38.7; 36.4", "high")
        if not run["suppressed"]:
            _f(g, "PROP-NO-SUPPRESSION", ev, "no suppression of re-ingestion or re-creation", "38.7", "medium")
        evid = ctx["evidence"].get(ev)
        if evid is None:
            _f(g, "EVID-MISSING", ev, "no deletion evidence record", "36.4; 36.12", "high")
        else:
            missing = [f for f in EVIDENCE_FIELDS if blank(evid.get(f))]
            if missing:
                _f(g, "EVID-FIELD", ev, f"evidence missing {', '.join(missing)}", "36.4")
            blob = str(evid).lower()
            if any(m in blob for m in CONTENT_MARKERS):
                _f(g, "EVID-CONTENT", ev, "evidence keeps deleted content; it should show the process, not the data", "36.4", "medium")
    return g


def gate_backups(sc, ctx) -> Gate:
    g = Gate("backups", "Backups have a defined cycle and restored data can't return to active use", "36.5")
    wf = sc.get("deletion_workflow", {})
    for s in sc["systems"]:
        if s.get("kind") != "backup":
            continue
        g.checked += 1
        if not s.get("cycle_days"):
            _f(g, "BACKUP-CYCLE", s["id"], "no documented backup expiration cycle", "36.5", "medium")
        if not wf.get("restore_guard"):
            _f(g, "BACKUP-NO-RESTORE-GUARD", s["id"], "a restore would bring deleted records back into active use (no suppression replay on restore)", "36.5", "high")
    return g


def gate_vendors(sc, ctx) -> Gate:
    g = Gate("vendors", "Vendor deletion and return terms cover backups, subprocessors, logs and evidence", "36.10")
    for s in sc["systems"]:
        if not s.get("vendor"):
            continue
        g.checked += 1
        terms = set((s.get("contract") or {}).get("covers", []))
        missing = [t for t in VENDOR_TERMS if t not in terms]
        if missing:
            _f(g, "VENDOR-TERMS", s["id"], f"contract doesn't address {', '.join(missing)}", "36.10", "high" if {"backups", "prompts_logs_model_improvement"} & set(missing) else "medium")
    return g


def gate_deid(sc, ctx) -> Gate:
    g = Gate("deidentification", "Datasets called de-identified really are: no key, no unique quasi-identifier combinations", "36.6; 36.7")
    for ds in sc.get("datasets", []):
        g.checked += 1
        label = _text(ds.get("label"))
        if ds.get("key_held") and label in ("anonymous", "anonymized", "de-identified", "deidentified"):
            _f(g, "DEID-PSEUDO", ds["id"], f"labelled {ds['label']!r} but a re-identification key exists: it's pseudonymized", "36.6; 36.12", "high")
        if ds.get("quasi_identifiers") and label != "identified":
            k = k_anonymity(release_view(ds), ds["quasi_identifiers"])
            if k["k"] is not None and k["k"] < ctx["k_threshold"]:
                _f(g, "DEID-QUASI", ds["id"], f"k={k['k']} on {ds['quasi_identifiers']} ({k['unique_rows']} unique rows); threshold {ctx['k_threshold']}", "36.6", "high")
    return g


def gate_ai(sc, ctx) -> Gate:
    g = Gate("ai_retention", "AI copies handled and deletion claims match what the system and vendors do", "36.8")
    for run in ctx["deletions"]:
        for st in run["steps"]:
            if st["kind"] in ("training_set", "model_checkpoint"):
                g.checked += 1
                if st["status"] == "untreated":
                    _f(g, "AI-TRAINING-RESIDUE", f"{run['event']}:{st['system']}", "deleted subject's data is in a training set or model artifact with no documented approach (retraining, filtering, suppression or explained limitation)", "36.8", "high")
    for cl in sc.get("claims", []):
        g.checked += 1
        gaps = [s for s in cl.get("contradicted_by", []) if s]
        if gaps:
            _f(g, "AI-CLAIM", cl["id"], f"claim {cl['text']!r} is contradicted by {', '.join(gaps)}", "36.8; 34.10", "high")
        elif cl.get("promises_unlearning") and not cl.get("evidence"):
            _f(g, "AI-UNLEARN-CLAIM", cl["id"], "promises removal from a trained model without evidence", "36.8; 36.13", "high")
    return g


GATES: list[Callable[[dict[str, Any], dict[str, Any]], Gate]] = [
    gate_schedule, gate_coverage, gate_disposition, gate_holds, gate_exceptions,
    gate_propagation, gate_backups, gate_vendors, gate_deid, gate_ai,
]
