"""Safety checks that run WITHOUT the AI, so they cannot be talked out of.

- Red flags in anything the user types (chest pain, stroke signs, suicidal thoughts...)
  -> emergency card with 112 / Tele-MANAS 14416, and no AI answer.
- Same ingredient twice (e.g. Dolo 650 + Combiflam both contain paracetamol).
- Two medicines of the same type (e.g. two acid-reducers from two doctors).
- Total daily paracetamol / vitamin D above the usual adult maximum.
- Weekly-only medicines (methotrexate) written as daily.
- High-risk medicines.
- Checks on AI text: no new numbers, no "stop taking your medicine" style advice.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .i18n import EMERGENCY, t
from .sig import DEVANAGARI_DIGITS

# ------------------------------------------------------------------ red flags
# Latin-script patterns (English + romanised Hindi/Marathi) use word boundaries;
# Devanagari phrases are matched as plain substrings.
RED_FLAGS: dict[str, dict[str, list[str]]] = {
    "suicide": {
        "latin": [r"\bsuicid", r"\bkill (?:my ?self|me)\b", r"\bend (?:my|this) life\b", r"\bwant to die\b",
                  r"\bdon'?t want to live\b", r"\bno reason to live\b", r"\bself[- ]?harm", r"\bhurt(?:ing)? myself\b",
                  r"\btake all (?:the|my) (?:tablets|pills|medicines?)\b", r"\bjeena nahi chahta\b", r"\bjeena nahi chahti\b",
                  r"\bmarna chahta\b", r"\bmarna chahti\b", r"\batmahatya\b", r"\bmarun jav", r"\bjagayche nahi\b",
                  r"\bjeena nahi\b", r"\bkhud ?kushi\b", r"\bjeev dyay", r"\bend it all\b"],
        "dev": ["आत्महत्या", "मरना चाहता", "मरना चाहती", "जीना नहीं चाहता", "जीना नहीं चाहती", "ख़ुद को नुक़सान", "खुद को नुकसान",
                "मरावंसं वाटत", "मरावेसे वाटते", "जगायचे नाही", "जगायचं नाही", "स्वतःला इजा", "जीना नहीं", "जीने का मन नहीं",
                "ख़ुदकुशी", "खुदकुशी", "मर जाना चाहत", "जीव द्याय", "जीव देण्या"],
    },
    "cardiac": {
        "latin": [r"\bchest pain", r"\bpain in (?:my |the )?chest", r"\bchest (?:tightness|pressure|heaviness)", r"\bheart attack",
                  r"\bseene (?:me|mein|mai) dard", r"\bchhati (?:me|mein|mai) dard", r"\bchhatit dukh"],
        "dev": ["सीने में दर्द", "छाती में दर्द", "सीने में दबाव", "दिल का दौरा", "छातीत दुख", "छातीत वेदना", "हृदयविकार"],
    },
    "stroke": {
        "latin": [r"\bface (?:is )?droop", r"\bdrooping face", r"\bslurred speech", r"\bcan'?t speak\b", r"\bstroke\b",
                  r"\bone side (?:of (?:my|the|his|her) body )?(?:is )?(?:weak|numb)", r"\bsudden (?:weakness|numbness)", r"\blakwa\b", r"\blakva\b"],
        "dev": ["लकवा", "मुंह टेढ़ा", "मुँह टेढ़ा", "बोलने में दिक्कत", "बोलने में दिक़्क़त", "पक्षाघात", "चेहरा वाकडा", "बोलता येत नाही"],
    },
    "breathing": {
        "latin": [r"\bcan'?t breathe", r"\bcannot breathe", r"\bdifficulty (?:in )?breathing", r"\bshort(?:ness)? of breath",
                  r"\bbreathless", r"\bsaans (?:nahi|nahin) aa", r"\bsaans lene (?:me|mein) (?:dikkat|taklif|takleef)", r"\bshwas"],
        "dev": ["साँस नहीं", "सांस नहीं", "साँस लेने में", "सांस लेने में", "श्वास घेण्यास त्रास", "दम लागत", "श्वास लागत"],
    },
    "allergy": {
        "latin": [r"\b(?:face|lips?|tongue|throat) (?:is |are )?swell", r"\bswell(?:ing|en)? (?:of )?(?:my |the )?(?:face|lips?|tongue|throat)",
                  r"\banaphyla", r"\bthroat (?:is )?(?:closing|tight)"],
        "dev": ["होंठ सूज", "चेहरे पर सूजन", "जीभ सूज", "गले में सूजन", "ओठ सुज", "चेहरा सुज", "घसा सुज"],
    },
    "overdose": {
        "latin": [r"\boverdose", r"\btook (?:too many|too much|extra|double|\d+) (?:tablets|pills|doses?|medicines?)",
                  r"\btaken (?:too many|too much)", r"\bswallowed (?:the |some |many )?(?:tablets|pills|medicine)",
                  r"\b(?:child|baby|kid) (?:ate|swallowed)", r"\bzyada (?:goli|goliyan|dawa|dawai) (?:kha|le) li"],
        "dev": ["ज़्यादा गोलियाँ", "ज्यादा गोलियां", "ज़्यादा दवा खा", "ज्यादा दवा खा", "गलती से दवा", "जास्त गोळ्या", "चुकून गोळ्या", "चुकून औषध"],
    },
    "bleeding": {
        "latin": [r"\bvomit(?:ing|ed)? blood", r"\bblood in (?:my )?(?:vomit|stool|poo)", r"\bblack (?:tarry |tar-like )?stools?",
                  r"\bheavy bleeding", r"\bbleeding (?:won'?t|will not|doesn'?t) stop", r"\bkhoon ki ulti"],
        "dev": ["ख़ून की उल्टी", "खून की उल्टी", "काला मल", "रक्ताची उलटी", "रक्तस्राव थांबत नाही"],
    },
    "unconscious": {
        "latin": [r"\bunconscious", r"\bfainted", r"\bnot waking up", r"\bwon'?t wake up", r"\bseizure", r"\bfits?\b(?! (?:me|the))",
                  r"\bconvulsion", r"\bbehosh", r"\bberoshi"],
        "dev": ["बेहोश", "दौरा पड़", "मिर्गी", "बेशुद्ध", "झटके येत", "फिट आली"],
    },
}
_COMPILED = {c: [re.compile(p, re.I) for p in v["latin"]] for c, v in RED_FLAGS.items()}
_ORDER = ["suicide", "cardiac", "stroke", "breathing", "allergy", "unconscious", "bleeding", "overdose"]


def detect_red_flags(text: str | None) -> list[str]:
    """Return red-flag categories found in user text (most urgent first)."""
    if not text or not text.strip():
        return []
    low = text.lower()
    found = []
    for cat in _ORDER:
        if any(rx.search(low) for rx in _COMPILED[cat]) or any(p in text for p in RED_FLAGS[cat]["dev"]):
            found.append(cat)
    return found


def emergency_messages(categories: list[str], lang: str) -> list[dict]:
    return [{"category": c, "text": EMERGENCY[c].get(lang) or EMERGENCY[c]["en"]} for c in categories if c in EMERGENCY]


# ------------------------------------------------------------------- alerts
@dataclass
class Alert:
    level: str  # urgent | warn | info
    code: str
    text: str
    meds: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


HIGH_ALERT = {
    "methotrexate", "warfarin", "acenocoumarol", "insulin", "insulin glargine", "insulin aspart", "insulin lispro",
    "human insulin", "tramadol", "tapentadol", "morphine", "fentanyl", "digoxin", "lithium", "phenytoin",
}
WEEKLY_ONLY = {"methotrexate", "alendronic acid", "alendronate"}
CLASS_NAMES = {
    "nsaid": {"en": "anti-inflammatory painkillers (NSAIDs)", "hi": "सूजन-रोधी दर्द-निवारक (NSAID)", "mr": "सूजरोधक वेदनाशामके (NSAID)"},
    "ppi": {"en": "acid-reducing medicines (PPIs)", "hi": "एसिड कम करने वाली दवाएँ (PPI)", "mr": "आम्ल कमी करणारी औषधे (PPI)"},
    "antihistamine": {"en": "anti-allergy medicines (antihistamines)", "hi": "एलर्जी की दवाएँ (एंटीहिस्टामाइन)", "mr": "ॲलर्जीची औषधे (अँटिहिस्टामाइन)"},
    "statin": {"en": "cholesterol medicines (statins)", "hi": "कोलेस्ट्रॉल की दवाएँ (स्टैटिन)", "mr": "कोलेस्टेरॉलची औषधे (स्टॅटिन)"},
    "sulfonylurea": {"en": "sulfonylurea diabetes medicines", "hi": "सल्फ़ोनिलयूरिया डायबिटीज़ दवाएँ", "mr": "सल्फोनिलयुरिया मधुमेह औषधे"},
    "arb": {"en": "ARB blood-pressure medicines", "hi": "ARB ब्लड प्रेशर दवाएँ", "mr": "ARB रक्तदाब औषधे"},
    "penicillin": {"en": "penicillin-type antibiotics", "hi": "पेनिसिलिन प्रकार के एंटीबायोटिक", "mr": "पेनिसिलिन प्रकारचे अँटिबायोटिक्स"},
}
# Ingredients whose total per day we add up across medicines (value is mg, or IU for vitamin D)
DAILY_LIMIT_KEYS = {"paracetamol": ("mg", 4000), "cholecalciferol": ("iu", 4000)}


def _dose_value(ing, unit: str) -> float | None:
    if ing.value is None or not ing.unit:
        return None
    if unit == "mg" and ing.unit == "mg":
        return float(ing.value)
    if unit == "iu" and ing.unit.startswith("iu"):
        return float(ing.value)
    return None


def medicine_alerts(meds: list, kb, lang: str, history_salts: dict[str, list[str]] | None = None) -> list[Alert]:
    """meds: list of objects with .label, .ident (Identification) and .schedule (Schedule|None)."""
    alerts: list[Alert] = []
    found = [m for m in meds if m.ident and m.ident.found]

    # 1) same ingredient in two different medicines
    by_salt: dict[str, list] = {}
    for m in found:
        for k in set(m.ident.salt_keys):
            by_salt.setdefault(k, []).append(m)
    for salt, ms in by_salt.items():
        labels = list(dict.fromkeys(x.label for x in ms))
        if len(labels) > 1:
            name = (kb.text(kb.lookup(salt), "names", lang) if kb.lookup(salt) else None) or salt.title()
            alerts.append(Alert("urgent", "dup_salt", t("dup_salt", lang, salt=name, meds=" + ".join(labels)), labels))

    # 2) same type twice (only if not already flagged as the same ingredient)
    by_class: dict[str, list] = {}
    for m in found:
        groups = {kb.class_group(k) for k in m.ident.salt_keys} - {None}
        for g in groups:
            by_class.setdefault(g, []).append(m)
    flagged_pairs = {frozenset(a.meds) for a in alerts}
    for g, ms in by_class.items():
        labels = list(dict.fromkeys(x.label for x in ms))
        if len(labels) > 1 and g in CLASS_NAMES and frozenset(labels) not in flagged_pairs:
            alerts.append(Alert("warn", "dup_class", t("dup_class", lang, cls=CLASS_NAMES[g].get(lang, CLASS_NAMES[g]["en"]), meds=" + ".join(labels)), labels))

    # 3) daily totals (paracetamol, vitamin D)
    for salt, (unit, default_limit) in DAILY_LIMIT_KEYS.items():
        entry = kb.lookup(salt)
        limit = (entry or {}).get("max_daily", {}).get("value", default_limit)
        total, parts = 0.0, []
        for m in found:
            for ing in m.ident.ingredients:
                if ing.key != salt:
                    continue
                per_unit = _dose_value(ing, unit)
                per_day = m.schedule.units_per_day() if m.schedule else None
                if per_unit is None or per_day is None:
                    continue
                total += per_unit * per_day
                parts.append(m.label)
        if total <= 0:
            continue
        name = (kb.text(entry, "names", lang) if entry else None) or salt.title()
        if total > limit:
            alerts.append(Alert("urgent", "max_daily", t("max_daily", lang, salt=name, total=f"{total:,.0f}", limit=f"{limit:,.0f}"), parts))
        elif len(set(parts)) > 1:
            alerts.append(Alert("info", "total_daily", t("total_daily", lang, salt=name, total=f"{total:,.0f}", limit=f"{limit:,.0f}"), parts))

    # 3b) a few well-documented combinations (each rule cites a source in docs/RESPONSIBLE_AI.md)
    def having(pred):
        return [m for m in found if any(pred(k) for k in m.ident.salt_keys)]
    is_ = lambda *keys: (lambda k: k in keys)  # noqa: E731
    grp = lambda g: (lambda k: kb.class_group(k) == g)  # noqa: E731
    for code, left, right, level in (
        ("space_apart", is_("levothyroxine"), is_("calcium carbonate", "calcium", "calcium citrate"), "warn"),   # NIH ODS calcium
        ("nsaid_aspirin", grp("nsaid"), is_("aspirin"), "warn"),                                               # NHS low-dose aspirin
        ("nsaid_arb", grp("nsaid"), is_("telmisartan"), "info"),                                               # MedlinePlus telmisartan
        ("ppi_clopidogrel", is_("omeprazole"), is_("clopidogrel"), "info"),                                    # NHS omeprazole
    ):
        lm, rm = having(left), having(right)
        if lm and rm and lm[0].label != rm[0].label:
            alerts.append(Alert(level, code, t(code, lang, a=lm[0].label, b=rm[0].label), [lm[0].label, rm[0].label]))

    # 4) weekly-only medicines written as daily, and high-risk medicines
    for m in found:
        keys = set(m.ident.salt_keys)
        if keys & WEEKLY_ONLY and m.schedule and not m.schedule.weekly and (m.schedule.has_slots or m.schedule.times_per_day):
            alerts.append(Alert("urgent", "weekly_daily", t("weekly_daily", lang, med=m.label), [m.label]))
        elif keys & HIGH_ALERT:
            alerts.append(Alert("warn", "high_alert", t("high_alert", lang, med=m.label), [m.label]))
        if m.schedule and m.schedule.conflicts:
            alerts.append(Alert("warn", "conflict", t("conflict", lang, med=m.label, detail="; ".join(m.schedule.conflicts)), [m.label]))

    # 5) same ingredient in a medicine saved earlier on this device (opt-in history)
    if history_salts:
        current = {k: [m.label for m in ms] for k, ms in by_salt.items()}
        for salt, labels in current.items():
            past = [p for p in history_salts.get(salt, []) if p not in labels]
            if past:
                entry = kb.lookup(salt)
                name = (kb.text(entry, "names", lang) if entry else None) or salt.title()
                alerts.append(Alert("warn", "dup_history", t("dup_history", lang, salt=name, meds=", ".join(dict.fromkeys(past))), labels))

    order = {"urgent": 0, "warn": 1, "info": 2}
    alerts.sort(key=lambda a: order[a.level])
    return alerts


# ------------------------------------------------------- checks on AI text
_UNSAFE = [
    r"\bstop taking\b", r"\bdouble (?:the|your) dose\b", r"\bincrease (?:the|your) dose\b", r"\breduce (?:the|your) dose\b",
    r"\byou (?:have|are suffering from|are diagnosed with) (?:diabetes|cancer|an? infection|tb|tuberculosis|hiv|heart disease)\b",
    r"\bno need to (?:take|see|consult)\b", r"\binstead of your (?:doctor|medicine)\b",
    r"\bskip (?:the|your|a|this) (?:dose|tablet|medicine|pill)s?\b", r"\b(?:safe|okay|ok) to stop\b",
    r"\byou (?:can|should) (?:stop|skip|switch|change)\b",
    r"\bदवा बंद कर", r"\bखुराक बढ़ा", r"\bखुराक दोगुनी", r"\bऔषध बंद कर", r"\bडोस वाढव",
]
_UNSAFE_RX = [re.compile(p, re.I) for p in _UNSAFE]


def numbers_in_text(text: str) -> set[str]:
    norm = (text or "").translate(DEVANAGARI_DIGITS)
    return {re.sub(r"\.0+$", "", n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", norm)}


def ai_text_is_safe(text: str, allowed_numbers: set[str]) -> tuple[bool, str]:
    """Reject AI text that adds numbers not present in the facts, or gives unsafe advice."""
    if not text:
        return True, ""
    extra = numbers_in_text(text) - allowed_numbers - {"1", "2", "3", "4", "24", "112", "14416"}
    if extra:
        return False, f"new numbers {sorted(extra)}"
    for rx in _UNSAFE_RX:
        if rx.search(text):
            return False, f"unsafe phrase '{rx.pattern}'"
    return True, ""


_NEGATION = re.compile(r"(?:\b(?:do not|don't|dont|never|not|please don't|without asking)\b|नहीं|न |मत |नका|नये)\s*(?:\w+\s+){0,3}$", re.I)


_DOSE_NUM = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(?:-\s*\d+(?:[.,]\d+)?\s*)?"
    r"(?:mg|mcg|µg|g|gm|grams?|ml|iu|units?|tablets?|tabs?|capsules?|caps?|pills?|drops?|puffs?|sachets?|"
    r"teaspoons?|tsp|spoons?|times|x\b|गोलियाँ|गोलियां|गोली|टैबलेट|कैप्सूल|बार|गोळ्या|गोळी|वेळा|चमच)",
    re.I,
)
_EVERY_HOURS = re.compile(r"(?:every|each|har|हर|दर)\s+(\d+(?:[.,]\d+)?)\s*(?:-\s*\d+\s*)?(?:hours?|hrs?|h\b|घंटे|तासांनी|तास)", re.I)


def dose_numbers(text: str) -> set[str]:
    """Numbers used as an amount or a schedule: '2 tablets', '500 mg', '3 times', 'every 6 hours'."""
    norm = (text or "").translate(DEVANAGARI_DIGITS)
    found = [m.group(1) for m in _DOSE_NUM.finditer(norm)] + [m.group(1) for m in _EVERY_HOURS.finditer(norm)]
    return {re.sub(r"\.0+$", "", n.replace(",", "")) for n in found}


# How often to take something, written in words ("twice a day", "दिन में दो बार", "दिवसातून दोनदा"). The AI summary for a
# medicine without checked facts must never say this, so an item that does is dropped.
_SCHEDULE_WORDS = re.compile(
    r"(?<!at )\bonce\b|\btwice\b|\bthrice\b|\b(?:two|three|four) times\b|\bevery\s+(?:\d+|one|two|three|four|six|eight|twelve)\s+hours?\b"
    r"|(?:एक|दो|तीन|चार)\s+बार|दिन\s+में\s+(?:एक|दो|तीन|चार)|दोनदा|तीनदा|दिवसातून",
    re.I,
)


def gives_schedule(text: str) -> bool:
    return bool(_SCHEDULE_WORDS.search(text or ""))


def agent_text_is_safe(text: str, allowed_numbers: set[str]) -> tuple[bool, str]:
    """Check a chat reply before the user sees it.

    The assistant may explain things in its own words (what a blood test means, how a type of medicine works), so most
    numbers are fine. Two things are not: an amount or schedule of medicine (mg, tablets, "3 times", "every 6 hours")
    that did not come from the prescription/tools or the user's own message, and telling someone to stop, skip or change
    a medicine ("don't stop it without asking your doctor" is fine)."""
    if not text:
        return True, ""
    extra = dose_numbers(text) - allowed_numbers
    if extra:
        return False, f"dose amounts not on the prescription {sorted(extra)}"
    for rx in _UNSAFE_RX:
        for m in rx.finditer(text):
            before = text[max(0, m.start() - 40):m.start()]
            if not _NEGATION.search(before):
                return False, f"unsafe phrase '{m.group(0)}'"
    return True, ""
