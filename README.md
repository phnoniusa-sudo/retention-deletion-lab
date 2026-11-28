# retention-deletion-lab

**Retention schedules, legal holds and deletion propagation, tested on a synthetic program.** An offline, deterministic lab that lints an Appendix G retention schedule, plans disposition for every record as of a date, honors and audits legal holds and exceptions, simulates a 38.7 deletion workflow across apps, logs, vendors, indexes, embeddings, backups and model data, and checks whether a dataset called "anonymized" really is.

Companion code for **"AI Governance, Privacy, and U.S. Data Protection: A Practitioner's Guide to Responsible AI, Privacy Operations, and CIPP/US Readiness"** by G. Phnoni.

| Book reference | What this repo implements |
|---|---|
| Ch. 36 *Data Minimization, Retention, Deletion, and De-identification* | 36.2 purpose-based schedule, triggers, dormant data; 36.4 deletion jobs, workflow and evidence that shows the process without the content; 36.5 backup cycles, restore guard, legal holds (scope, authorization, review, release); 36.6 pseudonymization vs de-identification, quasi-identifiers; 36.8 AI copies (prompts, embeddings, indexes, evaluation and training data) and honest deletion claims; 36.9 documented exceptions; 36.10 vendor deletion and return terms; 36.12 failure patterns |
| Ch. 38.7 *Deletion, correction, and preference propagation* | Workflow simulator: identify systems, check holds and exceptions, execute in order, retry unavailable systems, surface exceptions, suppress re-ingestion, record completion |
| Appendix G *Data map and retention schedule templates* | Schedule fields, the "never because storage is cheap or might be useful someday" rule, CSV export |

> Sensitive components (the graded case pack with answer keys, tuned k-anonymity thresholds by release environment, severity and remediation triage, and the program maturity scoring) are kept in a private repository. They're available on request. This public repo runs completely without them.

## Quickstart

```bash
git clone https://github.com/phnoniusa-sudo/retention-deletion-lab
cd retention-deletion-lab
python -m pip install -e ".[dev]"                     # stdlib-only at runtime; pytest for tests
retention-lab demo                                     # baseline program (planted gaps) vs remediated
retention-lab plan lumen_retention_baseline            # disposition decision for every record
retention-lab delete lumen_retention_remediated P1 --unavailable ai_prompts --failures 5
retention-lab kanon lumen_retention_baseline           # k-anonymity of the analytics export
retention-lab schedule lumen_retention_remediated --out schedule.csv
python -m pytest
```

Requires Python 3.10+. No network access, no third-party runtime dependencies, deterministic output.

## The scenario

*Lumen Home Goods*, the same fictional retailer with an AI support assistant used in the companion [privacy-rights-ops-lab](https://github.com/phnoniusa-sudo/privacy-rights-ops-lab), now reviewed for retention: a CRM, tickets, billing, a vendor-hosted prompt log, a retrieval index, an embedding store, evaluation prompts, a fine-tuning set, a quarterly analytics export, security logs, nightly backups and a suppression list. The schedule follows the 36.11 example structure. **All periods are synthetic policy values.** As 36.11 says, the example "does not prescribe legal retention periods."

## Gates

| Gate | Checks | Book |
|---|---|---|
| schedule | Appendix G fields; a period or a real decision rule, not "retain as needed"; no "storage is cheap" rationale; review date current | 36.2; App. G |
| coverage | Every system, including AI stores, is on the schedule | 36.8; 36.12 |
| disposition | Every class has a job; no expired records left; dormant accounts reviewed | 36.2; 36.4 |
| legal_holds | Authorized and scoped; reviewed; routine deletion never touches in-scope records; out-of-scope records not kept "because of the hold"; released holds return records to the schedule | 36.5 |
| exceptions | Purpose, authority, elements, period, safeguards, alternative, owner, review; no "might need it someday" | 36.9 |
| propagation | Every copy deleted or properly treated; retries; no "complete" while copies remain; suppression; evidence without content | 38.7; 36.4 |
| backups | Defined cycle; restore guard | 36.5 |
| vendors | Contract covers derived data, deadlines, limited retention, isolation, subprocessors, certificates, backups, prompts/logs/model improvement, verification | 36.10 |
| deidentification | "Anonymized" data has no re-identification key and no unique quasi-identifier combinations | 36.6; 36.7 |
| ai_retention | Training data and model artifacts have a documented approach; deletion claims match what the system and vendors do | 36.8 |

## Demo output (abridged)

```
retention-deletion-lab demo: retention schedule, holds and deletion propagation (Ch. 36, 38.7, Appendix G)
NOTICE: Educational lab ... Not legal advice; ... Retention periods here are synthetic policy values, not legal retention periods; ...

Walkthrough - 'names removed' is not anonymity (36.6):
  as exported           label='anonymized'     key held=True; generalize=none; k=1 (15 unique rows of 15)
  after generalization  label='pseudonymized'  key held=True; generalize={'zip': 'zip3', 'birth_date': 'decade'}; k=5 (0 unique rows of 15)

Deletion workflow run (38.7, 36.4):
  DEL-1 (subject P1): status 'complete', suppression off
    ai_prompts        ai_prompt_log    not in workflow                               -> residue
    embeddings        embedding        not in workflow                               -> residue
    finetune          training_set     none                                          -> untreated
    crm               primary          delete                                        -> confirmed
    backup            backup           expire by cycle                               -> unguarded
  ...
  [FAIL] legal_holds        Holds are authorized, scoped, reviewed, honored and released  (36.5)
         - HOLD-STALE HOLD-1: review due 2026-06-01 not done (last reviewed 2026-01-10)
         - HOLD-VIOLATED T-3: routine deletion ran while HOLD-1 covered this record
         - HOLD-OVERBROAD T-4: kept past 2025-11-23 citing HOLD-1, but the hold's scope doesn't cover it
         - HOLD-RELEASE SL-1: HOLD-2 was released 2026-08-01 but the record never returned to normal disposition
  [FAIL] propagation        Deletion reaches every copy, retries failures, suppresses re-ingestion, and is verified with evidence  (38.7; 36.4)
         - PROP-FALSE-COMPLETE DEL-1: reported complete while ai_prompts, embeddings, retrieval, analytics_export, finetune, backup remain
         - EVID-CONTENT DEL-1: evidence keeps deleted content; it should show the process, not the data
  ...
Summary:
  baseline   -> RETENTION GAPS           (36 findings, all planted gaps detected: True)
  remediated -> RETENTION CONTROLS SOUND (10/10 gates pass)
DEMO PASS: every lab check matched the expected outcome
Reminder: not legal advice. Retention periods here are synthetic; legal retention rules vary by record type, jurisdiction and sector.
```

## Using it with your own data

- Scenarios are JSON in `src/retention_deletion_lab/data/`. A variant can `extends` a base and `patch` it (`set`, `append`, `remove` by dotted path), as `lumen_retention_remediated.json` does.
- `deletion_workflow` switches (`include_kinds`, `retries`, `confirm_before_complete`, `suppress_reingestion`, `restore_guard`, `model_approach`) drive the simulator, so you can see what each change does to the residue.
- If the private core package is installed, `retention-lab` loads its thresholds, assessment and triage automatically; pass `--no-core` (or set `RDL_NO_CORE=1`) to force the public defaults.

## Limits

- Teaching lab with synthetic data and an in-memory simulator. It doesn't delete anything anywhere and doesn't connect to real systems.
- Retention periods are synthetic. Legal retention requirements vary by record type, jurisdiction, sector and role (36.2); set yours with records management and counsel.
- Whether a legal hold or exception applies is a legal judgment. The lab checks that holds and exceptions are documented, scoped, reviewed and applied consistently.
- k-anonymity is one simple uniqueness measure, not a legal test. It doesn't capture attribute disclosure, linkage with outside data or changes over time (36.6). The book notes that HIPAA's Safe Harbor and Expert Determination methods are specific to that standard and shouldn't be generalized.
- The simulator doesn't model machine unlearning. It only checks that a training set or model artifact has a documented approach, because 36.8 says not to promise a technical result without evidence.

## Disclaimer

Independent educational material derived from *AI Governance, Privacy, and U.S. Data Protection* (G. Phnoni). It is **not legal advice**, does not create an attorney-client relationship, and is not affiliated with or endorsed by IAPP or any government agency. CIPP/US is a certification mark of IAPP. Laws and guidance change; consult current primary authority and qualified counsel before relying on any legal or operational conclusion.

## License

MIT, Copyright (c) 2026 Golamreza Phnoni / Phnoni LLC. See [LICENSE](LICENSE).
