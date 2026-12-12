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


def test_medicine_without_checked_facts_gets_ai_side_effects_with_unsafe_lines_dropped(eng, monkeypatch, tmp_path):
    from rxsaathi import llm, pipeline
    from rxsaathi.schemas import MedOverview

    calls = []

    def fake(providers, system, prompt, schema, images=None, temperature=0.1):
        calls.append(system)
        assert schema is MedOverview and "no doses" in system.lower() and "Hindi" in system
        return MedOverview(side_effects=["Diarrhoea", "Stomach upset",
                                         "Take 2 tablets a day if it hurts.",          # a dose: dropped
                                         "Take it twice a day with food.",             # how often: dropped
                                         "You can stop it if you get a headache.",     # stop advice: dropped
                                         "Headache"]), "fake"

    monkeypatch.setattr(llm, "run_with_fallback", fake)
    monkeypatch.setattr(pipeline, "DATA_DIR", tmp_path)
    monkeypatch.setattr(eng, "providers", [object()])
    a = eng.analyze_typed("Taxim-O 200")
    out = eng.explain_one(a, a["meds"][0]["med_id"], "hi")
    assert out["overview"] == {"side_effects": ["Diarrhoea", "Stomach upset", "Headache"]}
    eng.explain_one(a, a["meds"][0]["med_id"], "hi")                                  # second time: saved answer
    assert len(calls) == 1 and (tmp_path / "runtime" / "ai_overview.json").exists()


def test_unknown_ingredients_get_no_ai_summary(eng, monkeypatch, tmp_path):
    from rxsaathi import llm, pipeline
    from rxsaathi.schemas import MedOverview

    monkeypatch.setattr(llm, "run_with_fallback", lambda *a, **k: (MedOverview(known=False), "fake"))
    monkeypatch.setattr(pipeline, "DATA_DIR", tmp_path)
    monkeypatch.setattr(eng, "providers", [object()])
    a = eng.analyze_typed("Taxim-O 200")
    assert "overview" not in eng.explain_one(a, a["meds"][0]["med_id"], "en")


def test_schedules_written_in_words_are_caught():
    from rxsaathi.safety import gives_schedule

    for text in ("Take it twice a day", "once daily after food", "every eight hours", "दिन में दो बार लें", "दिवसातून दोनदा घ्या"):
        assert gives_schedule(text), text
    for text in ("Get medical help at once if your face swells", "Diarrhoea", "पेट खराब होना"):
        assert not gives_schedule(text), text


def test_side_effects_for_a_combination_ask_the_ai_only_about_unchecked_ingredients(eng, monkeypatch, tmp_path):
    import json
    from rxsaathi import llm, pipeline
    from rxsaathi.schemas import MedOverview

    asked = []

    def fake(providers, system, prompt, schema, images=None, temperature=0.1):
        assert schema is MedOverview
        asked.append(json.loads(prompt)["ingredients"])
        return MedOverview(side_effects=["Stomach pain", "Dizziness"]), "fake"

    monkeypatch.setattr(llm, "run_with_fallback", fake)
    monkeypatch.setattr(pipeline, "DATA_DIR", tmp_path)
    monkeypatch.setattr(eng, "providers", [object()])
    a = eng.analyze_typed("Zerodol-SP")                    # aceclofenac + paracetamol + serratiopeptidase
    out = eng.side_effects_for(a, a["meds"][0]["med_id"], "en")
    assert out["checked"] and out["ai"] == ["Stomach pain", "Dizziness"]   # paracetamol: checked; the other two: AI
    assert asked == [["Aceclofenac", "Serratiopeptidase"]] and out["ai_for"] == ["Aceclofenac", "Serratiopeptidase"]
    assert all(x.startswith("Paracetamol: ") for x in out["checked"])     # says which ingredient a checked line is about


def test_checked_side_effects_come_in_hindi_or_stay_english_if_translation_fails(eng, monkeypatch):
    import json
    from rxsaathi import llm
    from rxsaathi.llm import LLMUnavailable
    from rxsaathi.schemas import Translations

    def fake(providers, system, prompt, schema, images=None, temperature=0.1):
        assert schema is Translations and "Hindi" in system
        return Translations(items=[{"id": x["id"], "text": "हिंदी: " + x["text"]} for x in json.loads(prompt)]), "fake"

    def down(*a, **k):
        raise LLMUnavailable("busy")

    monkeypatch.setattr(eng, "providers", [object()])
    monkeypatch.setattr(eng, "_se_tr", {})
    monkeypatch.setattr(llm, "run_with_fallback", fake)
    a = eng.analyze_typed("Dolo 650")
    out = eng.side_effects_for(a, a["meds"][0]["med_id"], "hi")
    assert out["checked"] and all(x.startswith("हिंदी: ") for x in out["checked"]) and not out["in_english"]
    monkeypatch.setattr(llm, "run_with_fallback", down)
    out = eng.side_effects_for(a, a["meds"][0]["med_id"], "mr")
    assert out["checked"] and out["in_english"] and not out["checked"][0].startswith("हिंदी")


def test_used_for_text_does_not_repeat_the_label():
    from rxsaathi.pipeline import tidy_used

    assert tidy_used("Used to treat bacterial infections of the throat.") == "Bacterial infections of the throat."
    assert tidy_used("It is commonly used for pain and swelling.") == "Pain and swelling."
    assert tidy_used("Bacterial infections") == "Bacterial infections"
