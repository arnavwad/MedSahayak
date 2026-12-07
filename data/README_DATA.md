# Data in this folder

| File | What | Source / how to rebuild |
|---|---|---|
| `medicines.parquet` | 252,473 Indian medicine products: brand name, manufacturer, pack, form, **active ingredients + strengths** | Built from the open *Indian Medicine Dataset* (github.com/junioralive/Indian-Medicine-Dataset, MIT licence, © 2024 JuniorAlive; licence text in `LICENSE-Indian-Medicine-Dataset.txt`) by `python scripts/prepare_medicine_db.py` |
| `drug_kb.json` | 24 checked plain-language fact cards ("what it is", "used for", key warning in EN/HI/MR; tips, side effects, warnings in EN) with source links | Edit `scripts/_kb_source.py`, then `python scripts/_kb_source.py` |
| `jan_aushadhi.json` | 131 common Jan Aushadhi (PMBJP) generic medicines: drug code, generic name, pack size, MRP | Public PMBJP product list (BPPI), as republished at sarkariyojana.com (page dated 30 Aug 2026). With internet the app also saves the full list (~2,100 medicines) to `runtime/jan_aushadhi_full.json` once a week (`rxsaathi/jan_aushadhi.py`) |
| `medicines_extra.json` | Popular brands missing from the open dataset, checked by hand (e.g. **1-AL 5mg Tablet** = levocetirizine 5 mg, FDC Ltd). Loaded on top of `medicines.parquet` | Add a row with name, maker, pack, form and ingredients, plus the page you checked it on |
| `demo_cache.json` | Saved readings of the **synthetic** sample images, matched by a perceptual fingerprint, so the demo works without internet | `python scripts/make_samples.py` |

## Known data limitations
- The medicine dataset is a community dataset. Its prices (~2022–23) are shown only as labelled *reference prices* when comparing same-salt brands. It may have errors (for example, one vitamin-D injection is listed with the wrong ingredient name) and is missing some brands (for example Shelcal). The app treats it as *evidence*, shows a confidence level, and lets the user confirm against the strip.
- For about 7,500 combination products the full ingredient list was available. For the rest, at most 2 ingredients are listed, so 2-ingredient combinations carry a "check the strip label" note.
- The fact cards are written from UK/US public sources. Indian labels can differ (brands, strengths, approved uses). Have a pharmacist review the cards before real-world use.

## Adding a medicine to the checked facts
1. Find the NHS (nhs.uk/medicines) or MedlinePlus page for the ingredient.
2. Add an entry in `scripts/_kb_source.py`. Use plain words, no copied paragraphs, and include the source link.
3. Ask a native speaker to write the Hindi/Marathi `names`, `cls`, `used_for` and `key_warning`.
4. Run `python scripts/_kb_source.py`, then `pytest -q`.
