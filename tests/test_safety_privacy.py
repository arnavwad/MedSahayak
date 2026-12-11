import pytest

from rxsaathi.config import SAMPLES_DIR
from rxsaathi.identify import get_db
from rxsaathi.knowledge import get_kb
from rxsaathi.privacy import load_clean_image, redact_image, redact_text, tesseract_available
from rxsaathi.safety import ai_text_is_safe, detect_red_flags, medicine_alerts
from rxsaathi.sig import parse_sig


@pytest.mark.parametrize("text, cat", [
    ("I have chest pain since morning", "cardiac"),
    ("seene mein dard ho raha hai", "cardiac"),
    ("मुझे सीने में दर्द है", "cardiac"),
    ("छातीत दुखत आहे", "cardiac"),
    ("his face is drooping and slurred speech", "stroke"),
    ("मला जगायचे नाही", "suicide"),
    ("I want to die", "suicide"),
    ("can't breathe properly", "breathing"),
    ("my lips are swelling after the tablet", "allergy"),
    ("my child swallowed tablets", "overdose"),
    ("vomiting blood", "bleeding"),
])
def test_red_flags_detected(text, cat):
    assert cat in detect_red_flags(text)


@pytest.mark.parametrize("text", [
    "Can I take Dolo 650 after food?", "इसे कितने दिन लेना है?", "हे जेवणानंतर घ्यायचे का?",
    "What is Pan 40 for?", "Is it safe with tea?", "my knee pain is better",
])
def test_no_false_alarm(text):
    assert detect_red_flags(text) == []


class _M:
    def __init__(self, label, name, freq, form="tablet"):
        self.label = label
        self.ident = get_db().identify(name, form=form)
        self.schedule = parse_sig(frequency=freq)


def test_duplicate_ingredient_and_total():
    meds = [_M("Dolo 650", "Dolo 650", "1-1-1"), _M("Combiflam", "Combiflam", "1-0-1")]
    alerts = medicine_alerts(meds, get_kb(), "en")
    codes = [a.code for a in alerts]
    assert "dup_salt" in codes and "total_daily" in codes


def test_paracetamol_over_daily_maximum():
    meds = [_M("Dolo 650", "Dolo 650", "2-2-2"), _M("Calpol 650", "Calpol 650", "1-0-1")]
    alerts = medicine_alerts(meds, get_kb(), "en")
    assert any(a.code == "max_daily" and a.level == "urgent" for a in alerts)


def test_methotrexate_daily_is_urgent():
    meds = [_M("Methotrexate 7.5", "Methotrexate 7.5 mg", "1-0-0")]
    alerts = medicine_alerts(meds, get_kb(), "en")
    assert any(a.code == "weekly_daily" for a in alerts)


def test_ai_guardrails():
    allowed = {"4", "8", "500"}
    assert ai_text_is_safe("Leave at least 4 hours between doses.", allowed)[0]
    assert not ai_text_is_safe("You can take 6 tablets a day.", allowed)[0]       # new number
    assert not ai_text_is_safe("You can stop taking it when you feel better.", allowed)[0]
    assert not ai_text_is_safe("दवा बंद कर दें", allowed)[0]


def test_text_redaction():
    out, found = redact_text("My name is Ramesh Patil, call 98765 43210, aadhaar 2345 6789 0123")
    assert "98765" not in out and "2345 6789" not in out and "Ramesh" not in out
    assert "[PHONE]" in out and "[ID]" in out and "[NAME]" in out


@pytest.mark.skipif(not tesseract_available(), reason="Tesseract not installed")
def test_image_redaction_hides_printed_pii():
    import pytesseract

    img = load_clean_image(SAMPLES_DIR / "pii_test.png")
    red, rep = redact_image(img)
    text = pytesseract.image_to_string(red)
    for secret in ["98220", "2345 6789", "91-2345", "example.com", "Kavita"]:
        assert secret not in text
    assert "Cetirizine" in text


def test_big_sideways_phone_photo_is_turned_upright_shrunk_and_stripped_of_gps():
    import io
    from PIL import Image

    photo = Image.new("RGB", (4032, 3024), "white")       # a 12 MP camera photo, stored sideways
    exif = Image.Exif()
    exif[0x0112] = 6                                       # "turn 90 degrees to view"
    exif[0x8825] = {2: (18.0, 31.0, 0.0)}                  # GPS position
    buf = io.BytesIO()
    photo.save(buf, "JPEG", quality=90, exif=exif)
    img = load_clean_image(io.BytesIO(buf.getvalue()), max_side=1600)
    assert img.size == (1200, 1600)                        # upright, no bigger than needed
    assert not img.getexif() and not img.info.get("exif")  # no location or camera details kept


def test_text_reader_uses_one_thread_so_a_small_server_stays_fast():
    import os

    assert os.environ.get("OMP_THREAD_LIMIT") == "1"   # set when rxsaathi.privacy is imported (top of this file)
