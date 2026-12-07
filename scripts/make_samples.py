"""Create SYNTHETIC sample prescriptions (no real patient data) + their ground truth.

    python scripts/make_samples.py

Writes:
  samples/*.png               images (each is watermarked "SYNTHETIC SAMPLE")
  samples/ground_truth.json   what is really written on each sample (used by tests/eval)
  data/demo_cache.json        saved readings so the demo works even without internet / API key

All names, phone numbers, IDs and addresses below are made up.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rxsaathi.reader import image_fingerprint  # noqa: E402
from rxsaathi.privacy import load_clean_image  # noqa: E402

SAMPLES = ROOT / "samples"
ASSETS = ROOT / "assets"
HAND = str(ASSETS / "Kalam-Regular.ttf")
HAND_B = str(ASSETS / "Kalam-Bold.ttf")
DEV = str(ASSETS / "NotoSansDevanagari.ttf")
PRINT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
PRINT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
INK = (28, 40, 110)
W, H = 1100, 1500


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:  # on machines without DejaVu, fall back to the bundled Devanagari font (has Latin too)
        return ImageFont.truetype(DEV, size)


def handwrite(img: Image.Image, xy, text: str, size: int = 36, rnd: random.Random | None = None, bold=False) -> None:
    rnd = rnd or random.Random(0)
    f = font(HAND_B if bold else HAND, size)
    bbox = f.getbbox(text)
    layer = Image.new("RGBA", (bbox[2] + 40, bbox[3] + 40), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((20, 10), text, font=f, fill=INK + (235,))
    layer = layer.rotate(rnd.uniform(-1.6, 1.6), resample=Image.BICUBIC, expand=True)
    img.paste(layer, (int(xy[0]), int(xy[1] + rnd.uniform(-3, 3))), layer)


def scribble(draw: ImageDraw.ImageDraw, x0: int, y0: int, width: int, rnd: random.Random) -> None:
    pts = []
    for i in range(0, width, 6):
        pts.append((x0 + i, y0 + 18 + 14 * math.sin(i / rnd.uniform(5, 11)) + rnd.uniform(-6, 6)))
    draw.line(pts, fill=INK, width=3)
    pts2 = [(x + rnd.uniform(-4, 4), y + rnd.uniform(-10, 10)) for x, y in pts[::2]]
    draw.line(pts2, fill=INK, width=2)


def signature(draw: ImageDraw.ImageDraw, x: int, y: int, rnd: random.Random) -> None:
    pts = [(x + i * 7, y + 22 * math.sin(i / 2.3) + rnd.uniform(-5, 5)) for i in range(28)]
    draw.line(pts, fill=INK, width=3)


def letterhead(img: Image.Image, doc: dict) -> int:
    d = ImageDraw.Draw(img)
    teal = (12, 92, 99)
    d.text((60, 40), doc["name"], font=font(PRINT_B, 40), fill=teal)
    d.text((60, 96), doc["degree"], font=font(PRINT, 24), fill=teal)
    d.text((60, 132), doc["clinic"], font=font(PRINT_B, 24), fill=(40, 40, 40))
    d.text((60, 166), doc["address"], font=font(PRINT, 21), fill=(60, 60, 60))
    d.text((60, 198), doc["contact"], font=font(PRINT, 21), fill=(60, 60, 60))
    d.text((60, 228), doc["reg"], font=font(PRINT, 19), fill=(90, 90, 90))
    d.rectangle([40, 266, W - 40, 271], fill=teal)
    return 290


def patient_block(img: Image.Image, y: int, name: str, age: str, date: str, rnd: random.Random) -> int:
    d = ImageDraw.Draw(img)
    lab = font(PRINT, 24)
    d.text((60, y + 14), "Name:", font=lab, fill=(70, 70, 70))
    handwrite(img, (150, y - 4), name, 36, rnd)
    d.text((560, y + 14), "Age/Sex:", font=lab, fill=(70, 70, 70))
    handwrite(img, (672, y - 4), age, 34, rnd)
    d.text((845, y + 14), "Date:", font=lab, fill=(70, 70, 70))
    handwrite(img, (915, y - 2), date, 28, rnd)
    return y + 70


def footer(img: Image.Image) -> None:
    d = ImageDraw.Draw(img)
    d.text((60, H - 56), "SYNTHETIC SAMPLE — NOT A REAL PRESCRIPTION — made for MedSahayak testing",
           font=font(PRINT_B, 18), fill=(200, 60, 60))
    wm = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(wm).text((250, 650), "SAMPLE", font=font(PRINT_B, 190), fill=(220, 60, 60, 28))
    wm = wm.rotate(28, resample=Image.BICUBIC)
    img.paste(wm, (0, 0), wm)


def make_rx(doc: dict, patient: tuple, complaint: str | None, lines: list[dict], advice: str | None, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), (251, 250, 245))
    y = letterhead(img, doc)
    y = patient_block(img, y + 10, *patient, rnd)
    if complaint:
        handwrite(img, (70, y), complaint, 34, rnd)
        y += 70
    d = ImageDraw.Draw(img)
    d.text((60, y), "Rx", font=font(SERIF_B, 54), fill=(12, 92, 99))
    y += 90
    for i, ln in enumerate(lines, 1):
        if ln.get("scribble"):
            handwrite(img, (80, y), f"{i}) Tab.", 36, rnd)
            scribble(d, 230, y + 6, 230, rnd)
            handwrite(img, (500, y), ln["rest"], 36, rnd)
            region = img.crop((225, y, 470, y + 60)).filter(ImageFilter.GaussianBlur(2.2))
            img.paste(region, (225, y))
        else:
            handwrite(img, (80, y), f"{i}) {ln['text']}", 36, rnd)
        y += 92
    if advice:
        y += 10
        handwrite(img, (70, y), advice, 30, rnd)
        y += 60
    signature(ImageDraw.Draw(img), 760, H - 190, rnd)
    footer(img)
    return img


def make_strip() -> Image.Image:
    img = Image.new("RGB", (1000, 560), (230, 232, 236))
    d = ImageDraw.Draw(img)
    for i in range(0, 1000, 4):  # brushed-foil look
        shade = 214 + int(14 * math.sin(i / 17))
        d.line([(i, 0), (i, 560)], fill=(shade, shade + 2, shade + 6))
    d.rounded_rectangle([30, 30, 970, 530], radius=40, outline=(150, 150, 160), width=4)
    d.text((70, 70), "DOLO 650", font=font(PRINT_B, 92), fill=(20, 40, 120))
    d.text((70, 190), "Paracetamol Tablets IP 650 mg", font=font(PRINT_B, 38), fill=(30, 30, 30))
    d.text((70, 260), "Each uncoated tablet contains:", font=font(PRINT, 28), fill=(40, 40, 40))
    d.text((70, 300), "Paracetamol IP ........ 650 mg", font=font(PRINT, 28), fill=(40, 40, 40))
    d.text((70, 360), "15 Tablets   •   Store below 30°C", font=font(PRINT, 26), fill=(60, 60, 60))
    d.text((70, 470), "SYNTHETIC SAMPLE PHOTO — for MedSahayak testing", font=font(PRINT_B, 20), fill=(200, 60, 60))
    for cx in (720, 860):  # blister bubbles
        for cy in (120, 250, 380):
            d.ellipse([cx - 50, cy - 50, cx + 50, cy + 50], outline=(170, 170, 180), width=3)
    return img


def make_pii_card() -> Image.Image:
    img = Image.new("RGB", (W, 900), (251, 250, 245))
    doc = {"name": "Dr. Kavita Rao", "degree": "MBBS, MD (Paediatrics)", "clinic": "Little Steps Clinic (fictional)",
           "address": "4, Sample Lane, Shivaji Nagar, Pune 411005",
           "contact": "Mob: +91 98220 11223 • clinic.sample@example.com",
           "reg": "Reg. No. MMC 2015/07/4321 (sample)"}
    y = letterhead(img, doc)
    d = ImageDraw.Draw(img)
    lab = font(PRINT, 26)
    d.text((60, y + 20), "Name: Sunita Kulkarni        Age: 34   Sex: F", font=lab, fill=(40, 40, 40))
    d.text((60, y + 70), "Aadhaar: 2345 6789 0123", font=lab, fill=(40, 40, 40))
    d.text((60, y + 120), "ABHA: 91-2345-6789-0123", font=lab, fill=(40, 40, 40))
    d.text((60, y + 170), "Phone: 98765 43210", font=lab, fill=(40, 40, 40))
    d.text((60, y + 240), "Tab. Cetirizine 10 mg  0-0-1  x 5 days", font=lab, fill=(28, 40, 110))
    d.text((60, y + 290), "Syp. Paracetamol 250mg/5ml  5 ml SOS", font=lab, fill=(28, 40, 110))
    footer(img)
    return img


def degrade(img: Image.Image, seed: int = 3) -> Image.Image:
    """Make a 'phone photo' version: tilted, blurred, uneven light, JPEG-compressed."""
    rnd = random.Random(seed)
    out = img.rotate(3.2, resample=Image.BICUBIC, expand=True, fillcolor=(120, 110, 95))
    out = out.filter(ImageFilter.GaussianBlur(1.1))
    shade = Image.new("L", out.size, 0)
    sd = ImageDraw.Draw(shade)
    for i in range(out.size[0]):
        sd.line([(i, 0), (i, out.size[1])], fill=int(70 * i / out.size[0]))
    dark = ImageEnhance.Brightness(out).enhance(0.72)
    out = Image.composite(dark, out, shade)
    import io
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=45)
    _ = rnd
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def item(name, form="tablet", strength=None, freq=None, timing=None, dur=None, dose=None, instr=None, raw=None,
         legibility="clear", unclear=None, possible=None, composition=None):
    return {"raw_text": raw, "name_as_written": name, "possible_reading": possible, "form": form,
            "strength_as_written": strength, "composition_as_written": composition, "dose_as_written": dose,
            "frequency_as_written": freq, "timing_as_written": timing, "duration_as_written": dur,
            "instructions_as_written": instr, "unclear_fields": unclear or [], "legibility": legibility, "confidence": 0.9}


def main() -> None:
    SAMPLES.mkdir(exist_ok=True)
    gt: dict = {}

    # 1 — GP, fever
    doc1 = {"name": "Dr. Asha Kulkarni", "degree": "MBBS, MD (General Medicine)", "clinic": "Sanjeevani Clinic (fictional)",
            "address": "12, Demo Road, Kothrud, Pune 411038", "contact": "Ph: +91 98765 43210",
            "reg": "Reg. No. MMC 2011/04/1234 (sample)"}
    lines1 = [{"text": "Tab. Dolo 650   1-1-1   x 3 days   after food"},
              {"text": "Tab. Pan 40   1-0-0   before breakfast  x 5 days"},
              {"text": "Tab. Allegra 120   0-0-1   x 5 days"}]
    img1 = make_rx(doc1, ("Ramesh Patil", "67 / M", "02/12/26"), "c/o fever, body ache x 2 days", lines1,
                   "Plenty of fluids. Review if fever > 3 days.", seed=11)
    gt["rx_fever_gp"] = {"file": "rx_fever_gp.png", "kind": "prescription", "read": {
        "document_type": "prescription", "image_quality": "good",
        "diagnosis_as_written": "c/o fever, body ache x 2 days", "advice_as_written": "Plenty of fluids.",
        "follow_up_as_written": "Review if fever > 3 days.", "notes": None,
        "medicines": [item("Dolo 650", strength="650", freq="1-1-1", dur="x 3 days", timing="after food", raw="Tab. Dolo 650 1-1-1 x 3 days after food"),
                      item("Pan 40", strength="40", freq="1-0-0", timing="before breakfast", dur="x 5 days", raw="Tab. Pan 40 1-0-0 before breakfast x 5 days"),
                      item("Allegra 120", strength="120", freq="0-0-1", dur="x 5 days", raw="Tab. Allegra 120 0-0-1 x 5 days")]},
        "expect": {"salts": [["paracetamol"], ["pantoprazole"], ["fexofenadine"]]}}

    # 2 — Orthopaedic, knee pain (same patient, different doctor)
    doc2 = {"name": "Dr. Vikram Deshmukh", "degree": "MS (Ortho)", "clinic": "Joint Care Centre (fictional)",
            "address": "7, Example Chowk, Karve Road, Pune 411004", "contact": "Ph: 020-2543 1234",
            "reg": "Reg. No. MMC 2009/11/5678 (sample)"}
    lines2 = [{"text": "Tab. Combiflam   1-0-1   after food   x 5 days"},
              {"text": "Tab. Pantocid 40   1-0-0   BBF   x 5 days"},
              {"text": "Tab. Gemcal D3   0-1-0   x 30 days"}]
    img2 = make_rx(doc2, ("Ramesh Patil", "67 / M", "03/12/26"), "c/o knee pain (R)", lines2, None, seed=22)
    gt["rx_ortho"] = {"file": "rx_ortho.png", "kind": "prescription", "read": {
        "document_type": "prescription", "image_quality": "good", "diagnosis_as_written": "c/o knee pain (R)",
        "advice_as_written": None, "follow_up_as_written": None, "notes": None,
        "medicines": [item("Combiflam", freq="1-0-1", timing="after food", dur="x 5 days", raw="Tab. Combiflam 1-0-1 after food x 5 days"),
                      item("Pantocid 40", strength="40", freq="1-0-0", timing="BBF", dur="x 5 days", raw="Tab. Pantocid 40 1-0-0 BBF x 5 days"),
                      item("Gemcal D3", freq="0-1-0", dur="x 30 days", raw="Tab. Gemcal D3 0-1-0 x 30 days")]},
        "expect": {"salts": [["ibuprofen", "paracetamol"], ["pantoprazole"], ["calcium", "cholecalciferol"]],
                   "with_previous": "rx_fever_gp", "alerts": ["dup_salt"]}}

    # 3 — Diabetes/BP/thyroid, long-term (Sun Pharma, Glenmark, USV, Abbott brands)
    doc3 = {"name": "Dr. Meera Joshi", "degree": "MD (Medicine), Diabetologist", "clinic": "Sugar & Heart Clinic (fictional)",
            "address": "3, Specimen Society, Aundh, Pune 411007", "contact": "Mob: 90000 12345",
            "reg": "Reg. No. MMC 2013/02/2468 (sample)"}
    lines3 = [{"text": "Tab. Thyronorm 50mcg  1-0-0  empty stomach  cont."},
              {"text": "Tab. Gemer 1   1-0-1   before food   cont."},
              {"text": "Tab. Telma 40   1-0-0   cont."},
              {"text": "Tab. Aztor 10   0-0-1   HS   cont."},
              {"text": "Tab. Ecosprin 75   0-1-0   after lunch   cont."}]
    img3 = make_rx(doc3, ("Shobha Patil", "62 / F", "01/12/26"), "Dx: T2DM, HTN, Hypothyroid", lines3,
                   "Review after 1 month with FBS, PPBS, HbA1c", seed=33)
    gt["rx_diabetes"] = {"file": "rx_diabetes.png", "kind": "prescription", "read": {
        "document_type": "prescription", "image_quality": "good", "diagnosis_as_written": "Dx: T2DM, HTN, Hypothyroid",
        "advice_as_written": None, "follow_up_as_written": "Review after 1 month with FBS, PPBS, HbA1c", "notes": None,
        "medicines": [item("Thyronorm 50mcg", strength="50mcg", freq="1-0-0", timing="empty stomach", dur="cont.", raw="Tab. Thyronorm 50mcg 1-0-0 empty stomach cont."),
                      item("Gemer 1", strength="1", freq="1-0-1", timing="before food", dur="cont.", raw="Tab. Gemer 1 1-0-1 before food cont."),
                      item("Telma 40", strength="40", freq="1-0-0", dur="cont.", raw="Tab. Telma 40 1-0-0 cont."),
                      item("Aztor 10", strength="10", freq="0-0-1", timing="HS", dur="cont.", raw="Tab. Aztor 10 0-0-1 HS cont."),
                      item("Ecosprin 75", strength="75", freq="0-1-0", timing="after lunch", dur="cont.", raw="Tab. Ecosprin 75 0-1-0 after lunch cont.")]},
        "expect": {"salts": [["levothyroxine"], ["glimepiride", "metformin"], ["telmisartan"], ["atorvastatin"], ["aspirin"]]}}

    # 4 — partly unreadable
    doc4 = {"name": "Dr. Rehan Shaikh", "degree": "MBBS", "clinic": "City Family Clinic (fictional)",
            "address": "21, Model Colony, Shivajinagar, Pune 411016", "contact": "Ph: +91 99999 00000",
            "reg": "Reg. No. MMC 2018/09/1357 (sample)"}
    lines4 = [{"text": "Tab. Azithral 500   1-0-0   x 3 days"},
              {"text": "Tab. Montair LC   0-0-1   x 10 days"},
              {"scribble": True, "rest": "1-0-1"},
              {"text": "Syp. Ascoril LS   5 ml   TDS"}]
    img4 = make_rx(doc4, ("Anil Jadhav", "45 / M", "04/12/26"), "c/o cough, cold x 4 days", lines4, None, seed=44)
    gt["rx_unclear"] = {"file": "rx_unclear.png", "kind": "prescription", "read": {
        "document_type": "prescription", "image_quality": "fair", "diagnosis_as_written": "c/o cough, cold x 4 days",
        "advice_as_written": None, "follow_up_as_written": None, "notes": "Line 3 medicine name is not readable.",
        "medicines": [item("Azithral 500", strength="500", freq="1-0-0", dur="x 3 days", raw="Tab. Azithral 500 1-0-0 x 3 days"),
                      item("Montair LC", freq="0-0-1", dur="x 10 days", raw="Tab. Montair LC 0-0-1 x 10 days"),
                      item(None, freq="1-0-1", raw="Tab. [unreadable] 1-0-1", legibility="illegible", unclear=["name_as_written"]),
                      item("Ascoril LS", form="syrup", dose="5 ml", freq="TDS", raw="Syp. Ascoril LS 5 ml TDS")]},
        "expect": {"unclear_index": 2, "no_duration_index": 3}}

    # 5 — medicine strip photo
    strip = make_strip()
    gt["strip_dolo"] = {"file": "strip_dolo.png", "kind": "medicine_pack", "read": {
        "document_type": "medicine_pack", "image_quality": "good", "diagnosis_as_written": None, "advice_as_written": None,
        "follow_up_as_written": None, "notes": None,
        "medicines": [item("Dolo 650", strength="650 mg", composition="Paracetamol IP 650 mg", raw="DOLO 650 Paracetamol Tablets IP 650 mg")]},
        "expect": {"salts": [["paracetamol"]]}}

    # 6 — 'phone photo' of sample 1 (tilted, blurred, shadow)
    photo = degrade(img1)
    gt["rx_fever_gp_photo"] = {**gt["rx_fever_gp"], "file": "rx_fever_gp_photo.png"}
    gt["rx_fever_gp_photo"]["read"] = {**gt["rx_fever_gp"]["read"], "image_quality": "fair"}

    # 7 — privacy test card (printed personal details)
    pii = make_pii_card()
    gt["pii_test"] = {"file": "pii_test.png", "kind": "privacy",
                      "expect": {"must_hide": ["Kavita Rao", "98220 11223", "clinic.sample@example.com", "2345 6789 0123",
                                               "91-2345-6789-0123", "98765 43210", "Sunita", "4321", "411005"],
                                 "must_keep": ["Cetirizine", "Paracetamol"]}}

    images = {"rx_fever_gp": img1, "rx_ortho": img2, "rx_diabetes": img3, "rx_unclear": img4, "strip_dolo": strip,
              "rx_fever_gp_photo": photo, "pii_test": pii}
    cache = {}
    for name, im in images.items():
        path = SAMPLES / gt[name]["file"]
        im.save(path, optimize=True)
        if "read" in gt[name]:
            fp = image_fingerprint(load_clean_image(path))
            cache[name] = {"fingerprint": fp, "kind": gt[name]["kind"], "read": gt[name]["read"]}
        print("wrote", path.name, im.size)
    (SAMPLES / "ground_truth.json").write_text(json.dumps(gt, indent=1, ensure_ascii=False), encoding="utf-8")
    (ROOT / "data" / "demo_cache.json").write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote samples/ground_truth.json and data/demo_cache.json")


if __name__ == "__main__":
    main()
