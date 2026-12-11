"""Privacy shield: hide personal details BEFORE anything is sent to an AI service.

What runs on your own computer (no internet needed):
  1. Re-encode the photo -> removes hidden EXIF metadata such as GPS location.
  2. Local OCR (Tesseract) finds printed text; we black out phone numbers, emails,
     Aadhaar/ABHA-style IDs, registration numbers, "Name:"/"Patient:" fields,
     doctor-name and address lines.
  3. Optional "hide top area" (letterheads usually sit at the top).
  4. The user can paint over anything else in the app before sending.
The user sees exactly the image the AI will see ("What the AI sees").
Handwritten names are hard for OCR, so the app always asks the user to check.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageOps

# Tesseract splits its work across several threads by default. On a server that gets only a slice of one processor
# (Render's free plan: 0.1 CPU) the threads mostly wait for each other and use up that slice: hiding personal details
# took about 60 s there instead of about 10. One thread finds exactly the same words in the same places.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

PHONE_RX = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
LANDLINE_RX = re.compile(r"(?<!\d)0\d{2,4}[\s-]\d{6,8}(?!\d)")
EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
AADHAAR_RX = re.compile(r"(?<!\d)\d{4}\s?\d{4}\s?\d{4}(?!\d)")
ABHA_RX = re.compile(r"(?<!\d)\d{2}-\d{4}-\d{4}-\d{4}(?!\d)|\b[\w.]+@(?:abdm|sbx)\b", re.I)
PAN_RX = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
PIN_RX = re.compile(r"(?<!\d)[1-9]\d{2}\s?\d{3}(?!\d)")
ADDRESS_WORDS = re.compile(
    r"\b(?:road|rd|marg|nagar|lane|colony|society|soc|flat|floor|sector|near|opp|opposite|chowk|peth|wadi|"
    r"pune|mumbai|delhi|nagpur|nashik|thane|bengaluru|bangalore|chennai|hyderabad|kolkata|dist|district|pin|pincode)\b",
    re.I,
)
DOCTOR_LINE = re.compile(r"^\s*(?:dr\.?|doctor)\s+[a-z]|\b(?:m\.?b\.?b\.?s|m\.?d\.?\s|m\.?s\.?\s*\(|d\.?n\.?b|consultant|physician|surgeon)\b", re.I)
REG_LINE = re.compile(r"\b(?:reg(?:d|n|istration)?\.?\s*no|mci|mmc|nmc|kmc|registration)\b", re.I)
# field labels whose VALUE (to the right) is personal: we hide the value area
NAME_LABEL = re.compile(r"^(?:name|patient|pt|mr|mrs|ms|smt|shri|shree|kumari|uhid|mrn|abha|aadhaar|aadhar|address|addr|mob|mobile|phone|ph|tel|contact|email|e-mail)\b\.?:?$", re.I)
STOP_LABEL = re.compile(r"^(?:age|sex|gender|date|dt|wt|weight|ht|height|bp|pulse|temp)\b", re.I)


@dataclass
class RedactionReport:
    ocr_available: bool
    items: list[dict] = field(default_factory=list)  # {"kind": "phone", "note": "..."}
    boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    hidden_top_pct: int = 0

    def summary(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for it in self.items:
            out[it["kind"]] = out.get(it["kind"], 0) + 1
        return out


def tesseract_available() -> bool:
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _ocr_langs() -> str:
    try:
        import pytesseract

        have = set(pytesseract.get_languages(config=""))
    except Exception:
        return "eng"
    langs = [l for l in ("eng", "hin", "mar") if l in have]
    return "+".join(langs) or "eng"


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_clean_image(src, max_side: int = 1600) -> Image.Image:
    """Open an image, apply camera rotation, drop ALL metadata (EXIF/GPS), shrink if huge."""
    img = Image.open(src) if not isinstance(src, Image.Image) else src
    if getattr(img, "format", None) == "JPEG" and max(img.size) > max_side:
        # Big camera JPEGs: let the decoder read them at 1/2, 1/4 or 1/8 size straight away (much less memory and
        # time on a small server). The result is still at least max_side, then shrunk exactly as before.
        s = max_side / max(img.size)
        img.draft(None, (max(1, round(img.size[0] * s)), max(1, round(img.size[1] * s))))
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    clean = Image.new("RGB", img.size)
    clean.paste(img)  # copying pixels only -> no metadata survives
    return clean


def to_jpeg_bytes(img: Image.Image, quality: int = 90) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=quality)  # no exif argument -> none written
    return buf.getvalue()


def _lines_from_ocr(img: Image.Image) -> list[list[dict]]:
    import pytesseract

    data = pytesseract.image_to_data(img, lang=_ocr_langs(), output_type=pytesseract.Output.DICT, config="--psm 3")
    lines: dict[tuple, list[dict]] = {}
    for i, word in enumerate(data["text"]):
        w = (word or "").strip()
        if not w:
            continue
        try:
            conf = float(data["conf"][i])
        except Exception:
            conf = -1
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append({
            "text": w, "conf": conf, "left": data["left"][i], "top": data["top"][i],
            "width": data["width"][i], "height": data["height"][i],
        })
    return [sorted(v, key=lambda d: d["left"]) for _, v in sorted(lines.items())]


def _box(words: list[dict], pad: int = 4) -> tuple[int, int, int, int]:
    l = min(w["left"] for w in words) - pad
    t = min(w["top"] for w in words) - pad
    r = max(w["left"] + w["width"] for w in words) + pad
    b = max(w["top"] + w["height"] for w in words) + pad
    return (max(l, 0), max(t, 0), r, b)


def _span_words(words: list[dict], line: str, start: int, end: int) -> list[dict]:
    """Words whose characters overlap line[start:end] (line = ' '.join(words))."""
    out, pos = [], 0
    for w in words:
        a, b = pos, pos + len(w["text"])
        if a < end and b > start:
            out.append(w)
        pos = b + 1
    return out


def find_pii_boxes(img: Image.Image) -> RedactionReport:
    if not tesseract_available():
        return RedactionReport(ocr_available=False)
    report = RedactionReport(ocr_available=True)
    W, H = img.size
    for words in _lines_from_ocr(img):
        line = " ".join(w["text"] for w in words)
        hit_any = False
        # whole-line hides: doctor letterhead name/degree, registration number, address
        if DOCTOR_LINE.search(line):
            report.boxes.append(_box(words)); report.items.append({"kind": "doctor_details"}); hit_any = True
        elif REG_LINE.search(line):
            report.boxes.append(_box(words)); report.items.append({"kind": "registration_no"}); hit_any = True
        elif PIN_RX.search(line) and ADDRESS_WORDS.search(line):
            report.boxes.append(_box(words)); report.items.append({"kind": "address"}); hit_any = True
        # pattern hides inside the line
        for kind, rx in (("phone", PHONE_RX), ("phone", LANDLINE_RX), ("email", EMAIL_RX), ("id_number", ABHA_RX),
                         ("id_number", AADHAAR_RX), ("id_number", PAN_RX)):
            for m in rx.finditer(line):
                ws = _span_words(words, line, m.start(), m.end())
                if ws:
                    report.boxes.append(_box(ws)); report.items.append({"kind": kind}); hit_any = True
        # field labels like "Name:" -> hide the value area to the right (works even if handwriting isn't read)
        for i, w in enumerate(words):
            if NAME_LABEL.match(w["text"]):
                h = max(w["height"], 18)
                left = w["left"] + w["width"] + 2
                right = W - 4
                for nxt in words[i + 1:]:
                    if STOP_LABEL.match(nxt["text"]):
                        right = nxt["left"] - 4
                        break
                top = max(w["top"] - int(0.8 * h), 0)
                bottom = min(w["top"] + int(1.8 * h), H)
                if right - left > 10:
                    report.boxes.append((left, top, right, bottom))
                    kind = "name" if re.match(r"(?i)name|patient|pt|mr|mrs|ms|smt|shri|shree|kumari", w["text"]) else "contact_or_id"
                    report.items.append({"kind": kind}); hit_any = True
        _ = hit_any
    return report


def redact_image(img: Image.Image, hide_top_pct: int = 0, auto: bool = True) -> tuple[Image.Image, RedactionReport]:
    """Return a copy of the image with personal details blacked out, plus what was hidden."""
    out = img.copy()
    report = find_pii_boxes(out) if auto else RedactionReport(ocr_available=tesseract_available())
    draw = ImageDraw.Draw(out)
    for (l, t, r, b) in report.boxes:
        draw.rectangle([l, t, r, b], fill=(0, 0, 0))
    if hide_top_pct and hide_top_pct > 0:
        h = int(out.size[1] * min(hide_top_pct, 60) / 100)
        draw.rectangle([0, 0, out.size[0], h], fill=(0, 0, 0))
        report.hidden_top_pct = int(hide_top_pct)
    return out, report


# ------------------------------------------------------------------ text
_TEXT_RULES = [
    ("[PHONE]", PHONE_RX), ("[PHONE]", LANDLINE_RX), ("[EMAIL]", EMAIL_RX), ("[ID]", ABHA_RX),
    ("[ID]", AADHAAR_RX), ("[ID]", PAN_RX),
    ("[NAME]", re.compile(r"(?i)\b(?:my name is|i am|this is|mera naam|maza nav|majha nav)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")),
]


def redact_text(text: str) -> tuple[str, list[str]]:
    """Mask personal details in typed text before it is sent to an AI."""
    found: list[str] = []
    out = text or ""
    for tag, rx in _TEXT_RULES:
        if tag == "[NAME]":
            def _name(m):
                found.append(tag)
                return m.group(0).replace(m.group(1), tag)
            out = rx.sub(_name, out)
        else:
            if rx.search(out):
                found.append(tag)
            out = rx.sub(tag, out)
    return out, found
