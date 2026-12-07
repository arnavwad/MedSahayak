"""Checked medicine facts ("what it is used for") with sources.

1. data/drug_kb.json — plain-language facts we checked against NHS / MedlinePlus /
   NIH pages, with links. This is the primary source.
2. Optional: the official US FDA drug label (openFDA, public domain) for ingredients
   not in our list. Shown with a link and clearly labelled.
3. Otherwise we say "we don't know" — we never let the AI invent what a medicine is for.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .config import DRUG_KB_PATH


class KnowledgeBase:
    def __init__(self, path: Path | str = DRUG_KB_PATH):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.checked_on = data.get("checked_on")
        self.entries: dict[str, dict] = {}
        self.alias: dict[str, str] = {}
        self.combos: list[dict] = []
        for e in data["entries"]:
            self.entries[e["key"]] = e
            for a in [e["key"], *e.get("aliases", [])]:
                self.alias[a.lower()] = e["key"]
            if e.get("components"):
                self.combos.append(e)

    def lookup(self, salt_key: str) -> dict | None:
        k = self.alias.get((salt_key or "").lower())
        return self.entries.get(k) if k else None

    def facts_for(self, salt_keys: list[str]) -> list[dict]:
        """Return one fact card per ingredient (combination entries cover several)."""
        remaining = list(dict.fromkeys(salt_keys))
        out: list[dict] = []
        for combo in self.combos:
            comps = set(combo["components"])
            if comps <= set(remaining):
                out.append({"entry": combo, "covers": sorted(comps), "source": "kb"})
                remaining = [k for k in remaining if k not in comps]
        for k in remaining:
            e = self.lookup(k)
            out.append({"entry": e, "covers": [k], "source": "kb" if e else "missing"})
        return out

    def class_group(self, salt_key: str) -> str | None:
        e = self.lookup(salt_key)
        return e.get("class_group") if e else None

    @staticmethod
    def text(entry: dict | None, field: str, lang: str = "en") -> str | None:
        if not entry:
            return None
        v = entry.get(field)
        if isinstance(v, dict):
            return v.get(lang) or v.get("en")
        return v


@lru_cache(maxsize=1)
def get_kb() -> KnowledgeBase:
    return KnowledgeBase()


# ------------------------------------------------------------ openFDA (optional)
_OPENFDA_NAME = {"paracetamol": "acetaminophen", "salbutamol": "albuterol", "glibenclamide": "glyburide"}


@lru_cache(maxsize=256)
def fetch_openfda_label(salt_key: str, timeout: float = 6.0) -> dict | None:
    """Look up the official US FDA label for a generic name. Returns None on any problem.

    Public-domain data from https://open.fda.gov. Only used when ENABLE_OPENFDA=1 and
    the ingredient is not in our checked list. Results are cached in memory only.
    """
    import requests

    name = _OPENFDA_NAME.get(salt_key, salt_key)
    if not re.fullmatch(r"[a-z0-9 \-]{3,60}", name):
        return None
    url = "https://api.fda.gov/drug/label.json"
    params = {"search": f'openfda.generic_name:"{name}"', "limit": 1}
    try:
        r = requests.get(url, params=params, timeout=timeout)
        if r.status_code != 200:
            return None
        results = r.json().get("results") or []
        if not results:
            return None
        lab = results[0]

        def first(field: str, limit: int = 900) -> str | None:
            v = lab.get(field)
            if isinstance(v, list) and v:
                txt = re.sub(r"\s+", " ", v[0]).strip()
                return txt[:limit]
            return None

        set_id = lab.get("set_id")
        return {
            "key": salt_key,
            "indications": first("indications_and_usage"),
            "warnings": first("warnings_and_cautions") or first("warnings"),
            "adverse": first("adverse_reactions", 600),
            "source": {
                "title": f"US FDA drug label for {name} (openFDA)",
                "url": f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={set_id}" if set_id else "https://open.fda.gov/apis/drug/label/",
                "publisher": "U.S. Food and Drug Administration",
            },
        }
    except Exception:
        return None
