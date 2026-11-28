import pytest

from conftest import by_id
from retention_deletion_lab.common import LabError, load_scenario
from retention_deletion_lab.deid import generalize, k_anonymity, release_view
from retention_deletion_lab.disposition import plan
from retention_deletion_lab.engine import run_scenario
from retention_deletion_lab.propagate import run_deletion


def found(sc):
    r = run_scenario(sc, use_core=False)
    return {f"{f['code']}@{f['subject']}" for f in r["findings"]}


def test_baseline_detects_all_planted_gaps(base):
    r = run_scenario(base, use_core=False)
    assert r["expectations_met"], [e for e in r["expectations"] if not e["ok"]]
    assert r["gates_passed"] == 0 and len(r["findings"]) == 36
    assert r["assessment"]["verdict"] == "RETENTION GAPS"


def test_remediated_passes(good):
    r = run_scenario(good, use_core=False)
    assert r["expectations_met"] and r["gates_passed"] == 10 and not r["findings"]


def test_schedule_vague_and_rationale(good):
    c = by_id(good["schedule"], "RC-SECLOG")
    c["retention"] = {"period_days": None, "rule": "keep as needed", "decision_rule": "as needed"}
    c["rationale"] = "just in case"
    assert {"SCHED-VAGUE@RC-SECLOG", "SCHED-RATIONALE@RC-SECLOG"} <= found(good)


def test_decision_rule_without_period_is_fine(good):
    c = by_id(good["schedule"], "RC-SECLOG")
    c["retention"] = {"period_days": None, "rule": "until the investigation closes, then 90 days", "decision_rule": "security lead decides at case closure; reviewed quarterly"}
    assert not any(x.startswith("SCHED-") for x in found(good))


def test_unscheduled_ai_system(good):
    by_id(good["schedule"], "RC-AIDERIVED")["systems"].remove("embeddings")
    assert "COVER-MISSING@embeddings" in found(good)


def test_overdue_record_and_missing_job(good):
    by_id(good["records"], "T-2").update(status="present", deleted_on=None)
    by_id(good["schedule"], "RC-AITEST")["job"] = None
    assert {"RET-OVERDUE@T-2", "RET-NO-JOB@RC-AITEST"} <= found(good)


def test_dormant_account(good):
    by_id(good["records"], "CR-6")["trigger_date"] = None
    assert "RET-DORMANT@CR-6" in found(good)


def test_hold_scope_honors_period(good):
    rec = by_id(good["records"], "T-3")
    rec.update(created="2024-01-01", status="deleted", deleted_on="2026-10-05")  # before the hold period starts
    assert not any(x.startswith("HOLD-VIOLATED") for x in found(good))
    rec["created"] = "2025-04-01"
    assert "HOLD-VIOLATED@T-3" in found(good)


def test_hold_missing_fields_and_stale(good):
    h = by_id(good["holds"], "HOLD-1")
    h["authorized_by"] = ""
    h["review_date"] = "2026-10-01"
    h["last_reviewed"] = "2026-01-01"
    assert {"HOLD-FIELD@HOLD-1", "HOLD-STALE@HOLD-1"} <= found(good)


def test_exception_must_cover_class(good):
    rec = by_id(good["records"], "T-2")
    rec.update(status="present", deleted_on=None, retained_reason={"type": "exception", "ref": "EX-1"})
    assert "EXC-UNMATCHED@T-2" in found(good)


def test_vendor_outage_retries_and_pending(good):
    ev = good["deletion_events"][0]
    ev["unavailable"] = [{"system": "ai_prompts", "failures": 3}]  # more than 2 retries
    have = found(good)
    assert "PROP-PENDING@DEL-1:ai_prompts" in have
    assert "PROP-FALSE-COMPLETE@DEL-1" not in have  # confirm_before_complete keeps it open
    run = run_deletion(good, ev)
    assert run["status"].startswith("in progress") and run["open"] == ["ai_prompts"]


def test_hold_preserves_during_deletion(good):
    good["deletion_events"].append({"id": "DEL-2", "subject": "P3", "received": "2026-11-18"})
    good["evidence"]["DEL-2"] = dict(good["evidence"]["DEL-1"])
    run = run_deletion(good, good["deletion_events"][1])
    assert {s["system"]: s["status"] for s in run["steps"]} == {"billing": "held", "tickets": "held"}


def test_evidence_missing(good):
    del good["evidence"]["DEL-1"]
    assert "EVID-MISSING@DEL-1" in found(good)


def test_backup_cycle_missing(good):
    by_id(good["systems"], "backup")["cycle_days"] = None
    assert "BACKUP-CYCLE@backup" in found(good)


def test_k_anonymity_and_generalization():
    rows = [{"zip": "80301", "dob": "1981-02-11"}, {"zip": "80302", "dob": "1983-07-30"}, {"zip": "80309", "dob": "1984-01-01"}]
    assert k_anonymity(rows, ["zip", "dob"])["k"] == 1
    g = generalize(rows, {"zip": "zip3", "dob": "decade"})
    assert k_anonymity(g, ["zip", "dob"]) == {"k": 3, "classes": 1, "unique_rows": 0}
    assert generalize([{"x": 137}], {"x": "band:50"})[0]["x"] == "100-149"
    with pytest.raises(LabError):
        generalize(rows, {"zip": "zip9"})
    with pytest.raises(LabError):
        k_anonymity(rows, ["sex"])


def test_threshold_from_scenario(good):
    good["k_threshold"] = 6  # generalized export has k=5
    assert "DEID-QUASI@AN-EXPORT-2026Q3" in found(good)


def test_release_view_drops_columns(good):
    v = release_view(good["datasets"][0])
    assert "name" not in v[0] and v[0]["zip"].endswith("**")


def test_plan_decisions(base):
    rows = {r["record"]: r for r in plan(base)}
    assert rows["T-2"]["decision"] == "dispose now" and rows["BL-1"]["decision"] == "preserve (legal hold)"
    assert rows["BK-1"]["decision"] == "backup cycle" and rows["T-3"]["violated_holds"] == ["HOLD-1"]


@pytest.mark.parametrize("mutate,msg", [
    (lambda s: s.__setitem__("as_of", "today"), "as_of"),
    (lambda s: s["records"].append(dict(s["records"][0])), "unique"),
    (lambda s: s["schedule"][0]["systems"].append("mainframe"), "unknown systems"),
    (lambda s: s["records"][0].__setitem__("system", "mainframe"), "unknown system"),
    (lambda s: s["deletion_events"][0].__setitem__("subject", "P99"), "no records"),
    (lambda s: s["records"][1].__setitem__("trigger_date", "soon"), "ISO date"),
])
def test_validation(good, mutate, msg):
    mutate(good)
    with pytest.raises(LabError, match=msg):
        run_scenario(good, use_core=False)


def test_load_errors(tmp_path):
    with pytest.raises(LabError):
        load_scenario("missing")
    p = tmp_path / "x.json"
    p.write_text('{"extends": "lumen_retention_baseline", "patch": {"set": {"records.99.id": 1}}}')
    with pytest.raises(LabError, match="bad path"):
        load_scenario(str(p))


def test_ai_claims(good):
    good["claims"][0]["contradicted_by"] = ["vendor keeps abuse logs"]
    good["claims"][1].update(promises_unlearning=True, evidence="")
    assert {"AI-CLAIM@CL-1", "AI-UNLEARN-CLAIM@CL-2"} <= found(good)


def test_model_artifact_without_approach(good):
    good["deletion_workflow"]["model_approach"] = None
    assert "AI-TRAINING-RESIDUE@DEL-1:finetune" in found(good)


@pytest.mark.parametrize("term", ["backups", "subprocessors", "prompts_logs_model_improvement", "certificates"])
def test_vendor_terms(good, term):
    by_id(good["systems"], "ai_prompts")["contract"]["covers"].remove(term)
    assert "VENDOR-TERMS@ai_prompts" in found(good)


def test_pseudonymized_labelled_anonymous(good):
    good["datasets"][0]["label"] = "anonymous"
    assert "DEID-PSEUDO@AN-EXPORT-2026Q3" in found(good)
    good["datasets"][0]["key_held"] = False
    assert "DEID-PSEUDO@AN-EXPORT-2026Q3" not in found(good)


def test_partial_workflow_leaves_residue(good):
    good["deletion_workflow"]["include_kinds"] = ["primary", "ai_prompt_log"]
    have = found(good)
    assert {"PROP-RESIDUE@DEL-1:embeddings", "PROP-RESIDUE@DEL-1:retrieval", "PROP-RESIDUE@DEL-1:analytics_export"} <= have
    assert "PROP-FALSE-COMPLETE@DEL-1" not in have
