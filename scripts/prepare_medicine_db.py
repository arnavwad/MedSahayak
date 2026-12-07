"""Build data/medicines.parquet from the open Indian Medicine Dataset.

Source: https://github.com/junioralive/Indian-Medicine-Dataset (MIT licence, 253,973 products).
Prices in that dataset are old reference values (circa 2022-23); MedSahayak does NOT show them
as current prices. We use it to answer "what is this tablet?" (brand -> ingredients).

Run once (needs internet the first time, ~45 MB download):
    python scripts/prepare_medicine_db.py
Or point it at a CSV you already downloaded:
    python scripts/prepare_medicine_db.py --csv path/to/updated_indian_medicine_data.csv
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from rxsaathi.identify import (  # noqa: E402
    brand_key,
    clean_salt_name,
    parse_strength,
    split_composition,
    strip_salt_form,
)

URL = "https://raw.githubusercontent.com/junioralive/Indian-Medicine-Dataset/main/DATA/updated_indian_medicine_data.csv"
OUT = ROOT / "data" / "medicines.parquet"
RAW_DIR = ROOT / "data" / "raw"


def download(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1_000_000:
        print(f"Using cached {dest}")
        return dest
    print(f"Downloading {URL} ...")
    urllib.request.urlretrieve(URL, dest)
    print(f"Saved {dest} ({dest.stat().st_size/1e6:.1f} MB)")
    return dest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, help="Path to updated_indian_medicine_data.csv (skips download)")
    args = ap.parse_args()
    t0 = time.time()
    csv_path = args.csv or download(RAW_DIR / "updated_indian_medicine_data.csv")

    cols = ["name", "price", "Is_discontinued", "manufacturer_name", "pack_size_label",
            "short_composition1", "short_composition2", "salt_composition"]
    df = pd.read_csv(csv_path, dtype=str, usecols=lambda c: c in cols or c == "price(₹)")
    if "price(₹)" in df.columns:
        df = df.rename(columns={"price(₹)": "price"})
    print(f"Read {len(df):,} rows")

    # 1) collect raw ingredient names, so 'atorvastatin calcium' can collapse to 'atorvastatin'
    def raw_ings(row) -> list[tuple[str, str | None]]:
        full = row.get("salt_composition")
        if isinstance(full, str) and full.strip():
            return split_composition(full)
        parts = []
        for c in ("short_composition1", "short_composition2"):
            v = row.get(c)
            if isinstance(v, str) and v.strip():
                parts += split_composition(v)
        return parts

    records = df.to_dict("records")
    parsed = [raw_ings(r) for r in records]
    counts = Counter(clean_salt_name(n) for ings in parsed for n, _ in ings)
    known = {k for k, c in counts.items() if c >= 3}

    out_rows = []
    for r, ings in zip(records, parsed):
        key, form, release = brand_key(r["name"])
        items = []
        for n, strength in ings:
            k = strip_salt_form(clean_salt_name(n), known)
            if not k:
                continue
            val, unit = parse_strength(strength)
            display = n.strip()
            items.append([k, display, (strength or "").replace(" ", "") or None, val, unit])
        comp_key = " + ".join(sorted(f"{i[0]}|{i[3] or ''}{i[4] or ''}" for i in items))
        try:
            price = float(r.get("price") or "nan")
        except ValueError:
            price = float("nan")
        out_rows.append({
            "name": r["name"],
            "key": key,
            "manufacturer": (r.get("manufacturer_name") or "").strip(),
            "price_ref_2022": price,
            "discontinued": str(r.get("Is_discontinued", "")).strip().upper() == "TRUE",
            "pack": (r.get("pack_size_label") or "").strip(),
            "form": form or "",
            "release": release or "",
            "ingredients": json.dumps(items, ensure_ascii=False),
            "comp_key": comp_key,
            "n_ingredients": len(items),
        })

    out = pd.DataFrame(out_rows)
    out = out[out["n_ingredients"] > 0].reset_index(drop=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT, index=False, compression="zstd")
    print(f"Wrote {OUT} — {len(out):,} products, {out['key'].nunique():,} brand names, "
          f"{OUT.stat().st_size/1e6:.1f} MB in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
