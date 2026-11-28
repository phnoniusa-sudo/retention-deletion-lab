"""36.6: names removed is not anonymity.  k-anonymity over quasi-identifiers
and simple generalization, on synthetic tables.

k-anonymity is one teaching measure of uniqueness; it isn't a legal test and
doesn't address attribute disclosure or linkage with outside data on its own.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from .common import LabError


def _gen(value: Any, rule: str) -> Any:
    s = str(value)
    if rule == "zip3":
        return s[:3] + "**"
    if rule == "year":
        return s[:4]
    if rule == "decade":
        return s[:3] + "0s"
    if rule == "suppress":
        return "*"
    if rule.startswith("band:"):
        width = int(rule.split(":", 1)[1])
        lo = (int(float(s)) // width) * width
        return f"{lo}-{lo + width - 1}"
    raise LabError(f"unknown generalization rule {rule!r}")


def generalize(rows: list[dict[str, Any]], rules: dict[str, str]) -> list[dict[str, Any]]:
    return [{k: (_gen(v, rules[k]) if k in rules else v) for k, v in r.items()} for r in rows]


def k_anonymity(rows: list[dict[str, Any]], quasi: list[str]) -> dict[str, Any]:
    if not rows:
        return {"k": None, "classes": 0, "unique_rows": 0}
    missing = [q for q in quasi if q not in rows[0]]
    if missing:
        raise LabError(f"quasi-identifiers not in table: {missing}")
    counts = Counter(tuple(r[q] for q in quasi) for r in rows)
    return {"k": min(counts.values()), "classes": len(counts), "unique_rows": sum(1 for c in counts.values() if c == 1)}


def release_view(ds: dict[str, Any]) -> list[dict[str, Any]]:
    """The table as released: dropped columns removed, generalizations applied."""
    rows = [{k: v for k, v in r.items() if k not in ds.get("drop", [])} for r in ds.get("rows", [])]
    return generalize(rows, ds.get("generalize", {}))
