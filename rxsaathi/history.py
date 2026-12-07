"""History of past uses — OFF by default, and stored ONLY in the user's own browser.

The app server never saves it. The page keeps it in the browser's own storage
(localStorage) on the user's device. We save no photos and no names: just the date,
the medicines found, their ingredients, what they are for and how to take them.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
MAX_ENTRIES = 50


def make_entry(analysis: dict, cards: list[dict]) -> dict:
    meds = []
    for c in cards:
        if c.get("status") == "unclear":
            continue
        meds.append({
            "label": c.get("title"),
            "salts": c.get("salt_keys", []),
            "contains": c.get("contains", []),
            "used_for": c.get("used_for_en", ""),
            "how_to_take": c.get("how_to_take_en", ""),
        })
    return {
        "id": uuid.uuid4().hex[:10],
        "date": datetime.now(IST).strftime("%d %b %Y, %I:%M %p"),
        "kind": analysis.get("kind", "prescription"),
        "medicines": meds,
        "alerts": [a.get("code") for a in analysis.get("alerts", [])],
    }


def add_entry(history: list | None, entry: dict) -> list:
    items = list(history or [])
    items.insert(0, entry)
    return items[:MAX_ENTRIES]


def delete_entry(history: list | None, entry_id: str) -> list:
    return [h for h in (history or []) if h.get("id") != entry_id]


def salts_index(history: list | None) -> dict[str, list[str]]:
    """salt -> ['Dolo 650 Tablet (02 Dec 2026)', ...] for repeat-medicine checks."""
    idx: dict[str, list[str]] = {}
    for h in history or []:
        day = (h.get("date") or "").split(",")[0]
        for m in h.get("medicines", []):
            for s in m.get("salts", []):
                idx.setdefault(s, []).append(f"{m.get('label')} ({day})")
    return idx
