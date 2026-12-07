"""Decode Indian prescription shorthand with fixed rules (no AI).

Examples it understands:
    1-0-1, 1-1-1, 0-0-1, ½-0-½, 1-1-1-1      (morning - afternoon - [evening] - night)
    OD, BD, BID, TDS, TID, QID, QDS, HS, SOS, PRN, STAT, q8h
    AC / before food, PC / after food, BBF, empty stomach, khane ke baad
    x 5 days, 5/7, 2/52, 1/12, for 2 weeks, continue, till next visit
    once a week (methotrexate!), alternate days

Because this is rule-based, the same input always gives the same answer.
This decoded schedule is what we show patients as "how to take it",
so a translation model can never change a dose.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_FRACTION_CHARS = {"½": 0.5, "¼": 0.25, "¾": 0.75}


@dataclass
class Schedule:
    morning: float = 0.0
    afternoon: float = 0.0
    evening: float = 0.0
    night: float = 0.0
    times_per_day: float | None = None  # when only a count is known (e.g. "BD")
    every_hours: int | None = None
    as_needed: bool = False  # SOS / PRN
    weekly: bool = False  # once a week
    alternate_days: bool = False
    bedtime: bool = False  # HS
    stat: bool = False  # one dose immediately
    food: str | None = None  # before | after | with | empty
    dose_amount: float | None = None
    dose_unit: str | None = None  # tablet | capsule | ml | puff | drop | application | sachet | unit
    duration_days: int | None = None
    duration_note: str | None = None  # continue | until_review
    conflicts: list[str] = field(default_factory=list)
    unparsed: list[str] = field(default_factory=list)
    source_text: str = ""

    # ------------------------------------------------------------ helpers
    @property
    def has_slots(self) -> bool:
        return any(v > 0 for v in (self.morning, self.afternoon, self.evening, self.night))

    def intakes_per_day(self) -> float | None:
        if self.as_needed or self.stat or self.weekly:
            return None
        if self.has_slots:
            return float(sum(1 for v in (self.morning, self.afternoon, self.evening, self.night) if v > 0))
        if self.times_per_day:
            return float(self.times_per_day)
        if self.every_hours:
            return 24.0 / self.every_hours
        return None

    def units_per_day(self) -> float | None:
        """Tablets (or ml, puffs...) per day, if the prescription makes it clear."""
        if self.as_needed or self.stat or self.weekly:
            return None
        if self.has_slots:
            return self.morning + self.afternoon + self.evening + self.night
        n = self.intakes_per_day()
        if n is None:
            return None
        return n * (self.dose_amount if self.dose_amount else 1.0)

    def is_empty(self) -> bool:
        return not (
            self.has_slots
            or self.times_per_day
            or self.every_hours
            or self.as_needed
            or self.weekly
            or self.alternate_days
            or self.bedtime
            or self.stat
        )

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Schedule":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


# ---------------------------------------------------------------- patterns
_TOK = r"(?:\d+\s*/\s*\d+|\d+(?:\.\d+)?\s*[½¼¾]?|[½¼¾])"
_SEP = r"\s*[-–—+]\s*"
SLOT_RE = re.compile(rf"(?<![\d/.])({_TOK}){_SEP}({_TOK}){_SEP}({_TOK})(?:{_SEP}({_TOK}))?(?![\d/])")

WEEKLY_RE = re.compile(r"\b(?:once\s+(?:a|every|per)\s+week|once\s+weekly|weekly|every\s+week|1\s*/\s*week|o\.?\s*w\.?)\b")
ALT_RE = re.compile(r"\b(?:alternate\s+days?|alt\.?\s+days?|every\s+other\s+day)\b")
STAT_RE = re.compile(r"\bstat\b")
SOS_RE = re.compile(
    r"\b(?:s\.?\s*o\.?\s*s|p\.?\s*r\.?\s*n|as\s+(?:needed|required)|when\s+(?:needed|required)|if\s+(?:needed|required)|"
    r"if\s+(?:pain|fever|needed)|only\s+when\s+needed|jarurat|zarurat)\b"
)
EVERY_H_RE = re.compile(r"\b(?:q\s*|every\s+)(\d{1,2})\s*(?:h|hr|hrs|hours?)\b")
TIMES_RE = [
    (re.compile(r"\b(?:q\.?\s*i\.?\s*d|q\.?\s*d\.?\s*s|four\s+times\s+(?:a|per)\s+day|4\s*times\s*(?:a|per)?\s*day)\b"), 4),
    (re.compile(r"\b(?:t\.?\s*d\.?\s*s|t\.?\s*i\.?\s*d|thrice(?:\s+a)?(?:\s+daily)?|three\s+times\s+(?:a|per)\s+day|3\s*times\s*(?:a|per)?\s*day)\b"), 3),
    (re.compile(r"\b(?:b\.?\s*i\.?\s*d|b\.?\s*d|twice(?:\s+a)?(?:\s+daily|\s+day)?|two\s+times\s+(?:a|per)\s+day|2\s*times\s*(?:a|per)?\s*day)\b"), 2),
    (re.compile(r"\b(?:o\.?\s*d|q\.?\s*d|once\s+(?:a\s+)?daily|once\s+a\s+day|daily|1\s*time\s*(?:a|per)?\s*day|every\s+day)\b"), 1),
]
HS_RE = re.compile(r"\b(?:h\.?\s*s|at\s+bed\s*time|bed\s*time|before\s+sleep(?:ing)?)\b")
NIGHT_HINT = re.compile(r"\b(?:at\s+night|night|raat|ratri|after\s+dinner|before\s+dinner)\b")
MORNING_HINT = re.compile(r"\b(?:morning|subah|sakali|before\s+breakfast|after\s+breakfast|b\.?\s*b\.?\s*f)\b")
AFTERNOON_HINT = re.compile(r"\b(?:afternoon|after\s+lunch|before\s+lunch|dopahar|dupari)\b")

FOOD_EMPTY = re.compile(r"\b(?:empty\s+stomach|khali\s+pet)\b")
FOOD_BEFORE = re.compile(
    r"\b(?:a\.?\s*c|before\s+(?:food|meals?|breakfast|lunch|dinner|eating)|b\.?\s*b\.?\s*f|khane\s+se\s+pehle|khana\s+khane\s+se\s+pehle)\b"
)
FOOD_AFTER = re.compile(
    r"\b(?:p\.?\s*c|after\s+(?:food|meals?|breakfast|lunch|dinner|eating)|khane\s+ke\s+baad|khana\s+khane\s+ke\s+baad)\b"
)
FOOD_WITH = re.compile(r"\b(?:with\s+(?:food|meals?|milk))\b")
# Devanagari phrases are matched as plain substrings (\b does not work well inside Indic words)
DEV_FOOD = [
    ("empty", ["खाली पेट", "उपाशीपोटी", "रिकाम्या पोटी"]),
    ("after", ["खाने के बाद", "खाना खाने के बाद", "भोजन के बाद", "जेवणानंतर", "जेवल्यानंतर"]),
    ("before", ["खाने से पहले", "खाना खाने से पहले", "भोजन से पहले", "जेवणापूर्वी", "जेवणाआधी"]),
    ("with", ["खाने के साथ", "जेवणासोबत"]),
]
DEV_HS = ["सोते समय", "सोने से पहले", "झोपण्यापूर्वी", "झोपताना"]
DEV_SOS = ["ज़रूरत", "जरूरत", "गरज असल्यास", "गरज असेल"]
DEV_WEEKLY = ["हफ्ते में एक बार", "हफ़्ते में एक बार", "सप्ताह में एक बार", "आठवड्यातून एकदा"]

DOSE_RE = re.compile(
    r"(\d+\s*/\s*\d+|\d+(?:\.\d+)?\s*[½¼¾]?|[½¼¾])\s*"
    r"(tabs?|tablets?|caps?|capsules?|ml|mls|tsp|tsf|teaspoons?|puffs?|drops?|sachets?|units?|iu)\b"
)
DUR_RE = re.compile(
    r"(?:x|×|\*|for)?\s*(\d{1,3})\s*(days?|d|din|weeks?|wks?|w|months?|mths?|mon)\b"
)
DUR_FRACTION_RE = re.compile(r"(?<![\d/])(\d{1,2})\s*/\s*(7|52|12)(?![\d/])")
DEV_DUR_RE = re.compile(r"(\d{1,3})\s*(दिन|दिवस|हफ्ते|हफ़्ते|आठवडे|महीने|महिने)")
CONTINUE_RE = re.compile(r"\b(?:cont(?:inue|d)?\.?|to\s+continue|life\s*long|long\s*term|regularly)\b")
REVIEW_RE = re.compile(r"\b(?:till|until|untill)\s+(?:next\s+)?(?:visit|review|follow[\s-]*up)|next\s+visit\b")

_UNIT_NORMAL = {
    "tab": "tablet", "tabs": "tablet", "tablet": "tablet", "tablets": "tablet",
    "cap": "capsule", "caps": "capsule", "capsule": "capsule", "capsules": "capsule",
    "ml": "ml", "mls": "ml", "tsp": "ml", "tsf": "ml", "teaspoon": "ml", "teaspoons": "ml",
    "puff": "puff", "puffs": "puff", "drop": "drop", "drops": "drop",
    "sachet": "sachet", "sachets": "sachet", "unit": "unit", "units": "unit", "iu": "unit",
}
_FORM_UNIT = {
    "tablet": "tablet", "capsule": "capsule", "syrup": "ml", "drops": "drop", "inhaler": "puff",
    "cream": "application", "gel": "application", "ointment": "application", "powder": "sachet",
}


def to_number(tok: str) -> float | None:
    """'1' -> 1.0, '½' -> 0.5, '1/2' -> 0.5, '1½' -> 1.5"""
    tok = (tok or "").strip()
    if not tok:
        return None
    if tok in _FRACTION_CHARS:
        return _FRACTION_CHARS[tok]
    m = re.fullmatch(r"(\d+)\s*([½¼¾])", tok)
    if m:
        return float(m.group(1)) + _FRACTION_CHARS[m.group(2)]
    m = re.fullmatch(r"(\d+)\s*/\s*(\d+)", tok)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return round(a / b, 3) if b else None
    m = re.fullmatch(r"\d+(?:\.\d+)?", tok)
    if m:
        return float(tok)
    return None


def normalize_text(text: str) -> str:
    text = (text or "").translate(DEVANAGARI_DIGITS)
    text = text.replace("–", "-").replace("—", "-").replace("×", "x")
    return re.sub(r"\s+", " ", text).strip()


def parse_sig(
    frequency: str | None = None,
    timing: str | None = None,
    duration: str | None = None,
    dose: str | None = None,
    instructions: str | None = None,
    form: str | None = None,
) -> Schedule:
    """Combine all instruction fields of one medicine into a Schedule."""
    core_parts = [str(p) for p in (frequency, dose, timing, duration) if p and str(p).strip()]
    core = normalize_text(" ; ".join(core_parts))
    extra = normalize_text(str(instructions)) if instructions and str(instructions).strip() else ""
    original = " ; ".join(core_parts + ([str(instructions)] if extra else []))
    # core fields first, so their character positions are the start of `text`
    text = core + (" ; " + extra if extra else "")
    low = text.lower()
    s = Schedule(source_text=original)
    consumed: list[tuple[int, int]] = []

    def mark(m: re.Match) -> None:
        consumed.append(m.span())

    # 1) morning-afternoon-(evening)-night pattern like 1-0-1
    m = SLOT_RE.search(low)
    if m:
        vals = [to_number(g) if g is not None else None for g in m.groups()]
        present = [v for v in vals if v is not None]
        if present and all(v <= 4 for v in present):
            if vals[3] is None:
                s.morning, s.afternoon, s.night = vals[0] or 0.0, vals[1] or 0.0, vals[2] or 0.0
            else:
                s.morning, s.afternoon, s.evening, s.night = (v or 0.0 for v in vals)
            mark(m)

    # 2) special frequencies
    if (m := WEEKLY_RE.search(low)) or any(p in text for p in DEV_WEEKLY):
        s.weekly = True
        if m:
            mark(m)
    if m := ALT_RE.search(low):
        s.alternate_days = True
        mark(m)
    if m := STAT_RE.search(low):
        s.stat = True
        mark(m)
    if (m := SOS_RE.search(low)) or any(p in text for p in DEV_SOS):
        s.as_needed = True
        if m:
            mark(m)
    if m := EVERY_H_RE.search(low):
        hours = int(m.group(1))
        if 1 <= hours <= 24:
            s.every_hours = hours
        mark(m)

    # 3) counts (OD/BD/TDS/QID) — only if not weekly
    if not s.weekly:
        for rx, n in TIMES_RE:
            m = rx.search(low)
            if m:
                mark(m)
                if s.has_slots:
                    slots = sum(1 for v in (s.morning, s.afternoon, s.evening, s.night) if v > 0)
                    if slots != n:
                        s.conflicts.append(f"'{m.group(0).strip()}' means {n} time(s) a day, but the pattern shows {slots}")
                else:
                    s.times_per_day = float(n)
                break

    # 4) bedtime
    if (m := HS_RE.search(low)) or any(p in text for p in DEV_HS):
        s.bedtime = True
        if m:
            mark(m)
        if not s.has_slots and not s.times_per_day and not s.weekly and not s.as_needed:
            s.night = 1.0

    # 5) food timing
    if (m := FOOD_EMPTY.search(low)):
        s.food = "empty"; mark(m)
    elif (m := FOOD_BEFORE.search(low)):
        s.food = "before"; mark(m)
    elif (m := FOOD_AFTER.search(low)):
        s.food = "after"; mark(m)
    elif (m := FOOD_WITH.search(low)):
        s.food = "with"; mark(m)
    else:
        for kind, phrases in DEV_FOOD:
            if any(p in text for p in phrases):
                s.food = kind
                break

    # 6) time-of-day hints when no explicit pattern / count
    if not s.has_slots and not s.weekly and not s.as_needed and not s.stat:
        hint_slots = []
        if MORNING_HINT.search(low):
            hint_slots.append("morning")
        if AFTERNOON_HINT.search(low):
            hint_slots.append("afternoon")
        if NIGHT_HINT.search(low) and not s.bedtime:
            hint_slots.append("night")
        if hint_slots and (s.times_per_day is None or s.times_per_day == len(hint_slots)):
            for h in hint_slots:
                setattr(s, h, 1.0)
            s.times_per_day = None

    # 7) dose amount per intake
    if m := DOSE_RE.search(low):
        amount = to_number(m.group(1))
        unit = _UNIT_NORMAL.get(m.group(2), m.group(2))
        if m.group(2) in {"tsp", "tsf", "teaspoon", "teaspoons"} and amount:
            amount *= 5
        s.dose_amount, s.dose_unit = amount, unit
        mark(m)
    elif dose:
        amt = to_number(normalize_text(dose).split(" ")[0])
        if amt:
            s.dose_amount = amt
    if not s.dose_unit:
        s.dose_unit = _FORM_UNIT.get((form or "").lower(), "tablet" if not form else "unit")
    if s.has_slots and s.dose_amount is None:
        # in a 1-0-1 pattern the numbers ARE the amounts
        s.dose_amount = None

    # 8) duration
    if m := DUR_FRACTION_RE.search(low):
        n, denom = int(m.group(1)), m.group(2)
        s.duration_days = n * {"7": 1, "52": 7, "12": 30}[denom]
        mark(m)
    elif m := DUR_RE.search(low):
        n, unit = int(m.group(1)), m.group(2)
        mult = 1
        if unit.startswith("w"):
            mult = 7
        elif unit.startswith("m"):
            mult = 30
        s.duration_days = n * mult
        mark(m)
    elif m := DEV_DUR_RE.search(text):
        n, unit = int(m.group(1)), m.group(2)
        mult = 7 if unit in {"हफ्ते", "हफ़्ते", "आठवडे"} else 30 if unit in {"महीने", "महिने"} else 1
        s.duration_days = n * mult
    if m := CONTINUE_RE.search(low):
        s.duration_note = "continue"; mark(m)
    elif m := REVIEW_RE.search(low):
        s.duration_note = "until_review"; mark(m)

    # 9) anything left in the instruction codes that we did not understand
    #    (shown to the user, never guessed). Free-text instructions are shown as written.
    leftover = list(low[: len(core)])
    for a, b in consumed:
        for i in range(a, min(b, len(leftover))):
            leftover[i] = " "
    rest = re.sub(r"[;:,.()\[\]\-/+x*]", " ", "".join(leftover))
    stop = {
        "tab", "tabs", "tablet", "tablets", "cap", "caps", "capsule", "syp", "syrup", "and", "the", "to", "be",
        "taken", "take", "a", "of", "for", "in", "at", "with", "after", "before", "food", "times", "day", "days",
        "daily", "dose", "mg", "ml", "each", "per", "then", "one", "two", "three", "sos", "ke", "se", "baad",
        "pehle", "khane", "khana", "local", "application", "apply", "on", "affected", "area", "orally", "oral",
        "by", "mouth", "water", "glass", "swallow", "whole", "do", "not", "chew", "only", "when", "needed",
    }
    leftover_words = [w for w in rest.split() if w not in stop and not w.isdigit() and len(w) > 1]
    devanagari = re.findall(r"[ऀ-ॿ]+", text)
    if leftover_words and not devanagari:
        s.unparsed = leftover_words[:6]
    return s
