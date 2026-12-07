"""Cheaper medicines with exactly the same salt(s), strength and form.

Two places to look:
  1. other brands in the 2.5 lakh-medicine list (reference prices from that public dataset, about 2022, so they can be
     out of date; the app always says so),
  2. Jan Aushadhi generic medicines (PMBJP, the government scheme) with their official MRP.

"Same" means the same active ingredients, the same strength of each, the same kind of medicine (tablet/capsule, syrup...)
and the same release type (plain or slow-release). Anything less is only shown as "different strength", never as a swap,
and every answer tells the user to check with their doctor or pharmacist before switching.
"""
from __future__ import annotations

import json
import re
import statistics
import threading
from pathlib import Path

from .config import DATA_DIR
from .identify import Identification, MedicineDB

CURATED_PATH = DATA_DIR / "jan_aushadhi.json"
FULL_PATH = DATA_DIR / "runtime" / "jan_aushadhi_full.json"   # downloaded on the user's machine (see jan_aushadhi.py)
KENDRA_URL = "https://janaushadhi.gov.in/"

# Medicines where small differences between brands can matter: always "ask your doctor first", in bold.
NARROW = {
    "levothyroxine", "warfarin", "acenocoumarol", "phenytoin", "carbamazepine", "sodium valproate", "valproic acid",
    "divalproex", "lithium", "digoxin", "tacrolimus", "cyclosporine", "ciclosporin", "theophylline", "lamotrigine",
    "amiodarone", "levetiracetam", "mycophenolate mofetil", "sirolimus", "everolimus", "clozapine", "methotrexate",
}
_ER = {"sr", "er", "xr", "pr", "cr", "xl", "od", "mr", "la", "cd"}
_FORM_GROUP = {"tablet": "oral", "capsule": "oral", "syrup": "liquid", "drops": "drops", "injection": "injection",
               "cream": "skin", "ointment": "skin", "gel": "skin", "inhaler": "inhaler", "powder": "powder"}
_JA_FORMS = [
    ("inhaler", r"inhal|\bmdi\b|rotacap|respule"), ("injection", r"inject|\bvial\b|infusion"),
    ("skin", r"cream|ointment|\bgel\b|lotion"), ("drops", r"eye|ear|nasal"),
    ("liquid", r"syrup|suspension|solution|linctus|elixir|\bdrops?\b"), ("powder", r"granules|sachet|powder"),
    ("oral", r"tablet|capsule|\btabs?\b|\bcaps?\b"),
]
_JA_ER = re.compile(r"prolonged|sustained|extended|controlled|modified[\s-]*release|\b(?:sr|er|pr|xr|cr|xl)\b", re.I)
_JA_DROP = re.compile(
    r"\([^)]*\)|\bper\s*\d*\s*(?:ml|gm|g)\b|/\s*\d*\s*ml\b|\b(?:i\.?p|b\.?p|u\.?s\.?p)\b\.?|"
    r"\b(?:tablets?|capsules?|tabs?|caps?|film[\s-]*coated|gastro[\s-]*resistan(?:t|ce)|enteric[\s-]*coated|"
    r"(?:prolonged|sustained|extended|controlled|modified)[\s-]*release|dispersible|chewable|orally\s+disintegrating|"
    r"oral|suspension|syrup|solution|paediatric|pediatric|drops?|granules|sachets?|injection|inhalation|"
    r"who\s+formula|uncoated|coated|soft\s+gelatin|hard\s+gelatin|bottle)\b",
    re.I,
)
_BY_MOUTH = {"oral", "liquid", "powder"}   # forms a chemist may suggest instead of each other
_CK = re.compile(r"^(?P<k>.+?)\|(?P<v>\d+(?:\.\d+)?)?(?P<u>.*)$")
_PACK = re.compile(r"\bof\s+(\d+(?:\.\d+)?)\s*(ml|gm|g)?\b", re.I)


def form_group(form: str | None) -> str:
    f = (form or "").lower()
    return _FORM_GROUP.get(f, f or "other")


def release_group(release: str | None) -> str:
    return "er" if (release or "").lower() in _ER else ""


def _num(v) -> float | None:
    return None if v is None or v == "" else float(f"{float(v):.6g}")


def _unit(u: str | None) -> str:
    return (u or "").lower().split("/")[0]


def signature(ingredients) -> tuple:
    """The identity of a medicine for swapping: (salt, strength, unit) for every ingredient, sorted."""
    return tuple(sorted((i.key, _num(i.value), _unit(i.unit)) for i in ingredients))


def sig_from_comp_key(comp_key: str) -> tuple:
    out = []
    for part in (comp_key or "").split(" + "):
        m = _CK.match(part.strip())
        if m:
            out.append((m.group("k"), _num(m.group("v")), _unit(m.group("u"))))
    return tuple(sorted(out))


def comp_key_of(ingredients) -> str:
    """Same format as scripts/prepare_medicine_db.py: 'amoxicillin|500.0mg + clavulanic acid|125.0mg'."""
    return " + ".join(sorted(f"{i.key}|{i.value if i.value is not None else ''}{i.unit or ''}" for i in ingredients))


def pack_units(pack: str | None, group: str) -> tuple[float | None, str]:
    """'strip of 15 tablets' -> (15, 'unit'); 'bottle of 100 ml Syrup' -> (100, 'ml'). Other packs: (None, '')."""
    m = _PACK.search(pack or "")
    if not m:
        return None, ""
    n, u = float(m.group(1)), (m.group(2) or "").lower()
    if group == "oral" and not u and n > 0:
        return n, "unit"
    if group in ("liquid", "drops") and u == "ml" and n > 0:
        return n, "ml"
    return None, ""


def ja_units(unit: str, group: str) -> tuple[float | None, str]:
    """Jan Aushadhi unit sizes: "10's" -> (10, 'unit'); "100's in Bottle" -> (100, 'unit'); "60 ml" -> (60, 'ml')."""
    s = (unit or "").lower()
    if group in ("liquid", "drops"):
        m = re.search(r"(\d+(?:\.\d+)?)\s*ml", s)
        return (float(m.group(1)), "ml") if m else (None, "")
    if group == "oral":
        m = re.search(r"(\d+)\s*['’`]?\s*s\b", s) or re.search(r"^\s*(\d+)\s*(?:sachets?|tablets?|capsules?)?\s*$", s)
        return (float(m.group(1)), "unit") if m and float(m.group(1)) > 0 else (None, "")
    return None, ""


def money(x: float | None) -> str:
    if x is None:
        return ""
    return f"₹{x:,.2f}" if x < 100 else f"₹{x:,.0f}"


class Alternatives:
    """Finds same-salt brands and Jan Aushadhi generics for an identified medicine."""

    def __init__(self, db: MedicineDB, curated: Path = CURATED_PATH, full: Path = FULL_PATH):
        self.db = db
        self.curated, self.full = Path(curated), Path(full)
        self._lock = threading.Lock()
        self._ja: list[dict] | None = None
        self._by_sig: dict[tuple, list[dict]] = {}
        self._by_salts: dict[frozenset, list[dict]] = {}
        self._comp_rows: dict[str, list[int]] | None = None
        self.meta: dict = {}

    # ------------------------------------------------------------ data
    def warm(self) -> None:
        """Load everything once (the server calls this in the background at start-up)."""
        self._load_ja()
        self._rows_for("")

    def reload(self) -> None:
        with self._lock:
            self._ja = None
        self._load_ja()

    def parse_ja(self, name: str) -> dict | None:
        """'Metformin 500 mg (Prolonged release) and Glimepiride 1 mg Tablets IP' -> salts, strengths, form, release."""
        low = name.lower()
        if "and others" in low or "other ingredients" in low or "plus other" in low:
            return None  # the list does not say what else is inside: never claim a match
        group = next((g for g, rx in _JA_FORMS if re.search(rx, low)), "oral")
        release = "er" if _JA_ER.search(name) else ""
        clean = re.sub(r"\s+", " ", _JA_DROP.sub(" ", name)).strip(" ,.-")
        ings = self.db.parse_generic(clean)
        if not ings or any(i.value is None for i in ings):
            return None
        return {"sig": signature(ings), "salts": frozenset(i.key for i in ings), "group": group, "release": release,
                "contains": " + ".join(f"{self.db.salt_names.get(i.key, i.name)} {i.strength}" for i in ings)}

    def _load_ja(self) -> None:
        with self._lock:
            if self._ja is not None:
                return
            rows: dict[str, dict] = {}
            for path, src in ((self.curated, "curated"), (self.full, "full")):
                if not path.exists():
                    continue
                try:
                    d = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                for r in d.get("rows", []):
                    try:
                        code, name, unit, mrp = str(r[0]), str(r[1]), str(r[2]), float(r[3])
                    except (IndexError, TypeError, ValueError):
                        continue
                    if mrp > 0 and name:
                        rows[code] = {"code": code, "name": name, "unit": unit, "mrp": mrp, "src": src}
                self.meta[src] = {"as_of": d.get("as_of") or d.get("fetched_on"), "rows": len(d.get("rows", []))}
            items, by_sig, by_salts = [], {}, {}
            for it in rows.values():
                p = self.parse_ja(it["name"])
                if not p:
                    continue
                n, per = ja_units(it["unit"], p["group"])
                it.update(p, count=n, per=per, unit_price=(it["mrp"] / n) if n else None)
                items.append(it)
                by_sig.setdefault(p["sig"], []).append(it)
                by_salts.setdefault(p["salts"], []).append(it)
            self._ja, self._by_sig, self._by_salts = items, by_sig, by_salts
            self.meta["matched"] = len(items)

    def _rows_for(self, comp_key: str) -> list[int]:
        if self._comp_rows is None:
            with self._lock:
                if self._comp_rows is None:
                    self._comp_rows = {k: list(v) for k, v in self.db.df.groupby("comp_key").indices.items()}
        return self._comp_rows.get(comp_key, [])

    @property
    def ja_as_of(self) -> str | None:
        self._load_ja()
        return (self.meta.get("full") or self.meta.get("curated") or {}).get("as_of")

    # ------------------------------------------------------------ search
    def strengths_for(self, ingredients) -> list[str]:
        """No strength given ('paracetamol'): the most common strengths in the list, as names to pick from."""
        salts = sorted(i.key for i in ingredients)
        counts: dict[str, int] = {}
        for ck, rows in (self._comp_rows or {}).items():
            if sorted(k for k, _, _ in sig_from_comp_key(ck)) == salts and all(v is not None for _, v, _ in sig_from_comp_key(ck)):
                counts[ck] = len(rows)
        out = []
        for ck, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:4]:
            parts = []
            for k, v, u in sig_from_comp_key(ck):
                name = self.db.salt_names.get(k, k.title())
                val = f"{v * 1000:g}mcg" if u == "mg" and v and v < 1 else f"{v:g}{u}"
                parts.append(f"{name} {val}")
            out.append(" + ".join(parts))
        return out

    def find(self, ident: Identification, query: str = "") -> dict:
        """Everything the price card needs for one identified medicine."""
        self._load_ja()
        if not ident.found:
            return {"found": False, "query": query}
        if any(i.value is None for i in ident.ingredients):
            self._rows_for("")
            return {"found": True, "query": query, "need_strength": True, "contains": ident.composition_label(),
                    "options": self.strengths_for(ident.ingredients)}
        df = self.db.df
        group, rel = form_group(ident.form or "tablet"), release_group(ident.release)
        sig = signature(ident.ingredients)
        salts = frozenset(i.key for i in ident.ingredients)

        # this medicine's own reference price (brands only)
        own = None
        if ident.status == "brand" and ident.product_name:
            from .identify import brand_key

            for r in self.db.key_rows.get(brand_key(ident.product_name)[0], []):
                if df.at[r, "name"] == ident.product_name and (not ident.pack or df.at[r, "pack"] == ident.pack):
                    price = float(df.at[r, "price_ref_2022"] or 0)
                    n, per = pack_units(df.at[r, "pack"], group)
                    own = {"price": price or None, "pack": df.at[r, "pack"], "unit_price": (price / n) if price and n else None,
                           "per": per}
                    break

        # other brands: same composition, same kind, same release type, still sold
        best: dict[str, dict] = {}
        for r in self._rows_for(comp_key_of(ident.ingredients)):
            if bool(df.at[r, "discontinued"]) or form_group(df.at[r, "form"]) != group or release_group(df.at[r, "release"]) != rel:
                continue
            price = float(df.at[r, "price_ref_2022"] or 0)
            n, per = pack_units(df.at[r, "pack"], group)
            if price <= 0 or not n:
                continue
            item = {"name": df.at[r, "name"], "maker": df.at[r, "manufacturer"], "pack": df.at[r, "pack"], "price": price,
                    "unit_price": price / n, "per": per}
            if item["name"] == ident.product_name:
                continue
            if item["name"] not in best or item["unit_price"] < best[item["name"]]["unit_price"]:
                best[item["name"]] = item
        brands = sorted(best.values(), key=lambda x: x["unit_price"])
        unit_prices = [b["unit_price"] for b in brands]
        ref = (own or {}).get("unit_price") or (statistics.median(unit_prices) if unit_prices else None)

        def pct(x):
            return int(round(100 * (1 - x / ref))) if ref and x and x < ref else 0

        ja, ja_check = [], []
        for it in self._by_sig.get(sig, []):
            if it["group"] != group:
                continue
            entry = {k: it[k] for k in ("code", "name", "unit", "mrp", "unit_price", "per")}
            entry["saving_pct"] = pct(it["unit_price"])
            (ja if it["release"] == rel else ja_check).append(entry)
        for e in ja_check:
            e["check"] = "release"
        other = [{k: it[k] for k in ("code", "name", "unit", "mrp")} for it in self._by_salts.get(salts, [])
                 if it["sig"] != sig and it["group"] == group][:3]
        other_form = [{k: it[k] for k in ("code", "name", "unit", "mrp")} for it in self._by_sig.get(sig, [])
                      if it["group"] != group and it["group"] in _BY_MOUTH and group in _BY_MOUTH][:2]
        # traffic light: green = exact swap, yellow = close but the chemist must check, red = nothing in the list
        close = ([dict(e, why="release") for e in ja_check] + [dict(o, why="strength") for o in other]
                 + [dict(o, why="form") for o in other_form])[:4]
        status = "green" if ja else ("yellow" if close else "red")
        for b in brands:
            b["saving_pct"] = pct(b["unit_price"])
        return {
            "found": True, "query": query,
            "medicine": {"name": ident.product_name or ident.composition_label(), "is_brand": ident.status == "brand",
                         "maker": ident.manufacturer, "contains": ident.composition_label(), "form": ident.form, **(own or {})},
            "group": group, "per": "ml" if group in ("liquid", "drops") else ("unit" if group == "oral" else ""),
            "jan_aushadhi": sorted(ja, key=lambda x: x["unit_price"] or 9e9) + ja_check,
            "ja_other_strengths": other,
            "ja_status": status, "ja_close": close,
            "brands": brands[:5], "n_brands": len(brands),
            "brand_range": [min(unit_prices), statistics.median(unit_prices), max(unit_prices)] if unit_prices else None,
            "ref_unit_price": ref, "narrow": sorted(salts & NARROW),
            "ja_as_of": self.ja_as_of, "kendra_url": KENDRA_URL,
        }

    # ------------------------------------------------------------ words
    def summary(self, r: dict, lang: str = "en") -> str:
        """One or two plain sentences about a price card (used when the AI is off, and as a fact for the AI)."""
        if not r.get("found"):
            return {"en": "I couldn't find **{q}** in the medicine list.", "hi": "**{q}** दवाओं की सूची में नहीं मिली।",
                    "mr": "**{q}** औषधांच्या यादीत सापडले नाही."}[lang].format(q=r.get("query", ""))
        if r.get("need_strength"):
            return {"en": "Which strength of **{c}**? Prices depend on it, so pick one below.",
                    "hi": "**{c}** की कौन-सी ताक़त (strength)? क़ीमत उसी पर निर्भर है, नीचे से चुनें।",
                    "mr": "**{c}** ची कोणती ताकद (strength)? किंमत त्यावर अवलंबून आहे, खाली निवडा."}[lang].format(c=r["contains"])
        unit = {"unit": {"en": "per tablet", "hi": "प्रति गोली", "mr": "प्रति गोळी"},
                "ml": {"en": "per ml", "hi": "प्रति ml", "mr": "प्रति ml"}}.get(r["per"], {"en": "", "hi": "", "mr": ""})[lang]
        ja = [j for j in r["jan_aushadhi"] if not j.get("check")]
        parts = []
        if ja and ja[0]["unit_price"]:
            j = ja[0]
            s = {"en": "Jan Aushadhi sells the same medicine (**{n}**) at **{p} {u}**",
                 "hi": "जन औषधि केंद्र पर यही दवा (**{n}**) **{p} {u}** में मिलती है",
                 "mr": "जन औषधी केंद्रात हेच औषध (**{n}**) **{p} {u}** मध्ये मिळते"}[lang].format(n=j["name"], p=money(j["unit_price"]), u=unit)
            if j.get("saving_pct", 0) >= 5:
                s += {"en": ", about **{x}% less**", "hi": ", लगभग **{x}% कम**", "mr": ", सुमारे **{x}% कमी**"}[lang].format(x=j["saving_pct"])
            parts.append(s + ".")
        elif r.get("ja_status") == "yellow":
            c = r["ja_close"][0]
            why = {"release": {"en": "the slow-release type may differ", "hi": "धीरे असर (release) का प्रकार अलग हो सकता है",
                               "mr": "हळू परिणामाचा (release) प्रकार वेगळा असू शकतो"},
                   "strength": {"en": "the strength is different", "hi": "ताक़त अलग है", "mr": "ताकद वेगळी आहे"},
                   "form": {"en": "it is a different form", "hi": "रूप अलग है", "mr": "स्वरूप वेगळे आहे"}}[c["why"]][lang]
            parts.append({"en": "Jan Aushadhi has a close match (**{n}**), but {w}. Show it to the chemist before buying.",
                          "hi": "जन औषधि में मिलती-जुलती दवा है (**{n}**), लेकिन {w}। ख़रीदने से पहले केमिस्ट को दिखाएँ।",
                          "mr": "जन औषधीमध्ये जवळचे औषध आहे (**{n}**), पण {w}. खरेदीपूर्वी केमिस्टला दाखवा."}[lang].format(n=c["name"], w=why))
        else:
            parts.append({"en": "This medicine is not in the Jan Aushadhi list I have. Ask at the Kendra, or compare the brands below.",
                          "hi": "यह दवा मेरी जन औषधि सूची में नहीं है। केंद्र पर पूछें, या नीचे के ब्रांड देखें।",
                          "mr": "हे औषध माझ्या जन औषधी यादीत नाही. केंद्रात विचारा, किंवा खालील ब्रँड पाहा."}[lang])
        if r["brands"]:
            b = r["brands"][0]
            parts.append({"en": "{k} other brands have the same salt and strength; the lowest listed is **{n}** at {p} {u}.",
                          "hi": "{k} और ब्रांड में यही साल्ट और ताक़त है; सबसे सस्ता **{n}** — {p} {u}।",
                          "mr": "{k} इतर ब्रँडमध्ये हेच सॉल्ट आणि ताकद आहे; सर्वात स्वस्त **{n}** — {p} {u}."}[lang].format(
                k=r["n_brands"], n=b["name"], p=money(b["unit_price"]), u=unit))
        if r["narrow"]:
            parts.append({"en": "**For this medicine, switch brands only if your doctor agrees.**",
                          "hi": "**इस दवा का ब्रांड केवल डॉक्टर की सहमति से बदलें।**",
                          "mr": "**या औषधाचा ब्रँड फक्त डॉक्टरांच्या संमतीनेच बदला.**"}[lang])
        else:
            parts.append({"en": "Ask your doctor or pharmacist before switching.",
                          "hi": "बदलने से पहले डॉक्टर या फ़ार्मासिस्ट से पूछें।",
                          "mr": "बदलण्यापूर्वी डॉक्टर किंवा फार्मासिस्टला विचारा."}[lang])
        return " ".join(parts)

    def for_ai(self, r: dict) -> dict:
        """A short version of a price card for the language model."""
        if not r.get("found") or r.get("need_strength"):
            return {k: r.get(k) for k in ("found", "query", "need_strength", "contains", "options") if r.get(k) is not None}
        m = r["medicine"]
        return {
            "medicine": m["name"], "contains": m["contains"], "price_per": r["per"] or "pack",
            "this_brand_price": money(m.get("unit_price")) or None,
            "jan_aushadhi_match": {"green": "exact (same salts, strength and form)",
                                   "yellow": "close only: the chemist must check before any switch",
                                   "red": "none in the list"}[r.get("ja_status", "red")],
            "jan_aushadhi_close": [{"name": c["name"], "differs_in": c["why"], "mrp": money(c["mrp"]), "pack": c["unit"]}
                                   for c in r.get("ja_close", [])],
            "jan_aushadhi_same_medicine": [{"name": j["name"], "pack": j["unit"], "mrp": money(j["mrp"]),
                                            "per_unit": money(j["unit_price"]), "saving_percent": j["saving_pct"],
                                            "check": j.get("check")} for j in r["jan_aushadhi"][:2]],
            "jan_aushadhi_other_strengths_not_a_swap": [j["name"] for j in r["ja_other_strengths"]],
            "cheapest_other_brands": [{"name": b["name"], "per_unit": money(b["unit_price"]), "saving_percent": b["saving_pct"]}
                                      for b in r["brands"][:3]],
            "number_of_same_salt_brands": r["n_brands"],
            "narrow_therapeutic_index": bool(r["narrow"]),
            "price_notes": "Brand prices are reference prices from a public dataset (about 2022) and may be out of date. "
                           f"Jan Aushadhi MRPs are from the PMBJP list ({r['ja_as_of']}). Prices on the pack decide.",
            "shown_to_user": "a price comparison card",
        }
