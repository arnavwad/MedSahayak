"""The MedSahayak engine: photo / name  ->  what each tablet is, what it's for, how to take it.

    image ──privacy──► AI reads (JSON) ──► dose-code rules ──► database identifies the tablet
                                                                   │
                       safety checks ◄─────────────────────────────┤
                       checked facts (KB) ──► AI rephrases simply (validated) ──► cards

Everything language-specific is computed at display time, so switching language is instant
and the dose sentence is always produced by fixed templates.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from PIL import Image

from . import history as hist
from .config import DATA_DIR, Settings
from .i18n import LANGS, schedule_chips, schedule_text, t
from .identify import Identification, MedicineDB, get_db
from .knowledge import KnowledgeBase, fetch_openfda_label, get_kb
from .llm import LLMUnavailable, build_providers, run_with_fallback
from .privacy import redact_text
from .prompts import EXPLAIN_SYSTEM, QA_SYSTEM, WHY_SYSTEM
from .reader import image_fingerprint, read_image
from .safety import (agent_text_is_safe, ai_text_is_safe, detect_red_flags, emergency_messages, medicine_alerts,
                     numbers_in_text)
from .schemas import ExplainResult, QAResult, ReadItem, ReadResult, WhySummary
from .sig import Schedule, parse_sig

IST = timezone(timedelta(hours=5, minutes=30))
LANG_NAME = {"en": "English", "hi": "Hindi", "mr": "Marathi"}
_USED_PREFIX = re.compile(r"^\s*(?:it\s+is\s+|this\s+is\s+)?(?:commonly\s+|mainly\s+|generally\s+|often\s+)?used\s+"
                          r"(?:to\s+treat|for\s+treating|for|in|to)\s+", re.I)


def tidy_used(text: str) -> str:
    """'Used to treat bacterial infections' -> 'Bacterial infections': the screen already says "Used for:"."""
    rest = _USED_PREFIX.sub("", text or "").strip()
    return rest[:1].upper() + rest[1:] if rest else (text or "").strip()

# "Why was it given?" wording used when the AI is off (rules only)
WHY_TXT = {
    "written": {"en": "Your prescription mentions: “{d}”.", "hi": "आपकी पर्ची पर लिखा है: “{d}”।", "mr": "तुमच्या प्रिस्क्रिप्शनवर लिहिले आहे: “{d}”."},
    "not_written": {"en": "The reason is not written on your prescription.", "hi": "पर्ची पर कारण नहीं लिखा है।",
                    "mr": "प्रिस्क्रिप्शनवर कारण लिहिलेले नाही."},
    "generally": {"en": "Here is what each medicine is generally used for.", "hi": "नीचे बताया है कि हर दवा आम तौर पर किस लिए दी जाती है।",
                  "mr": "खाली प्रत्येक औषध साधारणपणे कशासाठी दिले जाते ते दिले आहे."},
    "confirm": {"en": "Only your doctor can confirm the exact reason.", "hi": "सही कारण केवल आपके डॉक्टर ही बता सकते हैं।",
                "mr": "नेमके कारण फक्त तुमचे डॉक्टरच सांगू शकतात."},
    "used": {"en": "Generally used for: {u}", "hi": "आम तौर पर इसके लिए: {u}", "mr": "साधारणपणे यासाठी: {u}"},
}


@dataclass
class _Med:  # minimal shape used by safety.medicine_alerts
    label: str
    ident: Identification
    schedule: Schedule | None


def _med_from_dict(d: dict) -> _Med:
    return _Med(
        label=d["label"],
        ident=Identification.from_dict(d["ident"]),
        schedule=Schedule.from_dict(d["schedule"]) if d.get("schedule") else None,
    )


class Engine:
    def __init__(self, settings: Settings | None = None, db: MedicineDB | None = None, kb: KnowledgeBase | None = None,
                 providers: list | None = None):
        self.settings = settings or Settings.from_env()
        self.db = db or get_db()
        self.kb = kb or get_kb()
        self.providers = build_providers(self.settings) if providers is None else providers
        self._se_tr: dict[tuple[str, str], str] = {}   # checked side effects already put into Hindi / Marathi

    @property
    def ai_ready(self) -> bool:
        return bool(self.providers)

    # ------------------------------------------------------------------ reading
    def analyze_image(self, img: Image.Image, original: Image.Image | None = None, kind: str = "prescription",
                      source_tag: str = "Prescription 1", fingerprint: str | None = None) -> dict:
        fp = fingerprint or image_fingerprint(original or img)
        t0 = time.perf_counter()
        read, meta = read_image(img, self.providers, kind=kind, fingerprint=fp, use_cache=self.settings.use_demo_cache)
        meta["read_ms"] = int((time.perf_counter() - t0) * 1000)       # the vision AI copying the lines
        if read is None:
            return {"kind": kind, "ok": False, "error": meta.get("error"), "meds": [], "meta": meta}
        t1 = time.perf_counter()
        a = self.analyze_read(read, kind=kind, source_tag=source_tag)
        meta["match_ms"] = int((time.perf_counter() - t1) * 1000)      # identifying each tablet + safety rules
        a["meta"] = meta
        return a

    def analyze_read(self, read: ReadResult, kind: str = "prescription", source_tag: str = "Prescription 1") -> dict:
        meds = []
        for i, item in enumerate(read.medicines):
            meds.append(self._med_entry(item, i, source_tag))
        return {
            "id": uuid.uuid4().hex[:8],
            "ok": True,
            "kind": kind,
            "source_tag": source_tag,
            "created": datetime.now(IST).isoformat(timespec="seconds"),
            "document_type": read.document_type,
            "diagnosis": read.diagnosis_as_written,
            "advice": read.advice_as_written,
            "follow_up": read.follow_up_as_written,
            "image_quality": read.image_quality,
            "notes": read.notes,
            "meds": meds,
        }

    def analyze_typed(self, text: str) -> dict:
        text = redact_text(text or "")[0].strip()
        item = ReadItem(name_as_written=text, raw_text=text, legibility="clear", confidence=1.0)
        a = self.analyze_read(ReadResult(document_type="medicine_pack", medicines=[item]), kind="typed", source_tag="Typed")
        a["meta"] = {"provider": None, "from_cache": False}
        return a

    def _med_entry(self, item: ReadItem, i: int, source_tag: str) -> dict:
        name = (item.name_as_written or "").strip()
        unclear = (not name) or item.legibility == "illegible"
        if name and not unclear:
            ident = self.db.identify(name, strength=item.strength_as_written, composition=item.composition_as_written,
                                     form=item.form)
        else:
            ident = Identification(query=name or (item.possible_reading or ""), status="not_found")
        has_sig = any([item.frequency_as_written, item.timing_as_written, item.duration_as_written, item.dose_as_written])
        sched = parse_sig(item.frequency_as_written, item.timing_as_written, item.duration_as_written,
                          item.dose_as_written, item.instructions_as_written, item.form) if (has_sig or item.instructions_as_written) else None
        label = ident.product_name if (ident.found and ident.product_name) else (name or item.possible_reading or f"Medicine {i + 1}")
        return {
            "med_id": f"m{i}",
            "label": label,
            "source_tag": source_tag,
            "read": item.model_dump(),
            "ident": ident.to_dict(),
            "schedule": sched.to_dict() if sched else None,
            "unclear": unclear,
        }

    # ------------------------------------------------------------------ alerts
    def alerts(self, analysis: dict, lang: str, session_meds: list[dict] | None = None,
               history: list | None = None) -> list[dict]:
        current = [_med_from_dict(m) for m in analysis.get("meds", []) if not m.get("unclear")]
        tags = {m.get("source_tag") for m in (session_meds or [])} | {analysis.get("source_tag")}
        multi = len(tags) > 1

        def tagged(m: dict) -> _Med:
            med = _med_from_dict(m)
            if multi:
                med.label = f"{med.label} ({m.get('source_tag')})"
            return med

        cur = [tagged(m) for m in analysis.get("meds", []) if not m.get("unclear")]
        sess = [tagged(m) for m in (session_meds or []) if not m.get("unclear")]
        all_alerts = medicine_alerts(cur + sess, self.kb, lang, hist.salts_index(history) if history else None)
        cur_labels = {m.label for m in cur}
        out = [a.to_dict() for a in all_alerts if set(a.meds) & cur_labels]
        if any(m.get("unclear") for m in analysis.get("meds", [])):
            out.append({"level": "warn", "code": "unclear_med", "text": t("unclear_med", lang), "meds": []})
        if analysis.get("image_quality") == "poor":
            out.append({"level": "info", "code": "poor_image", "text": t("poor_image", lang), "meds": []})
        forms = {(m.get("read") or {}).get("form") for m in analysis.get("meds", [])}
        if forms & {"syrup", "drops"}:
            out.append({"level": "info", "code": "child", "text": t("child", lang), "meds": []})
        _ = current
        return out

    def alerts_all(self, analyses: list[dict], lang: str, history: list | None = None) -> list[dict]:
        """Safety checks across every medicine found so far (several prescriptions, typed names, strip photos)."""
        tags = {a.get("source_tag") for a in analyses}
        meds = []
        for a in analyses:
            for m in a.get("meds", []):
                if m.get("unclear"):
                    continue
                med = _med_from_dict(m)
                if len(tags) > 1:
                    med.label = f"{med.label} ({a.get('source_tag')})"
                meds.append(med)
        found = medicine_alerts(meds, self.kb, lang, hist.salts_index(history) if history else None)
        return [x.to_dict() for x in found]

    # ------------------------------------------------------- why it was given
    def why_given(self, analysis: dict, lang: str = "en", ref: str = "r1", use_ai: bool = True) -> dict:
        """Why each medicine was most likely given: written complaint + checked facts, reasoned by the AI.

        Every reason is labelled: "written" (matches what the doctor wrote), "likely" (inferred from the facts)
        or "unknown". The AI text is checked (no new numbers, no stop/change advice); anything that fails falls back
        to the plain "generally used for" fact.
        """
        lang = lang if lang in LANGS else "en"
        en_cards = self.build_cards(analysis, "en", use_ai=False, fetch_fda=False)["cards"]
        loc_cards = {c["med_id"]: c for c in self.build_cards(analysis, lang, use_ai=False, fetch_fda=False)["cards"]}
        diagnosis = analysis.get("diagnosis")

        def short(u: str) -> str:  # "Pain and swelling — such as ..." -> "Pain and swelling"
            cut = len(u)
            for sep in (" — ", " (", ". ", "।", " – "):
                i = u.find(sep, 12)
                if i != -1:
                    cut = min(cut, i)
            return u[:cut].rstrip(" .,;")

        def plain(c_loc: dict) -> tuple[str, str]:
            if c_loc["used_for"]:
                u = "; ".join(short(uf) if len(c_loc["used_for"]) == 1 else f"{nm}: {short(uf)}" for nm, uf in c_loc["used_for"])
                return WHY_TXT["used"][lang].format(u=u), "likely"
            return t("why_unknown", lang), "unknown"

        # words of the written complaint ("c/o fever, body ache") that also appear in a medicine's uses -> "written"
        complaint = {w for w in re.findall(r"[a-z]{4,}", (diagnosis or "").lower()) if w not in {"days", "since", "with", "from"}}
        head = WHY_TXT["written"][lang].format(d=diagnosis) if diagnosis else WHY_TXT["not_written"][lang]
        rule_overall = f"{head} {WHY_TXT['generally'][lang]} {WHY_TXT['confirm'][lang]}"
        items = []
        for c in en_cards:
            if c["status"] == "unclear" or not c["contains"]:
                continue
            reason, basis = plain(loc_cards[c["med_id"]])
            used_en = " ".join(short(u) for _, u in c["used_for"]).lower()  # main use only: "hay fever" is not "fever"
            if basis == "likely" and complaint and any(re.search(rf"\b{re.escape(w)}", used_en) for w in complaint):
                basis = "written"
            items.append({"med_id": c["med_id"], "ref": f"{ref}:{c['med_id']}", "title": c["title"], "reason": reason, "basis": basis})
        out = {"overall": rule_overall, "items": items, "ai": False, "written": diagnosis}
        meds_in = [{"ref": f"{ref}:{c['med_id']}", "name": c["title"], "contains": c["contains"], "facts": c["facts"]}
                   for c in en_cards if c["status"] != "unclear" and c["contains"]]
        if not (use_ai and self.ai_ready and meds_in):
            return out
        payload = {"written_on_prescription": diagnosis, "advice_written": analysis.get("advice"), "medicines": meds_in}
        prompt = json.dumps(payload, ensure_ascii=False)
        try:
            res, used = run_with_fallback(self.providers, WHY_SYSTEM.replace("{language_name}", LANG_NAME[lang]), prompt,
                                          WhySummary, temperature=0.2)
        except LLMUnavailable:
            return out
        allowed = numbers_in_text(prompt)
        ok, _ = agent_text_is_safe(res.overall, allowed)
        if ok and res.overall.strip():
            out["overall"] = res.overall.strip()
        by_ref = {i.ref: i for i in res.items}
        for it in items:
            ai = by_ref.get(it["ref"])
            if not ai or not ai.reason.strip():
                continue
            ok, _ = agent_text_is_safe(ai.reason, allowed)
            if not ok:
                continue
            basis = ai.basis if ai.basis in {"written", "likely", "unknown"} else "likely"
            if basis == "written" and not diagnosis:
                basis = "likely"  # nothing is written, so it cannot be "written"
            it.update(reason=ai.reason.strip(), basis=basis)
        out.update(ai=True, provider=used)
        return out

    # ------------------------------------------------------------- explanation
    def build_cards(self, analysis: dict, lang: str = "en", use_ai: bool = True, fetch_fda: bool = True) -> dict:
        lang = lang if lang in LANGS else "en"
        cards = [self._card(m, lang, analysis.get("diagnosis"), fetch_fda=fetch_fda) for m in analysis.get("meds", [])]
        ai_meta = {"used": False, "provider": None, "rejected": []}
        if use_ai and self.ai_ready and any(c["facts"] for c in cards):
            try:
                self._ai_explain(cards, lang, analysis.get("diagnosis"), ai_meta)
            except LLMUnavailable as e:
                ai_meta["error"] = str(e)
        n = len([c for c in cards if c["status"] in {"brand", "generic", "ambiguous"}])
        summary = {
            "en": f"{n} medicine(s) found." if n else t("nothing_found", "en"),
            "hi": f"{n} दवा/दवाएँ मिलीं।" if n else t("nothing_found", "hi"),
            "mr": f"{n} औषध(े) सापडली." if n else t("nothing_found", "mr"),
        }[lang]
        return {"cards": cards, "summary": summary, "ai_meta": ai_meta}

    def _card(self, m: dict, lang: str, diagnosis: str | None, fetch_fda: bool = True) -> dict:
        read = m.get("read") or {}
        ident = Identification.from_dict(m["ident"])
        sched = Schedule.from_dict(m["schedule"]) if m.get("schedule") else None
        card = {
            "med_id": m["med_id"], "status": "unclear" if m.get("unclear") else ident.status,
            "title": m["label"], "written_as": read.get("name_as_written"), "raw_text": read.get("raw_text"),
            "possible_reading": read.get("possible_reading"), "unclear_fields": read.get("unclear_fields", []),
            "product_name": ident.product_name, "manufacturer": ident.manufacturer,
            "confidence": ident.confidence_level(), "contains": [i.label() for i in ident.ingredients],
            "salt_keys": ident.salt_keys, "notes": [n for n in ident.notes if n != "combo"],
            "combo": "combo" in ident.notes, "alternatives": ident.alternatives,
            "what_it_is": [], "used_for": [], "used_for_en": "", "key_warnings": [], "tips": [], "precautions": [],
            "side_effects": [], "get_help": [], "sources": [], "missing": [], "missing_keys": [], "fda": [], "facts": [],
            "how_to_take": schedule_text(sched, lang) if sched else (t("unclear", lang) if m.get("unclear") else ""),
            "how_to_take_en": schedule_text(sched, "en") if sched else "",
            "chips": schedule_chips(sched),
            "dose": self._dose_view(sched),
            "as_written": " ".join(x for x in [read.get("dose_as_written"), read.get("frequency_as_written"),
                                               read.get("timing_as_written"), read.get("duration_as_written"),
                                               read.get("instructions_as_written")] if x),
            "unparsed": sched.unparsed if sched else [], "why": None, "simple_explanation": None,
            "details_in_english": lang != "en",
        }
        if card["status"] == "unclear" or not ident.found:
            return card

        used_en = []
        for fc in self.kb.facts_for(ident.salt_keys):
            e = fc["entry"]
            if e is None:
                salt = fc["covers"][0]
                name = next((i.name for i in ident.ingredients if i.key == salt), salt.title())
                card["missing"].append(name)
                card["missing_keys"].append(salt)
                if self.settings.enable_openfda and fetch_fda:
                    lab = fetch_openfda_label(salt)
                    if lab and lab.get("indications"):
                        card["fda"].append({"name": name, **lab})
                        card["sources"].append(lab["source"])
                        card["facts"].append({"id": f"{m['med_id']}.{salt}.fda_use", "text": f"{name} (US FDA label): {lab['indications']}"})
                        if lab.get("warnings"):
                            card["facts"].append({"id": f"{m['med_id']}.{salt}.fda_warn", "text": f"{name} warnings (US FDA label): {lab['warnings']}"})
                continue
            nm = KnowledgeBase.text(e, "names", lang)
            card["what_it_is"].append((nm, KnowledgeBase.text(e, "class", lang)))
            card["used_for"].append((nm, KnowledgeBase.text(e, "used_for", lang)))
            used_en.append(KnowledgeBase.text(e, "used_for", "en"))
            if e.get("key_warning"):
                card["key_warnings"].append(KnowledgeBase.text(e, "key_warning", lang))
            card["tips"] += e.get("tips", [])
            card["precautions"] += e.get("warnings", [])
            card["side_effects"] += e.get("side_effects", [])
            card["get_help"] += e.get("get_help", [])
            for s in e.get("sources", []):
                if s not in card["sources"]:
                    card["sources"].append(s)
            base = f"{m['med_id']}.{e['key']}"
            en_name = KnowledgeBase.text(e, "names", "en")
            card["facts"].append({"id": f"{base}.class", "text": f"{en_name} is a {KnowledgeBase.text(e, 'class', 'en')}."})
            card["facts"].append({"id": f"{base}.used_for", "text": f"{en_name} is generally used for: {KnowledgeBase.text(e, 'used_for', 'en')}"})
            for j, x in enumerate(e.get("tips", [])):
                card["facts"].append({"id": f"{base}.tip{j}", "text": x})
            for j, x in enumerate(e.get("warnings", [])):
                card["facts"].append({"id": f"{base}.warn{j}", "text": x})
            for j, x in enumerate(e.get("side_effects", [])):
                card["facts"].append({"id": f"{base}.se{j}", "text": f"Common side effect: {x}"})
            for j, x in enumerate(e.get("get_help", [])):
                card["facts"].append({"id": f"{base}.help{j}", "text": f"Get medical help immediately if: {x}"})
        card["used_for_en"] = " ".join(used_en)
        card["tips"] = list(dict.fromkeys(card["tips"]))
        card["precautions"] = list(dict.fromkeys(card["precautions"]))
        card["side_effects"] = list(dict.fromkeys(card["side_effects"]))
        card["get_help"] = list(dict.fromkeys(card["get_help"]))
        # Why prescribed: only if the reason is WRITTEN on the prescription
        if diagnosis:
            card["why"] = f"{t('why_written', lang)}: “{diagnosis}”."
        else:
            card["why"] = t("why_unknown", lang)
        return card

    @staticmethod
    def _dose_view(s: Schedule | None) -> dict | None:
        """Structured schedule for the blister-strip picture (morning / afternoon / evening / night)."""
        if s is None:
            return None
        slots = []
        if s.has_slots:
            slots = [{"slot": "morning", "n": s.morning}, {"slot": "afternoon", "n": s.afternoon}]
            if s.evening:
                slots.append({"slot": "evening", "n": s.evening})
            slots.append({"slot": "night", "n": s.night})
        return {"slots": slots, "food": s.food, "days": s.duration_days, "as_needed": s.as_needed,
                "weekly": s.weekly, "unit": s.dose_unit}

    def quick_facts(self, salts: list[tuple[str, str]]) -> dict:
        """A short AI summary (what it is / what it is used for, in EN/HI/MR) for ingredients we have no checked facts
        for. Shown with an "AI summary" label. Answers with any dose, amount or "stop taking" wording are dropped, and
        good answers are saved on this computer so the next time is instant."""
        from .llm import run_with_fallback
        from .prompts import QUICK_FACTS_SYSTEM
        from .safety import agent_text_is_safe
        from .schemas import QuickFacts

        path = DATA_DIR / "runtime" / "ai_facts3.json"
        try:
            cache = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
        todo = [(k, n) for k, n in salts if k and k not in cache][:8]
        if todo and self.providers:
            for _round in range(2):   # an ingredient the AI skipped or got wrong in a batch is asked once more
                ask = [(k, n) for k, n in todo if k not in cache]
                if not ask:
                    break
                res, _ = run_with_fallback(self.providers, QUICK_FACTS_SYSTEM,
                                           json.dumps([{"key": k, "name": n} for k, n in ask], ensure_ascii=False),
                                           QuickFacts, temperature=0.1)
                wanted = {k.lower(): k for k, _ in ask}
                for it in res.items:
                    key = wanted.get((it.key or "").strip().lower())   # "Serratiopeptidase" is "serratiopeptidase"
                    if key is None or not it.known:
                        continue
                    entry = {lg: {"what": getattr(it, f"what_{lg}").strip()[:120], "used": getattr(it, f"used_{lg}").strip()[:260]}
                             for lg in LANGS}
                    entry["en"]["used"] = tidy_used(entry["en"]["used"])   # it follows the label "Used for:" on screen
                    texts = [v for e in entry.values() for v in e.values()]
                    if all(texts) and all(agent_text_is_safe(x, set())[0] for x in texts):
                        cache[key] = entry
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
            except OSError:
                pass
        return {k: cache[k] for k, _ in salts if k in cache}

    def ai_overview(self, title: str, names: list[str], keys: list[str], lang: str, allowed: set[str] | None = None) -> dict | None:
        """Common side effects, from the AI, for ingredients we have no checked facts for, in the chosen language. The
        screen marks them as AI. Any line with a dose, an amount, how often to take it or "stop/skip/change" advice is
        dropped, and good answers are saved on this computer for next time."""
        from .llm import run_with_fallback
        from .prompts import MED_OVERVIEW_SYSTEM
        from .safety import agent_text_is_safe, gives_schedule
        from .schemas import MedOverview

        lang = lang if lang in LANGS else "en"
        ck = f"{lang}|{'+'.join(sorted(keys))}"
        path = DATA_DIR / "runtime" / "ai_overview.json"
        try:
            cache = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
        if ck in cache:
            return cache[ck]
        if not keys or not self.providers:
            return None
        res, _ = run_with_fallback(self.providers, MED_OVERVIEW_SYSTEM.replace("{language_name}", LANG_NAME[lang]),
                                   json.dumps({"medicine": title, "ingredients": names}, ensure_ascii=False),
                                   MedOverview, temperature=0.2)
        if not res.known:
            return None
        ok_numbers = allowed or set()

        def safe(x: str) -> bool:
            return bool(x) and agent_text_is_safe(x, ok_numbers)[0] and not gives_schedule(x)

        out = {"side_effects": [x for x in (i.strip()[:120] for i in res.side_effects or []) if safe(x)][:4]}
        if not out["side_effects"]:
            return None
        cache[ck] = out
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
        return out

    def _ai_side_effects(self, m: dict, card: dict, lang: str) -> list[str]:
        """AI side effects for the ingredients we have no checked facts for (all of them for an unchecked medicine), so
        they add to the checked list instead of repeating it."""
        keys, names = card["missing_keys"], card["missing"]
        if not keys or not self.ai_ready:
            return []
        whole = len(keys) == len(Identification.from_dict(m["ident"]).salt_keys)
        allowed = numbers_in_text(" ".join([card["title"], *card["contains"]]))
        ov = self.ai_overview(card["title"] if whole else " + ".join(names), names, keys, lang, allowed)
        return ov["side_effects"] if ov else []

    def side_effects_for(self, analysis: dict, med_id: str, lang: str) -> dict:
        """The side effects drop-down on a medicine card: the checked side effects (put into Hindi or Marathi by the AI,
        and a translation that changes a number is dropped) plus, for ingredients without checked facts, a short AI
        list in the chosen language."""
        lang = lang if lang in LANGS else "en"
        m = next((x for x in analysis.get("meds", []) if x.get("med_id") == med_id), None)
        if m is None:
            return {"ok": False, "checked": [], "ai": []}
        card = self._card(m, lang, None)
        ident = Identification.from_dict(m["ident"])
        checked, in_english = [], False
        for fc in self.kb.facts_for(ident.salt_keys):
            e = fc["entry"]
            if e is None:
                continue
            name = KnowledgeBase.text(e, "names", "en")
            # in a combination, say which ingredient a checked line is about ("Paracetamol: side effects are rare...")
            checked += [f"{name}: {x}" if len(ident.salt_keys) > 1 else x for x in e.get("side_effects", [])]
        checked = list(dict.fromkeys(checked))
        if checked and lang != "en":
            todo = [x for x in checked if (lang, x) not in self._se_tr]
            if todo and self.ai_ready:
                try:
                    got = {r["id"]: r["text"] for r in self.translate([(str(i), x) for i, x in enumerate(todo)], lang)}
                    self._se_tr.update({(lang, x): got[str(i)] for i, x in enumerate(todo) if str(i) in got})
                except LLMUnavailable:
                    pass
            if all((lang, x) in self._se_tr for x in checked):
                checked = [self._se_tr[(lang, x)] for x in checked]
            else:
                in_english = True
        out = {"ok": True, "checked": checked, "in_english": in_english, "ai": [], "ai_for": card["missing"]}
        if card["missing_keys"] and self.ai_ready:
            try:
                out["ai"] = self._ai_side_effects(m, card, lang)
            except LLMUnavailable as e:
                out["error"] = str(e)[:200]
        return out

    def translate(self, items: list[tuple[str, str]], lang: str) -> list[dict]:
        """Translate chat replies into the chosen language with the AI. A translation that loses or changes any number is
        dropped (the original stays), so a dose or a price can never change in translation."""
        from .llm import run_with_fallback
        from .prompts import TRANSLATE_SYSTEM
        from .safety import numbers_in_text
        from .schemas import Translations

        if not items or not self.providers:
            return []
        payload = json.dumps([{"id": i, "text": t} for i, t in items], ensure_ascii=False)
        res, _ = run_with_fallback(self.providers, TRANSLATE_SYSTEM.replace("{language_name}", LANG_NAME[lang]), payload,
                                   Translations, temperature=0.1)
        got = {x.id: x.text.strip() for x in res.items}
        out = []
        for i, src in items:
            tr = got.get(i)
            if tr and numbers_in_text(src) <= numbers_in_text(tr):
                out.append({"id": i, "text": tr})
        return out

    def views(self, analysis: dict, session_meds: list[dict] | None = None, history: list | None = None) -> dict:
        """Cards + alerts in all three languages at once, so switching language needs no server call.

        No AI and no internet lookups here: this is the fast path. Extra AI wording is fetched
        per medicine when its "More info" page opens (explain_one).
        """
        out = {}
        for lang in LANGS:
            build = self.build_cards(analysis, lang, use_ai=False, fetch_fda=False)
            out[lang] = {"cards": build["cards"], "summary": build["summary"],
                         "alerts": self.alerts(analysis, lang, session_meds=session_meds, history=history)}
        return out

    def explain_one(self, analysis: dict, med_id: str, lang: str) -> dict:
        """For the "More info" page: official-label lookup + AI plain-language wording for ONE medicine."""
        lang = lang if lang in LANGS else "en"
        m = next((x for x in analysis.get("meds", []) if x.get("med_id") == med_id), None)
        if m is None:
            return {"ok": False, "error": "unknown medicine"}
        card = self._card(m, lang, analysis.get("diagnosis"), fetch_fda=True)
        out = {"ok": True, "ai": False, "fda": card.get("fda", []), "sources": card.get("sources", []),
               "missing": card.get("missing", [])}
        if self.ai_ready and card["missing_keys"]:
            try:
                se = self._ai_side_effects(m, card, lang)
            except LLMUnavailable as e:
                se, out["error"] = [], str(e)[:200]
            if se:
                out["overview"] = {"side_effects": se}
        if not self.ai_ready or not card["facts"]:
            return out
        meta = {"used": False, "provider": None, "rejected": []}
        try:
            self._ai_explain([card], lang, analysis.get("diagnosis"), meta)
        except LLMUnavailable as e:
            out["error"] = str(e)[:200]
            return out
        if meta["used"]:
            out.update(ai=True, simple_explanation=card.get("simple_explanation"),
                       precautions=card.get("ai_precautions") or [], why=card.get("why_ai"), provider=meta["provider"])
        elif meta["rejected"]:
            out["rejected"] = True
        return out

    def _ai_explain(self, cards: list[dict], lang: str, diagnosis: str | None, ai_meta: dict) -> None:
        payload = {
            "language_name": LANG_NAME[lang],
            "diagnosis_as_written": diagnosis,
            "medicines": [{"med_id": c["med_id"], "name": c["title"], "contains": c["contains"], "facts": c["facts"]}
                          for c in cards if c["facts"]],
        }
        system = EXPLAIN_SYSTEM.replace("{language_name}", LANG_NAME[lang])
        res, used = run_with_fallback(self.providers, system, json.dumps(payload, ensure_ascii=False), ExplainResult, temperature=0.2)
        ai_meta["provider"] = used
        by_id = {c["med_id"]: c for c in cards}
        for item in res.items:
            c = by_id.get(item.med_id)
            if not c:
                continue
            allowed = set()
            for f in c["facts"]:
                allowed |= numbers_in_text(f["text"])
            allowed |= numbers_in_text(" ".join(c["contains"])) | numbers_in_text(diagnosis or "")
            texts = [item.simple_explanation, *(item.precautions or []), item.why_prescribed or ""]
            verdicts = [ai_text_is_safe(x, allowed) for x in texts]
            if all(ok for ok, _ in verdicts):
                c["simple_explanation"] = item.simple_explanation
                if item.precautions:
                    c["ai_precautions"] = item.precautions[:3]
                    c["details_in_english"] = False
                if item.why_prescribed and diagnosis:
                    c["why_ai"] = item.why_prescribed
                c["ai_fact_ids"] = [f for f in item.fact_ids_used if any(f == x["id"] for x in c["facts"])]
                ai_meta["used"] = True
            else:
                ai_meta["rejected"].append({"med_id": item.med_id, "reason": [r for ok, r in verdicts if not ok]})

    # ----------------------------------------------------------------- Q & A
    def answer(self, question: str, analysis: dict | None, lang: str = "en") -> dict:
        lang = lang if lang in LANGS else "en"
        flags = detect_red_flags(question)
        if flags:
            return {"type": "emergency", "messages": emergency_messages(flags, lang), "categories": flags}
        if not analysis or not analysis.get("meds"):
            return {"type": "info", "text": {"en": "Please read a prescription or identify a medicine first, then ask about it.",
                                             "hi": "पहले पर्ची पढ़ें या कोई दवा पहचानें, फिर उसके बारे में पूछें।",
                                             "mr": "आधी प्रिस्क्रिप्शन वाचा किंवा औषध ओळखा, मग त्याबद्दल विचारा."}[lang]}
        dont_know = {"en": "I don't know the answer to that from checked information. Please ask your pharmacist or doctor.",
                     "hi": "जाँची हुई जानकारी से मैं इसका जवाब नहीं दे सकता। कृपया अपने फ़ार्मासिस्ट या डॉक्टर से पूछें।",
                     "mr": "तपासलेल्या माहितीवरून मी याचे उत्तर देऊ शकत नाही. कृपया तुमच्या फार्मासिस्ट किंवा डॉक्टरांना विचारा."}[lang]
        if not self.ai_ready:
            return {"type": "answer", "text": dont_know, "grounded": False, "sources": []}
        cards = self.build_cards(analysis, "en", use_ai=False)["cards"]
        facts = [f for c in cards for f in c["facts"]]
        for c in cards:
            if c.get("how_to_take_en"):
                facts.append({"id": f"{c['med_id']}.schedule", "text": f"{c['title']}: {c['how_to_take_en']}"})
        if not facts:
            return {"type": "answer", "text": dont_know, "grounded": False, "sources": []}
        q, _ = redact_text(question)
        system = QA_SYSTEM.replace("{language_name}", LANG_NAME[lang])
        prompt = json.dumps({"question": q, "facts": facts}, ensure_ascii=False)
        try:
            res, used = run_with_fallback(self.providers, system, prompt, QAResult, temperature=0.1)
        except LLMUnavailable:
            return {"type": "answer", "text": dont_know, "grounded": False, "sources": []}
        if res.red_flag:
            cat = res.red_flag_category if res.red_flag_category in {"suicide", "cardiac", "stroke", "breathing", "allergy",
                                                                     "overdose", "bleeding", "unconscious"} else "cardiac"
            return {"type": "emergency", "messages": emergency_messages([cat], lang), "categories": [cat]}
        allowed = set().union(*(numbers_in_text(f["text"]) for f in facts))
        ok, why = ai_text_is_safe(res.answer, allowed)
        if not ok or not res.answer_found_in_facts:
            return {"type": "answer", "text": dont_know, "grounded": False, "sources": [], "rejected": None if ok else why}
        used_ids = set(res.fact_ids_used)
        sources = []
        for c in cards:
            if any(fid.startswith(c["med_id"] + ".") for fid in used_ids):
                for s in c["sources"]:
                    if s not in sources:
                        sources.append(s)
        return {"type": "answer", "text": res.answer, "grounded": True, "sources": sources, "provider": used}

    # ------------------------------------------------------------- voice text
    @staticmethod
    def speech_text(cards: list[dict], alerts: list[dict], lang: str) -> str:
        parts = []
        for a in alerts:
            if a["level"] == "urgent":
                parts.append(a["text"])
        for c in cards:
            if c["status"] == "unclear":
                parts.append(t("unclear", lang))
                continue
            line = [c["title"] + "."]
            for nm, cls in c["what_it_is"]:
                line.append(f"{nm}: {cls}.")
            for nm, uf in c["used_for"]:
                line.append(uf)
            if c.get("how_to_take"):
                line.append(c["how_to_take"])
            parts.append(" ".join(line))
        return "\n".join(parts)
