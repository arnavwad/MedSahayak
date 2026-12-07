"""Keeps the Jan Aushadhi (PMBJP) price list up to date on the user's machine.

The app ships with a hand-checked list of common medicines (data/jan_aushadhi.json), so price checks work offline.
When the app starts with internet, this module downloads the full public list (about 2,100 medicines with drug code,
generic name, pack size and MRP) once a week into data/runtime/jan_aushadhi_full.json. Nothing about the user is sent:
it is a plain download of a public web page. Turn it off with JA_AUTO_UPDATE=0 in .env.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from html.parser import HTMLParser

from .alternatives import FULL_PATH

SOURCE_URL = "https://sarkariyojana.com/jan-aushadhi-products-medicines-list-with-price-drug-code/"
MAX_AGE_DAYS = 7


class _Rows(HTMLParser):
    """Collects the text of every table cell, row by row (standard library only, no extra packages)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def parse_rows(html: str) -> list[list]:
    """Rows that look like [drug code, generic name, unit size, MRP, (group)]."""
    p = _Rows()
    p.feed(html)
    out, seen = [], set()
    for cells in p.rows:
        if len(cells) < 4:
            continue
        code, name, unit, mrp = cells[0], cells[1], cells[2], cells[3]
        if not code.isdigit() or not name or code in seen:
            continue
        m = re.search(r"\d+(?:\.\d+)?", mrp.replace(",", ""))
        if not m:
            continue
        seen.add(code)
        out.append([code, name, unit, float(m.group(0)), cells[4] if len(cells) > 4 else ""])
    return out


def cache_age_days() -> float | None:
    if not FULL_PATH.exists():
        return None
    return (time.time() - FULL_PATH.stat().st_mtime) / 86400


def refresh(force: bool = False, timeout: float = 25.0) -> dict:
    """Download the full list if the saved copy is missing or older than a week. Never raises."""
    if os.getenv("JA_AUTO_UPDATE", "1").strip() in {"0", "false", "no", "off"} and not force:
        return {"state": "off"}
    age = cache_age_days()
    if age is not None and age < MAX_AGE_DAYS and not force:
        return {"state": "fresh", "age_days": round(age, 1)}
    try:
        import requests

        r = requests.get(SOURCE_URL, timeout=timeout, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/131.0 Safari/537.36 MedSahayak-student-project",
            "Accept-Language": "en-IN,en;q=0.9"})
        r.raise_for_status()
        rows = parse_rows(r.text)
    except Exception as e:  # no internet, site changed, blocked...: keep the bundled list
        return {"state": "failed", "detail": f"{type(e).__name__}: {str(e)[:160]}"}
    if len(rows) < 500:
        return {"state": "failed", "detail": f"only {len(rows)} rows found; the page layout may have changed"}
    FULL_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = FULL_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps({"source": SOURCE_URL, "as_of": date.today().isoformat(), "fetched_on": date.today().isoformat(),
                               "columns": ["code", "name", "unit", "mrp", "group"], "rows": rows},
                              ensure_ascii=False), encoding="utf-8")
    tmp.replace(FULL_PATH)
    return {"state": "updated", "rows": len(rows)}
