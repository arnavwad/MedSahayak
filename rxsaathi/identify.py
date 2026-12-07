"""Identify a tablet: brand name -> active ingredients (the "salt") + strength.

The answer comes from a real database of 2.5 lakh Indian medicines
(open dataset, see data/README_DATA.md) — never from the AI's memory.
Fuzzy matching (rapidfuzz) tolerates small reading mistakes like
"Dolo-650", "dolo650" or "Pantocid40".
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

from .config import DATA_DIR, MEDICINE_DB_PATH

EXTRA_PATH = DATA_DIR / "medicines_extra.json"   # checked brands missing from the open dataset (e.g. 1-AL)
_NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
                 "nine": "9", "ten": "10"}

# ----------------------------------------------------------- normalisation
SALT_SYNONYMS = {
    "amoxycillin": "amoxicillin",
    "acetaminophen": "paracetamol",
    "acetylsalicylic acid": "aspirin",
    "vitamin d3": "cholecalciferol",
    "vit d3": "cholecalciferol",
    "vitamin d 3": "cholecalciferol",
    "colecalciferol": "cholecalciferol",
    "thyroxine": "levothyroxine",
    "l thyroxine": "levothyroxine",
    "albuterol": "salbutamol",
    "glyburide": "glibenclamide",
    "clavulanate": "clavulanic acid",
    "potassium clavulanate": "clavulanic acid",
    "elemental calcium": "calcium",
    "calcium elemental": "calcium",
    # spellings used on Indian labels and in the Jan Aushadhi list
    "cetrizine": "cetirizine",
    "levocetrizine": "levocetirizine",
    "frusemide": "furosemide",
    "torsemide": "torasemide",
    "aciclovir": "acyclovir",
    "etophylline": "etofylline",
    "etophyllin": "etofylline",
    "hctz": "hydrochlorothiazide",
    "chlorphenamine": "chlorpheniramine",
    "levo thyroxine": "levothyroxine",
}
SALT_FORM_SUFFIXES = {
    "hydrochloride", "hcl", "dihydrochloride", "sodium", "potassium", "besylate", "besilate", "maleate",
    "succinate", "tartrate", "mesylate", "mesilate", "fumarate", "bitartrate", "monohydrate", "trihydrate",
    "dihydrate", "hydrobromide", "sulphate", "sulfate", "acetate", "magnesium", "calcium", "diethylamine",
    "phosphate", "hemihydrate", "hyclate", "lactate", "disodium", "ip", "bp", "usp", "oxalate", "proxetil",
    "axetil", "decanoate", "propionate", "dipropionate", "furoate", "valerate", "medoxomil", "hydrate",
}
# Common medicines whose salt form can always be dropped ("metoprolol succinate" -> "metoprolol")
BASE_DRUGS = {
    "metoprolol", "chlorpheniramine", "escitalopram", "cefpodoxime", "cefuroxime", "losartan", "montelukast",
    "levocetirizine", "cetirizine", "ondansetron", "diclofenac", "rabeprazole", "esomeprazole", "pantoprazole",
    "atorvastatin", "rosuvastatin", "amlodipine", "metformin", "sertraline", "fluoxetine", "olmesartan",
    "bisoprolol", "propranolol", "doxycycline", "tramadol", "levothyroxine", "fexofenadine", "clopidogrel",
    "telmisartan", "glimepiride", "gliclazide", "sitagliptin", "vildagliptin", "teneligliptin", "dapagliflozin",
}
FORM_WORDS = {
    "tablet": "tablet", "tablets": "tablet", "tab": "tablet", "tabs": "tablet",
    "capsule": "capsule", "capsules": "capsule", "cap": "capsule", "caps": "capsule", "softgel": "capsule",
    "syrup": "syrup", "suspension": "syrup", "syp": "syrup", "syr": "syrup", "elixir": "syrup", "linctus": "syrup",
    "injection": "injection", "inj": "injection", "infusion": "injection", "vial": "injection",
    "gel": "gel", "cream": "cream", "ointment": "ointment", "oint": "ointment", "lotion": "cream",
    "drops": "drops", "drop": "drops",
    "inhaler": "inhaler", "rotacap": "inhaler", "rotacaps": "inhaler", "respules": "inhaler", "transcaps": "inhaler",
    "spray": "other", "solution": "syrup", "powder": "powder", "sachet": "powder", "granules": "powder",
    "soap": "other", "shampoo": "other", "suppository": "other", "kit": "other", "patch": "other",
    "mouthwash": "other", "paste": "other", "dusting": "other", "facewash": "other",
}
RELEASE_WORDS = {"sr", "er", "xr", "pr", "mr", "cr", "dr", "xl", "la", "cd", "od", "ec"}
LEADING_PREFIX = re.compile(r"^(?:tab|tabs|tablet|cap|caps|capsule|syp|syr|syrup|inj|injection|oint|t|c)\b\.?\s*", re.I)
UNIT_AFTER_NUMBER = re.compile(r"(\d+(?:\.\d+)?)\s*(?:mg|mcg|µg|gm|g|iu|ml)\b", re.I)
STRENGTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|µg|gm|g|iu|%|ml|units?|lac|million)?", re.I)
ING_RE = re.compile(r"^\s*(?P<name>[^()]+?)\s*(?:\((?P<strength>[^)]*)\))?\s*$")


def clean_salt_name(name: str) -> str:
    n = (name or "").lower().strip()
    n = re.sub(r"\b(?:ip|bp|usp|eq\.?|equivalent to|as)\b", " ", n)
    n = re.sub(r"[^a-z0-9 ]+", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    return SALT_SYNONYMS.get(n, n)


def strip_salt_form(key: str, known_bases: set[str]) -> str:
    """'atorvastatin calcium' -> 'atorvastatin' (only if 'atorvastatin' is a known ingredient)."""
    words = key.split()
    while len(words) > 1 and words[-1] in SALT_FORM_SUFFIXES:
        base = " ".join(words[:-1])
        if base in known_bases or base in BASE_DRUGS or SALT_SYNONYMS.get(base) in known_bases:
            words = words[:-1]
        else:
            break
    out = " ".join(words)
    return SALT_SYNONYMS.get(out, out)


def parse_strength(text: str | None) -> tuple[float | None, str | None]:
    """'650mg' -> (650.0, 'mg'); '1g' -> (1000.0, 'mg'); '30mg/5ml' -> (30.0, 'mg/5ml'); '1000IU' -> (1000.0, 'iu')."""
    if not text:
        return None, None
    t = text.lower().replace(" ", "")
    m = re.match(r"(\d+(?:\.\d+)?)(mg|mcg|µg|gm|g|iu|%|ml|units?|lac|million)?(/.*)?", t)
    if not m:
        return None, None
    val = float(m.group(1))
    unit = (m.group(2) or "").replace("µg", "mcg")
    if unit in {"g", "gm"}:
        val, unit = val * 1000, "mg"
    elif unit == "mcg":
        val, unit = val / 1000, "mg"
    elif unit.startswith("unit"):
        unit = "iu"
    per = m.group(3) or ""
    return val, (unit + per) if (unit or per) else None


def split_composition(text: str | None) -> list[tuple[str, str | None]]:
    """'Amoxycillin (500mg) + Clavulanic Acid (125mg)' -> [('Amoxycillin','500mg'), ('Clavulanic Acid','125mg')]"""
    if not text:
        return []
    out = []
    for part in re.split(r"\s*\+\s*", str(text)):
        part = part.strip()
        if not part:
            continue
        m = ING_RE.match(part)
        if m:
            out.append((m.group("name").strip(), (m.group("strength") or "").strip() or None))
    return out


def brand_key(name: str) -> tuple[str, str | None, str | None]:
    """'Dolo 650 Tablet' -> ('dolo 650', 'tablet', None); 'Gemer 1 Tablet PR' -> ('gemer 1', 'tablet', 'pr')."""
    n = (name or "").lower()
    n = LEADING_PREFIX.sub("", n)
    n = n.replace("&", " ").replace("+", " ")
    n = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", n)  # dolo650 -> dolo 650
    n = re.sub(r"[^a-z0-9. ]+", " ", n)
    n = UNIT_AFTER_NUMBER.sub(r"\1", n)
    tokens = [tok.strip(".") for tok in n.split() if tok.strip(".")]
    form = release = None
    key_tokens: list[str] = []
    for i, tok in enumerate(tokens):
        if tok in FORM_WORDS and i > 0:
            form = FORM_WORDS[tok]
            rest = tokens[i + 1:]
            release = next((r for r in rest if r in RELEASE_WORDS), None)
            break
        key_tokens.append(tok)
    if release is None:
        release = next((r for r in key_tokens if r in RELEASE_WORDS), None)
    key_tokens = [t for t in key_tokens if t not in {"mg", "mcg", "ml", "iu", "gm"}]
    return " ".join(key_tokens).strip(), form, release


def numbers_in(text: str) -> set[str]:
    return {re.sub(r"\.0+$", "", m) for m in re.findall(r"\d+(?:\.\d+)?", text or "")}


# ------------------------------------------------------------- data classes
@dataclass
class Ingredient:
    key: str
    name: str
    strength: str | None = None
    value: float | None = None
    unit: str | None = None

    def label(self) -> str:
        return f"{self.name} {self.strength}" if self.strength else self.name


@dataclass
class Identification:
    query: str
    status: str  # brand | generic | ambiguous | not_found
    product_name: str | None = None
    manufacturer: str | None = None
    form: str | None = None
    release: str | None = None
    pack: str | None = None
    ingredients: list[Ingredient] = field(default_factory=list)
    confidence: float = 0.0
    method: str = ""
    alternatives: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    source: str = "Indian Medicine Dataset (github.com/junioralive/Indian-Medicine-Dataset, MIT)"

    @property
    def found(self) -> bool:
        return self.status in {"brand", "generic"} and bool(self.ingredients)

    @property
    def salt_keys(self) -> list[str]:
        return [i.key for i in self.ingredients]

    def composition_label(self) -> str:
        return " + ".join(i.label() for i in self.ingredients)

    def confidence_level(self) -> str:
        if not self.found:
            return "low"
        return "high" if self.confidence >= 0.9 else "medium" if self.confidence >= 0.75 else "low"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Identification":
        d = dict(d)
        d["ingredients"] = [Ingredient(**i) for i in d.get("ingredients", [])]
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


# ---------------------------------------------------------------- database
_ORAL_FORMS = ("tablet", "capsule")


class MedicineDB:
    """Loads data/medicines.parquet (built by scripts/prepare_medicine_db.py)."""

    def __init__(self, path: Path | str = MEDICINE_DB_PATH):
        import pandas as pd  # imported here so the rest of the package loads fast

        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(
                f"{self.path} not found. Run:  python scripts/prepare_medicine_db.py"
            )
        df = pd.read_parquet(self.path)
        extra = self._extra_rows(df.columns)
        if extra is not None:
            df = pd.concat([df, extra], ignore_index=True)
        self.df = df
        self.key_rows: dict[str, list[int]] = {}
        for idx, key in enumerate(df["key"].tolist()):
            if key:
                self.key_rows.setdefault(key, []).append(idx)
        self.keys = list(self.key_rows.keys())
        self.sorted_keys = sorted(self.keys)
        # ingredient vocabulary (for typed generic names like "paracetamol 650")
        self.salt_names: dict[str, str] = {}
        for ings in df["ingredients"].tolist():
            for ing in json.loads(ings):
                self.salt_names.setdefault(ing[0], ing[1])
        self.salt_keys = list(self.salt_names.keys())

    @staticmethod
    def _extra_rows(columns):
        """Hand-checked brands that the open dataset lacks, in the same columns as medicines.parquet."""
        import pandas as pd

        try:
            rows = json.loads(EXTRA_PATH.read_text(encoding="utf-8")).get("rows", [])
        except (OSError, ValueError):
            return None
        out = []
        for r in rows:
            key, form, release = brand_key(r["name"])
            ings = r["ingredients"]
            out.append({
                "name": r["name"], "key": key, "manufacturer": r.get("manufacturer") or "", "price_ref_2022": 0.0,
                "discontinued": False, "pack": r.get("pack") or "", "form": r.get("form") or form or "",
                "release": release or "", "ingredients": json.dumps(ings),
                "comp_key": " + ".join(sorted(f"{i[0]}|{i[3] or ''}{i[4] or ''}" for i in ings)), "n_ingredients": len(ings),
            })
        return pd.DataFrame(out, columns=list(columns)) if out else None

    # ------------------------------------------------------------ helpers
    def _row_ingredients(self, idx: int) -> list[Ingredient]:
        raw = json.loads(self.df.at[idx, "ingredients"])
        return [Ingredient(key=k, name=n, strength=s, value=v, unit=u) for k, n, s, v, u in raw]

    def _salt_set(self, idx: int) -> frozenset:
        return frozenset(i[0] for i in json.loads(self.df.at[idx, "ingredients"]))

    def _pick_row(self, rows: list[int], form: str | None) -> int:
        """Prefer: not discontinued, matching form (tablet/capsule by default), most common composition."""
        active = [r for r in rows if not bool(self.df.at[r, "discontinued"])] or rows
        want = (form,) if form else _ORAL_FORMS
        preferred = [r for r in active if self.df.at[r, "form"] in want] or active
        counts: dict[str, int] = {}
        for r in preferred:
            counts[self.df.at[r, "comp_key"]] = counts.get(self.df.at[r, "comp_key"], 0) + 1
        return max(preferred, key=lambda r: counts[self.df.at[r, "comp_key"]])

    def _prefix_keys(self, key: str, limit: int = 40) -> list[str]:
        import bisect

        prefix = key + " "
        i = bisect.bisect_left(self.sorted_keys, prefix)
        out = []
        while i < len(self.sorted_keys) and self.sorted_keys[i].startswith(prefix) and len(out) < limit:
            out.append(self.sorted_keys[i])
            i += 1
        return out

    def _result_from_row(self, query: str, idx: int, status: str, conf: float, method: str) -> Identification:
        r = self.df.loc[idx]
        return Identification(
            query=query,
            status=status,
            product_name=r["name"],
            manufacturer=r["manufacturer"],
            form=r["form"] or None,
            release=r["release"] or None,
            pack=r["pack"] or None,
            ingredients=self._row_ingredients(idx),
            confidence=round(conf, 3),
            method=method,
        )

    def _alt(self, idx: int) -> dict:
        return {
            "name": self.df.at[idx, "name"],
            "manufacturer": self.df.at[idx, "manufacturer"],
            "composition": " + ".join(i.label() for i in self._row_ingredients(idx)),
        }

    def _from_key(self, query: str, key: str, conf: float, method: str, form: str | None) -> Identification:
        rows = self.key_rows[key]
        best = self._pick_row(rows, form)
        # Same name, genuinely different medicines? (e.g. different active ingredients)
        active = [r for r in rows if not bool(self.df.at[r, "discontinued"])] or rows
        if form:
            active = [r for r in active if self.df.at[r, "form"] == form] or active
        salt_sets = {self._salt_set(r) for r in active}
        salt_sets = {a for a in salt_sets if not any(a < b for b in salt_sets)}  # drop incomplete subsets
        if len(salt_sets) == 1:
            full = next(iter(salt_sets))
            if self._salt_set(best) != full:
                best = next(r for r in active if self._salt_set(r) == full)
        if len(salt_sets) > 1:
            res = self._result_from_row(query, best, "ambiguous", min(conf, 0.7), method)
            seen, alts = set(), []
            for r in active:
                ss = self._salt_set(r)
                if ss not in seen:
                    seen.add(ss)
                    alts.append(self._alt(r))
            res.alternatives = alts[:4]
            res.notes.append("This name is used for more than one different medicine in India. Check the strip and ask your pharmacist.")
            return res
        return self._result_from_row(query, best, "brand", conf, method)

    # ------------------------------------------------------------ suggest
    def suggest(self, text: str, limit: int = 8) -> list[dict]:
        """Names to offer while the user types: 'dol' -> Dolo 650 Tablet, Dolo 500 Tablet, ...

        Prefix search on a sorted list (a few milliseconds), with a small fuzzy fallback for typos.
        """
        import bisect

        key, form, _ = brand_key(text or "")
        if len(key) < 2:
            return []
        out: list[dict] = []
        seen: set[str] = set()

        # a generic name first when the user is clearly typing one ("parac" -> Paracetamol)
        if len(key) >= 4:
            for salt in sorted((s for s in self.salt_keys if s.startswith(key) and "/" not in s), key=len)[:1]:
                label = self.salt_names.get(salt, salt.title())
                out.append({"label": label[:1].upper() + label[1:], "contains": "", "maker": "", "q": label, "generic": True})

        i = bisect.bisect_left(self.sorted_keys, key)
        prefix: list[str] = []
        while i < len(self.sorted_keys) and self.sorted_keys[i].startswith(key) and len(prefix) < 500:
            prefix.append(self.sorted_keys[i])
            i += 1

        def rank(k: str):
            # exact name first, then whole-word matches, then names sold in more packs (more common), then shorter
            return (k != key, not (k == key or k.startswith(key + " ")), -len(self.key_rows[k]), len(k), k)

        cands = sorted(prefix, key=rank)
        # among the best 40, prefer tablets and capsules (what people usually ask about)
        top = cands[:40]
        oral = {k: self.df.at[self._pick_row(self.key_rows[k], form), "form"] in _ORAL_FORMS for k in top}
        cands = sorted(top, key=lambda k: (not oral[k], k != key)) + cands[40:]
        if len(prefix) < 3 and len(key) >= 4 and key not in self.key_rows:  # typo: "dollo 650" -> "dolo 650"
            from rapidfuzz import fuzz, process

            bucket = [k for k in self.keys if k[:1] == key[:1]]
            for hit, _score, _ in process.extract(key, bucket, scorer=fuzz.ratio, limit=6, score_cutoff=80):
                if hit not in cands:
                    cands.append(hit)

        for k in cands:
            if len(out) >= limit:
                break
            row = self._pick_row(self.key_rows[k], form)
            name = self.df.at[row, "name"]
            if name in seen:
                continue
            seen.add(name)
            out.append({
                "label": name,
                "contains": " + ".join(i.label() for i in self._row_ingredients(row)),
                "maker": self.df.at[row, "manufacturer"] or "",
                "q": name,
                "generic": False,
            })
        return out

    def match_salt(self, text: str, cutoff: float = 90) -> str | None:
        from rapidfuzz import fuzz, process

        t = clean_salt_name(re.sub(r"(?<![A-Za-z])\d+(?:\.\d+)?\s*(mg|mcg|g|iu|ml|%)?", " ", text or "", flags=re.I))
        t = re.sub(r"\s+", " ", t).strip()
        t = strip_salt_form(t, set(self.salt_names))
        if len(t) < 4:
            return None
        if t in self.salt_names:
            return t
        hit = process.extractOne(t, self.salt_keys, scorer=fuzz.WRatio, score_cutoff=cutoff)
        # guard against partial matches like "calcium" -> "calcium dobesilate"
        if hit and fuzz.ratio(t, hit[0]) >= 85:
            return hit[0]
        return None

    def parse_generic(self, text: str) -> list[Ingredient]:
        """'Paracetamol 650 mg' or 'Amoxicillin 500 + Clavulanic acid 125' -> ingredients."""
        if not text:
            return []
        chunks = [c for c in re.split(r"\s*(?:\+|&|,|\band\b|\bwith\b)\s*", text, flags=re.I) if c.strip()]
        out: list[Ingredient] = []
        for ch in chunks:
            ch = re.sub(r"\b(?:each|tablet|tablets|capsule|capsules|contains|film|coated|uncoated|ip|bp|usp|tab|cap|sr|er|pr)\b\.?", " ", ch, flags=re.I)
            salt = self.match_salt(ch)
            if not salt:
                return []  # if any part is unknown, do not claim a generic match
            m = re.search(r"(?<![A-Za-z\d.])(\d+(?:\.\d+)?)\s*(mg|mcg|g|gm|iu|ml|%)\b", ch, re.I) or \
                re.search(r"(?<![A-Za-z\d.])(\d+(?:\.\d+)?)(?![\d.])", ch)
            unit = (m.group(2) if m and m.lastindex and m.lastindex >= 2 else None) if m else None
            strength = f"{m.group(1)}{(unit or 'mg').lower()}" if m else None
            val, unit = parse_strength(strength)
            out.append(Ingredient(key=salt, name=self.salt_names.get(salt, salt.title()), strength=strength, value=val, unit=unit))
        # "Amoxicillin + Clavulanic acid 625": one total number for a combination is not a per-ingredient strength
        with_strength = [i for i in out if i.strength]
        if len(out) > 1 and 0 < len(with_strength) < len(out):
            for i in out:
                i.strength = i.value = i.unit = None
        return out

    # --------------------------------------------------------------- main
    def identify(
        self,
        name: str | None,
        strength: str | None = None,
        composition: str | None = None,
        form: str | None = None,
    ) -> Identification:
        from rapidfuzz import fuzz, process

        query = " ".join(x for x in [name or "", strength or ""] if x).strip()
        key, q_form, _ = brand_key(name or "")
        if key and key not in self.key_rows:
            digits = " ".join(_NUMBER_WORDS.get(w, w) for w in key.split())
            if digits != key and (digits in self.key_rows or self._prefix_keys(digits, limit=1)):
                key = digits
        form = form if form in {"tablet", "capsule", "syrup", "injection", "gel", "cream", "ointment", "drops", "inhaler", "powder"} else q_form
        q_numbers = numbers_in(key) | numbers_in(strength or "")

        # A) ingredients printed on a strip/box are the most reliable source
        printed = self.parse_generic(composition) if composition else []

        # B) exact brand match
        if key and key in self.key_rows:
            res = self._from_key(query, key, 0.97, "exact", form)
            if not q_numbers and not res.alternatives:
                sibs = self._prefix_keys(key, limit=6)
                if sibs:
                    res.alternatives = [self._alt(self._pick_row(self.key_rows[k], form)) for k in sibs[:4]]
                    res.notes.append("Other products share this name — check the strength on your strip.")
            return self._finish(res, printed, q_numbers)
        # brand written without its number + separate strength ("Telma", "40 mg")
        if key and strength:
            k2 = f"{key} {' '.join(sorted(numbers_in(strength)))}".strip()
            if k2 in self.key_rows:
                return self._finish(self._from_key(query, k2, 0.95, "exact+strength", form), printed, q_numbers)
        # brand whose database name has no number ("Pantocid 40" -> "Pantocid" which is 40 mg)
        base = re.sub(r"(?:\s+\d+(?:\.\d+)?)+$", "", key).strip()
        if base and base != key and base in self.key_rows:
            res = self._from_key(query, base, 0.93, "exact-base", form)
            strengths = set().union(*(numbers_in(i.strength or "") for i in res.ingredients)) if res.ingredients else set()
            if q_numbers & strengths:
                return self._finish(res, printed, q_numbers)

        # C) the name itself is a generic ("Paracetamol 650", "Metformin 500 SR")
        generic = self.parse_generic(name or "")
        if generic:
            if strength and len(generic) == 1 and not generic[0].strength:
                val, unit = parse_strength(strength)
                generic[0].strength, generic[0].value, generic[0].unit = strength.replace(" ", ""), val, unit
            res = Identification(query=query, status="generic", ingredients=generic, confidence=0.95,
                                 method="generic-name", form=form)
            return self._finish(res, printed, q_numbers)

        # D) a brand family ("Crocin" -> Crocin Advance / Crocin 1000 / ...)
        fam_base = base or key
        family = self._prefix_keys(fam_base) if fam_base and len(fam_base) >= 3 else []
        if fam_base in self.key_rows:
            family = [fam_base] + family
        if family and q_numbers and len(re.sub(r"[^a-z]", "", fam_base)) <= 3 \
                and not any(q_numbers & numbers_in(k) for k in family):
            family = []  # "Liv 52" is not "LIV-CET 5": a very short name with a number no product has -> not found
        if family:
            reps = [(k, self._pick_row(self.key_rows[k], form)) for k in family]
            if q_numbers:  # "Crocin 1000": a variant whose NAME carries that number is a direct hit
                direct = [(k, r) for k, r in reps if q_numbers & numbers_in(k)]
                if len(direct) == 1:
                    res = self._from_key(query, direct[0][0], 0.9, "brand-family-direct", form)
                    return self._finish(res, printed, q_numbers)
            sets = [self._salt_set(r) for _, r in reps]
            tally: dict[str, int] = {}
            for st in sets:
                for k in st:
                    tally[k] = tally.get(k, 0) + 1
            majority = {k for k, c in tally.items() if c >= 0.7 * len(sets)}
            if majority:
                simplest = min(reps, key=lambda kr: (len(self._salt_set(kr[1]) ^ majority), len(kr[0])))
                res = self._result_from_row(query, simplest[1], "brand", 0.82 if len(reps) > 1 else 0.85, "brand-family")
                if len(reps) > 1:
                    res.ingredients = [Ingredient(key=i.key, name=i.name) for i in res.ingredients if i.key in majority]
                    res.product_name = (name or "").strip().title()
                    res.manufacturer = None
                    names = ", ".join(sorted(self.salt_names.get(k, k) for k in majority))
                    res.notes.append(f"Several products are sold under this name. Most contain {names}, but strength and extra ingredients vary. Check your strip for the exact product.")
                    res.alternatives = [self._alt(r) for _, r in reps[:4]]
                else:
                    res.notes.append(f"Closest product in our database: {res.product_name}. Please check it matches your strip.")
                return self._finish(res, printed, q_numbers)
            res = self._result_from_row(query, reps[0][1], "ambiguous", 0.6, "brand-family")
            res.alternatives = [self._alt(r) for _, r in reps[:4]]
            res.notes.append("Several different medicines start with this name. Check the full name on the strip.")
            return self._finish(res, printed, q_numbers)

        # E) fuzzy brand match (tolerates small reading errors) — never shown as "verified".
        #    Only when the name has enough letters to compare: "1-AL" must never become "GM 1" because both have a 1.
        q_letters = re.sub(r"[^a-z]", "", key or "")
        if key and len(key) >= 3 and len(q_letters) >= 3:
            cands = process.extract(key, self.keys, scorer=fuzz.WRatio, limit=25, score_cutoff=72)
            if base and base != key:
                cands += process.extract(base, self.keys, scorer=fuzz.WRatio, limit=10, score_cutoff=80)
            scored = []
            q_first = key.split()[0]
            for cand, score, _ in cands:
                if fuzz.ratio(q_letters, re.sub(r"[^a-z]", "", cand)) < 70:
                    continue
                c_first = cand.split()[0]
                s = float(score)
                first_sim = fuzz.ratio(q_first, c_first)
                if c_first == q_first:
                    s += 6
                elif first_sim < 75:
                    s -= 35
                elif first_sim < 85:
                    s -= 12
                else:
                    s -= 5
                rep = self._pick_row(self.key_rows[cand], form)
                c_numbers = numbers_in(cand) | set().union(*(numbers_in(i.strength or "") for i in self._row_ingredients(rep)))
                if q_numbers:
                    s += 4 if (q_numbers & c_numbers) else -25
                elif numbers_in(cand):
                    s -= 3
                if form and self.df.at[rep, "form"] and self.df.at[rep, "form"] != form:
                    s -= 15
                elif not form and self.df.at[rep, "form"] == "injection":
                    s -= 20  # a guessed name is much more likely a tablet than an injection
                if bool(self.df.at[rep, "discontinued"]):
                    s -= 4
                scored.append((s, cand))
            scored.sort(reverse=True)
            if scored and scored[0][0] >= 85:
                best_score, best_key = scored[0]
                conf = 0.86 if fuzz.ratio(re.sub(r"[\d. ]+", "", key), re.sub(r"[\d. ]+", "", best_key)) >= 94 else 0.78
                res = self._from_key(query, best_key, conf, "fuzzy", form)
                res.notes.append(f"Closest name we found: {res.product_name}. The name written looks slightly different — please confirm with your pharmacist.")
                if not res.alternatives:
                    res.alternatives = [self._alt(self._pick_row(self.key_rows[k], form)) for _, k in scored[1:4] if _ >= 80]
                return self._finish(res, printed, q_numbers)

        # F) nothing in the database — but maybe the strip told us the ingredients
        if printed:
            res = Identification(query=query, status="generic", ingredients=printed, confidence=0.9,
                                 method="printed-composition", form=form)
            return self._finish(res, printed, q_numbers)
        return Identification(query=query, status="not_found", confidence=0.0, method="none", form=form)

    def _finish(self, res: Identification, printed: list[Ingredient], q_numbers: set[str]) -> Identification:
        # Cross-check with ingredients printed on a strip, if any
        if printed:
            if res.status in {"brand", "ambiguous"}:
                if sorted(i.key for i in printed) == sorted(res.salt_keys):
                    res.confidence = max(res.confidence, 0.97)
                    res.status = "brand"
                    res.notes.append("Matches the ingredients printed on the pack.")
                else:
                    res.notes.append("The ingredients printed on the pack differ from our database entry — we show the printed ones. Trust the pack label.")
                    res.ingredients = printed
                    res.status = "generic"
                    res.confidence = 0.9
        # Strength written on the prescription should match the product found
        if res.found and q_numbers and res.status == "brand" and res.method not in {"brand-family"}:
            strengths = set()
            for i in res.ingredients:
                strengths |= numbers_in(i.strength or "")
            if strengths and not (q_numbers & (strengths | numbers_in(res.product_name or ""))):
                res.notes.append("The strength on the prescription does not match this product's strength — please confirm with your pharmacist.")
                res.confidence = min(res.confidence, 0.7)
        if res.found and len(res.ingredients) == 2:
            res.notes.append("combo")  # 2-ingredient entries may be truncated in the open dataset
        return res


@lru_cache(maxsize=1)
def get_db() -> MedicineDB:
    return MedicineDB()
