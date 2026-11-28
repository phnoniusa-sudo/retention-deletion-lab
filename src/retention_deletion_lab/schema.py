"""Field lists from the book and small lab vocabularies."""

from __future__ import annotations

# Appendix G retention schedule fields (36.2 adds systems, storage protections, change triggers)
SCHEDULE_FIELDS = ["category", "purpose", "trigger", "retention", "authority", "legal_hold_exception",
                   "archive_location", "deletion_method", "backup_treatment", "owner", "review_date", "systems"]

# App. G: "Never set a period solely because storage is cheap or because the data might be useful someday."
# 36.9: avoid relying on broad claims such as "we may need this someday".
VAGUE_RATIONALE = ("storage is cheap", "might be useful", "may be useful", "may need this someday", "might need",
                   "just in case", "someday")
AS_NEEDED = ("as needed", "as long as needed", "indefinite", "forever")

# 36.8: AI copies traditional schedules miss
AI_KINDS = {"ai_prompt_log", "ai_eval", "embedding", "index", "training_set", "model_checkpoint"}

# 36.9: fields each retention exception needs
EXCEPTION_FIELDS = ["purpose", "authority", "elements", "period_or_trigger", "safeguards", "alternative_considered", "owner", "review_date"]

# 36.5: fields each legal hold needs
HOLD_FIELDS = ["matter", "authorized_by", "systems", "subjects", "period_from", "period_to", "review_date"]

# 36.10: what a vendor deletion/return clause should cover
VENDOR_TERMS = ["data_and_derived", "deadlines", "limited_retention", "isolation", "subprocessors",
                "certificates", "backups", "prompts_logs_model_improvement", "verification"]

# 36.4: deletion evidence shows the process without keeping the content
EVIDENCE_FIELDS = ["job_id", "system_results", "timestamp", "approval", "vendor_confirmations", "backup_expiration"]
CONTENT_MARKERS = ("@", "first_name", "last_name", "email", "address")

# How the propagation simulator treats each kind of store (36.4, 36.5, 36.8, 38.7)
DELETE_KINDS = {"primary", "replica", "cache", "index", "analytics", "warehouse", "embedding", "ai_prompt_log", "ai_eval", "vendor"}
