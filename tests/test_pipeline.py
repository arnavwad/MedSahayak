"""End-to-end tests in offline mode (bundled synthetic samples + saved readings), plus a fake AI
to prove the AI guardrails throw away hallucinated numbers."""
import pytest

from rxsaathi.config import SAMPLES_DIR, Settings
from rxsaathi.pipeline import Engine
from rxsaathi.privacy import load_clean_image, redact_image
from rxsaathi.schemas import ExplainResult, MedExplanation


@pytest.fixture(scope="module")
def eng():
    return Engine(Settings.from_env(), providers=[])


def _analyze(eng, name, tag):
    orig = load_clean_image(SAMPLES_DIR / f"{name}.png")
    red, _ = redact_image(orig)
    return eng.analyze_image(red, original=orig, source_tag=tag)


def test_cross_prescription_duplicates(eng):
    a1 = _analyze(eng, "rx_fever_gp", "Prescription 1")
    a2 = _analyze(eng, "rx_ortho", "Prescription 2")
    alerts = eng.alerts(a2, "en", session_meds=a1["meds"])
    texts = " ".join(x["text"] for x in alerts)
    assert "Paracetamol" in texts and "Pantoprazole" in texts


def test_unclear_line_is_not_guessed(eng):
    a = _analyze(eng, "rx_unclear", "Prescription 1")
    cards = eng.build_cards(a, "en")["cards"]
    unclear = [c for c in cards if c["status"] == "unclear"]
    assert len(unclear) == 1 and not unclear[0]["contains"]


@pytest.mark.parametrize("lang", ["en", "hi", "mr"])
def test_cards_in_three_languages(eng, lang):
    a = _analyze(eng, "rx_diabetes", "Prescription 1")
    cards = eng.build_cards(a, lang)["cards"]
    assert len(cards) == 5 and all(c["used_for"] for c in cards)
    assert a["diagnosis"] and all(c["why"] for c in cards)


def test_red_flag_question_gets_emergency_card(eng):
    a = _analyze(eng, "rx_fever_gp", "Prescription 1")
    ans = eng.answer("I took 10 tablets of dolo by mistake", a, "en")
    assert ans["type"] == "emergency"


class FakeProvider:
    name, supports_images, last_model = "fake", True, "fake-1"

    def __init__(self, text):
        self.text = text

    def generate(self, system, prompt, schema, images=None, temperature=0.1):
        assert schema is ExplainResult
        return ExplainResult(items=[MedExplanation(med_id="m0", simple_explanation=self.text, precautions=[])], overall_summary="")


def test_ai_hallucinated_number_is_rejected():
    eng = Engine(Settings.from_env(), providers=[FakeProvider("Take 12 tablets daily, it is a painkiller.")])
    a = eng.analyze_typed("Dolo 650")
    out = eng.build_cards(a, "en")
    assert out["cards"][0]["simple_explanation"] is None and out["ai_meta"]["rejected"]


def test_ai_safe_text_is_used():
    eng = Engine(Settings.from_env(), providers=[FakeProvider("Dolo 650 contains paracetamol. It is used for pain and fever.")])
    a = eng.analyze_typed("Dolo 650")
    out = eng.build_cards(a, "en")
    assert out["cards"][0]["simple_explanation"].startswith("Dolo 650 contains")
