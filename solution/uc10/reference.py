"""Business-owned reference data: routing list, customer list and the outage reply template.

The support lead edits these files; no code change is needed to add a category or a team.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import get_settings

NO_TEAM_MARKER = "no internal team"


@dataclass(frozen=True)
class Category:
    code: str
    name: str
    team: str | None
    covers: str


@dataclass(frozen=True)
class Customer:
    account_no: str
    name: str
    email: str
    city: str
    product: str


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return [{k.strip(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(handle)]


@lru_cache(maxsize=4)
def load_routing_list(path: Path | None = None) -> dict[str, Category]:
    rows = _read_csv(path or get_settings().routing_list)
    categories: dict[str, Category] = {}
    for row in rows:
        team = row["responsible_team"]
        categories[row["category_code"]] = Category(
            code=row["category_code"],
            name=row["category"],
            team=None if NO_TEAM_MARKER in team.lower() else team,
            covers=row["covers"],
        )
    if not categories:
        raise ValueError("the routing list is empty")
    return categories


@lru_cache(maxsize=4)
def load_customers(path: Path | None = None) -> list[Customer]:
    return [
        Customer(r["account_no"], r["name"], r["email"].lower(), r["city"], r["product"])
        for r in _read_csv(path or get_settings().customer_list)
    ]


@lru_cache(maxsize=4)
def load_outage_templates(path: Path | None = None) -> dict[str, str]:
    """{"fi": ..., "en": ..., "sv": ...} from lines like '**FI:** text'."""
    text = (path or get_settings().outage_template).read_text(encoding="utf-8")
    found = re.findall(r"\*\*(FI|EN|SV):\*\*\s*(.+)", text)
    return {lang.lower(): body.strip() for lang, body in found}
