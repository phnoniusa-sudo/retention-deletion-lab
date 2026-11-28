# Design outline

**Status: implemented (v0.1.0).** Public showcase: schedule lint, disposition planner, legal holds and exceptions, deletion-propagation simulator, backup and vendor checks, k-anonymity, AI retention checks, CLI and tests. The private core adds a graded case pack, environment-based thresholds, triage and maturity scoring.

## Purpose

A lab for retention schedules and deletion propagation across apps, logs, vendors, indexes, model stores, legal holds, and backups.

## Source

*AI Governance, Privacy, and U.S. Data Protection (G. Phnoni)*: Chapter 36; Section 38.7; Appendix G.

## Modules

| Module | Role | Book |
|---|---|---|
| `schema.py` | App. G schedule fields, exception and hold fields, vendor terms, evidence fields, store kinds | 36.2, 36.5, 36.9, 36.10, App. G |
| `disposition.py` | Due dates, hold coverage, decisions per record | 36.2, 36.4, 36.5 |
| `propagate.py` | Deletion workflow simulator | 38.7, 36.4, 36.5, 36.8 |
| `deid.py` | Generalization and k-anonymity | 36.6, 36.7 |
| `checks.py` | Ten gates | Ch. 36, 38.7 |
| `engine.py` | Runs, expectations, schedule CSV | App. G |
| `plugins.py` | Optional private-core hook | - |
| `cli.py` | `retention-lab demo/run/plan/delete/kanon/schedule/list/gates` | - |

## Disclaimer

Educational material only. Not legal advice. Not affiliated with IAPP. Consult current primary authority and qualified counsel before use in a real organization.
