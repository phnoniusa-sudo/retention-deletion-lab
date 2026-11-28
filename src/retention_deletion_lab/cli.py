"""Command-line interface: ``retention-lab demo`` and friends."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .checks import GATES
from .common import DISCLAIMER, LabError, list_scenarios, load_scenario
from .deid import k_anonymity, release_view
from .disposition import plan
from .engine import run_scenario, schedule_csv
from .propagate import run_deletion

DEMO_SCENARIOS = ["lumen_retention_baseline", "lumen_retention_remediated"]


def _print_deletion(run: dict[str, Any], out) -> None:
    print(f"  {run['event']} (subject {run['subject']}): status '{run['status']}', suppression {'on' if run['suppressed'] else 'off'}", file=out)
    for st in run["steps"]:
        print(f"    {st['system']:<17} {st['kind']:<16} {st['action']:<45} -> {st['status']}", file=out)


def _print_report(r: dict[str, Any], out=None) -> None:
    out = out or sys.stdout
    w = lambda s="": print(s, file=out)  # noqa: E731
    w(f"== {r['scenario']}: {r['title']}")
    w(f"   organization: {r['organization']} | as of {r['as_of']} | refs: {', '.join(r['book_refs'])}")
    w("")
    w("Deletion workflow run (38.7, 36.4):")
    for run in r["deletions"]:
        _print_deletion(run, out)
    w("")
    w("Gates:")
    for g in r["gates"]:
        w(f"  [{g['status']:<4}] {g['id']:<18} {g['title']}  ({g['ref']})")
        for f in g["findings"]:
            w(f"         - {f['code']} {f['subject']}: {f['message']}")
    if r.get("triage"):
        w(f"Core triage: {r['triage'].get('summary', '')}")
    if r["expectations"]:
        met = sum(1 for e in r["expectations"] if e["ok"])
        w(f"Lab expectations: {met}/{len(r['expectations'])} observed")
        for e in r["expectations"]:
            if not e["ok"]:
                w(f"  MISMATCH {e['check']}: expected {e['expected']}, observed {e['observed']}")
    a = r["assessment"]
    w(f"Assessment: {a['verdict']}  ({a['method']})")
    w(f"{r['scenario']}: gates {r['gates_passed']}/{len(r['gates'])} pass; findings {len(r['findings'])};"
      f" expectations {'met' if r['expectations_met'] else 'NOT met'}")
    w("")


def cmd_demo(args) -> int:
    print("retention-deletion-lab demo: retention schedule, holds and deletion propagation (Ch. 36, 38.7, Appendix G)")
    print("NOTICE: " + DISCLAIMER)
    print()
    base = load_scenario(DEMO_SCENARIOS[0])
    rem = load_scenario(DEMO_SCENARIOS[1])
    print("Walkthrough - 'names removed' is not anonymity (36.6):")
    for label, sc in (("as exported", base), ("after generalization", rem)):
        ds = sc["datasets"][0]
        k = k_anonymity(release_view(ds), ds["quasi_identifiers"])
        rules = ds.get("generalize") or "none"
        print(f"  {label:<21} label={ds['label']!r:<16} key held={ds['key_held']}; generalize={rules}; k={k['k']} ({k['unique_rows']} unique rows of {len(ds['rows'])})")
    print()
    reports = [run_scenario(sc, use_core=not args.no_core) for sc in (base, rem)]
    for r in reports:
        _print_report(r)
    ok = all(r["expectations_met"] for r in reports)
    b, f = reports
    print("Summary:")
    print(f"  baseline   -> {b['assessment']['verdict']:<24} ({len(b['findings'])} findings, all planted gaps detected: {b['expectations_met']})")
    print(f"  remediated -> {f['assessment']['verdict']:<24} ({f['gates_passed']}/{len(f['gates'])} gates pass)")
    print(f"  core plug-in loaded: {b['core']}")
    print(f"DEMO {'PASS' if ok else 'FAIL'}: every lab check {'matched' if ok else 'did NOT match'} the expected outcome")
    print("Reminder: not legal advice. Retention periods here are synthetic; legal retention rules vary by record type, jurisdiction and sector.")
    return 0 if ok else 1


def cmd_run(args) -> int:
    r = run_scenario(load_scenario(args.scenario), use_core=not args.no_core)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(r, fh, indent=2)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print("NOTICE: " + DISCLAIMER)
        _print_report(r)
    return 0 if r["expectations_met"] else 1


def cmd_plan(args) -> int:
    sc = load_scenario(args.scenario)
    print(f"Disposition plan as of {sc['as_of']} (36.2, 36.4):")
    for row in plan(sc):
        print(f"  {row['record']:<6} {str(row['class']):<13} {row['system']:<17} {row['status']:<8} due {str(row['due']):<10} -> {row['decision']}"
              + (f" ({row['reason']})" if row["reason"] else ""))
    return 0


def cmd_delete(args) -> int:
    sc = load_scenario(args.scenario)
    ev = {"id": "ADHOC", "subject": args.subject, "received": sc["as_of"],
          "unavailable": [{"system": s, "failures": args.failures} for s in args.unavailable]}
    if not any(r.get("subject") == args.subject for r in sc["records"]):
        raise LabError(f"no records for subject {args.subject!r}")
    _print_deletion(run_deletion(sc, ev), sys.stdout)
    return 0


def cmd_kanon(args) -> int:
    sc = load_scenario(args.scenario)
    for ds in sc.get("datasets", []):
        print(json.dumps({"dataset": ds["id"], "label": ds["label"], "key_held": ds.get("key_held"),
                          **k_anonymity(release_view(ds), ds["quasi_identifiers"])}))
    return 0


def cmd_schedule(args) -> int:
    text = schedule_csv(load_scenario(args.scenario))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.out}")
    else:
        print(text, end="")
    return 0


def cmd_list(args) -> int:
    for n in list_scenarios():
        print(n)
    return 0


def cmd_gates(args) -> int:
    from datetime import date
    empty = {"schedule": [], "systems": [], "records": [], "holds": [], "exceptions": [], "datasets": [], "claims": []}
    for fn in GATES:
        g = fn(empty, {"as_of": date(2026, 1, 1), "plan": [], "deletions": [], "evidence": {}, "k_threshold": 2})
        print(f"{g.id:<18} {g.title}  ({g.ref})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="retention-lab", description="Retention and deletion lab (educational; not legal advice)")
    p.add_argument("--no-core", action="store_true", help="ignore the private core plug-in even if installed")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="audit the baseline and remediated retention program")
    r = sub.add_parser("run", help="run all gates on a scenario name or JSON path")
    r.add_argument("scenario")
    r.add_argument("--json", action="store_true")
    r.add_argument("--out")
    pl = sub.add_parser("plan", help="disposition decision for every record as of the scenario date")
    pl.add_argument("scenario")
    dl = sub.add_parser("delete", help="simulate a deletion for one subject")
    dl.add_argument("scenario")
    dl.add_argument("subject")
    dl.add_argument("--unavailable", nargs="*", default=[], help="systems that fail")
    dl.add_argument("--failures", type=int, default=1, help="failures per unavailable system")
    k = sub.add_parser("kanon", help="k-anonymity of each dataset as released")
    k.add_argument("scenario")
    s = sub.add_parser("schedule", help="export the Appendix G retention schedule as CSV")
    s.add_argument("scenario")
    s.add_argument("--out")
    sub.add_parser("list", help="list bundled scenarios")
    sub.add_parser("gates", help="list the gates and book references")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {"demo": cmd_demo, "run": cmd_run, "plan": cmd_plan, "delete": cmd_delete, "kanon": cmd_kanon,
                "schedule": cmd_schedule, "list": cmd_list, "gates": cmd_gates}
    try:
        return handlers[args.cmd](args)
    except LabError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
