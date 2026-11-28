"""Shared helpers: scenario loading, gates, findings, disclaimer."""

from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

BOOK = "AI Governance, Privacy, and U.S. Data Protection (G. Phnoni)"
DISCLAIMER = (
    "Educational lab based on '" + BOOK + "'. Not legal advice; no attorney-client "
    "relationship. Synthetic data only. Not affiliated with or endorsed by IAPP. "
    "Retention periods here are synthetic policy values, not legal retention periods; "
    "each organization must determine the rules for its records and jurisdictions."
)
PASS, FAIL, NA = "PASS", "FAIL", "n/a"
REQUIRED_KEYS = ("id", "as_of", "organization", "systems", "schedule", "records")


class LabError(ValueError):
    """Raised for malformed scenarios or bad CLI input."""


@dataclass
class Finding:
    code: str
    subject: str
    message: str
    ref: str
    severity: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Gate:
    id: str
    title: str
    ref: str
    findings: list[Finding] = field(default_factory=list)
    checked: int = 0

    @property
    def status(self) -> str:
        if self.checked == 0:
            return NA
        return FAIL if self.findings else PASS

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "ref": self.ref,
            "status": self.status,
            "checked": self.checked,
            "findings": [f.to_dict() for f in self.findings],
        }


def _data_dir():
    return resources.files("retention_deletion_lab").joinpath("data")


def list_scenarios() -> list[str]:
    return sorted(p.name[:-5] for p in _data_dir().iterdir() if p.name.endswith(".json"))


def _split(path: str) -> list[Any]:
    out: list[Any] = []
    for part in path.split("."):
        out.append(int(part) if part.isdigit() else part)
    return out


def set_path(doc: Any, path: str, value: Any) -> None:
    parts = _split(path)
    cur = doc
    for part in parts[:-1]:
        cur = cur[part]
    cur[parts[-1]] = value


def get_path(doc: Any, path: str) -> Any:
    cur = doc
    for part in _split(path):
        cur = cur[part]
    return cur


def apply_patch(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Apply a tiny, explicit patch: ``set`` (dotted path -> value), ``append``
    (dotted path -> list of items) and ``remove`` (dotted path -> list of ids)."""
    doc = copy.deepcopy(base)
    for path, value in patch.get("set", {}).items():
        try:
            set_path(doc, path, copy.deepcopy(value))
        except (KeyError, IndexError, TypeError) as exc:
            raise LabError(f"patch set: bad path {path!r}") from exc
    for path, items in patch.get("append", {}).items():
        try:
            get_path(doc, path).extend(copy.deepcopy(items))
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LabError(f"patch append: bad path {path!r}") from exc
    for path, ids in patch.get("remove", {}).items():
        lst = get_path(doc, path)
        lst[:] = [x for x in lst if x.get("id") not in set(ids)]
    return doc


def load_scenario(name_or_path: str) -> dict[str, Any]:
    """Load a bundled scenario by name, or a JSON file by path. Supports
    ``extends`` + ``patch`` so a remediated variant can reuse its baseline."""
    p = Path(name_or_path)
    if p.suffix == ".json" and p.exists():
        text = p.read_text(encoding="utf-8")
    else:
        res = _data_dir().joinpath(f"{name_or_path}.json")
        if not res.is_file():
            raise LabError(f"unknown scenario {name_or_path!r}; bundled: {', '.join(list_scenarios())}")
        text = res.read_text(encoding="utf-8")
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LabError(f"scenario {name_or_path!r} is not valid JSON: {exc}") from exc
    if "extends" in doc:
        base = load_scenario(doc["extends"])
        merged = apply_patch(base, doc.get("patch", {}))
        for k, v in doc.items():
            if k not in ("extends", "patch"):
                merged[k] = v
        doc = merged
    for key in REQUIRED_KEYS:
        if key not in doc:
            raise LabError(f"scenario missing required key {key!r}")
    return doc


def blank(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def is_unknown(value: Any) -> bool:
    return isinstance(value, dict) and value.get("unknown") is True
