"""The chat agent: tool use, safety checks in code, self-correction and the offline fallback.

A scripted stand-in for Gemini plays the model's side, so these tests run without internet or a key.
"""
import json

from google.genai import types

from rxsaathi.agent import Agent, Sessions
from rxsaathi.pipeline import Engine
from rxsaathi.privacy import load_clean_image, redact_image
from rxsaathi.reader import image_fingerprint
from rxsaathi.config import SAMPLES_DIR

ENGINE = Engine()


class FakeModels:
    """Returns the next scripted reply: text, a list of tool calls, or an exception."""

    def __init__(self, script):
        self.script, self.calls = list(script), []

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, str):
            parts = [types.Part.from_text(text=step)]
        else:
            parts = [types.Part(function_call=types.FunctionCall(name=n, args=a, id=f"call{len(self.calls)}_{i}"))
                     for i, (n, a) in enumerate(step)]
        return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model", parts=parts))])


def make_agent(script):
    agent = Agent(ENGINE)
    agent._types = types
    agent._client = type("C", (), {"models": FakeModels(script)})()
    agent.models = ["gemini-test"]
    return agent


def photo(name="rx_ortho.png"):
    original = load_clean_image(SAMPLES_DIR / name)
    red, _ = redact_image(original, auto=False, hide_top_pct=22)
    return red, image_fingerprint(original)


def kinds(events):
    return [e["type"] for e in events]


def events(gen):
    """The events a test cares about (timing events are checked separately)."""
    return [e for e in gen if e["type"] != "timing"]


def test_agent_reads_photo_explains_why_and_answers():
    img, fp = photo()
    agent = make_agent(["Your prescription has **3 medicines**. Combiflam is a painkiller; tap More info for details."])
    s = Sessions().get("t1")
    ev = events(agent.run(s, "", "en", img, "prescription", fp))
    k = kinds(ev)
    # a photo is read at once (no AI call needed to decide that): cards and the why card come before the AI reply
    assert k.index("result") < k.index("why") < k.index("answer") and k[-1] == "answer"
    assert ev[-1]["by"] == "ai" and "3 medicines" in ev[-1]["text"]
    assert len(agent._client.models.calls) == 1  # one AI call for the whole photo turn
    why = next(e for e in ev if e["type"] == "why")["per_lang"]
    assert set(why) == {"en", "hi", "mr"}
    assert {i["title"] for i in why["en"]["items"]} >= {"Combiflam Tablet", "Pantocid Tablet"}
    assert "knee pain" in why["en"]["overall"]
    combiflam = next(i for i in why["en"]["items"] if i["title"] == "Combiflam Tablet")
    assert combiflam["basis"] == "written"  # "knee pain" is written and Combiflam is used for pain
    sent = agent._client.models.calls[0]["contents"][-1].parts[0].text
    assert "read_photo" in sent and "Combiflam Tablet" in sent and "r1:m0" in sent  # the AI got the reading + refs
    assert not s.photos  # photos are dropped after the message


def test_second_prescription_is_cross_checked():
    agent = make_agent(["First one read.", "Careful: paracetamol twice."])
    s = Sessions().get("t2")
    img, fp = photo("rx_ortho.png")
    events(agent.run(s, "", "en", img, "prescription", fp))
    img, fp = photo("rx_fever_gp.png")
    ev = events(agent.run(s, "here is the other doctor's slip", "en", img, "prescription", fp))
    alerts = next(e for e in ev if e["type"] == "alerts")["alerts"]["en"]
    assert sum(a["code"] == "dup_salt" for a in alerts) >= 2
    result = next(e for e in ev if e["type"] == "result")
    assert any(a["code"] == "dup_salt" for a in result["views"]["en"]["alerts"])
    assert "checked_together" in agent._client.models.calls[-1]["contents"][-1].parts[0].text


def test_ai_why_runs_alongside_the_reply(monkeypatch):
    import time as _t

    class NoPhotoAI:  # an AI service that cannot read photos: the saved reading of the sample is used
        name, supports_images = "fake", False

    agent = make_agent(["Three medicines: a painkiller, a stomach protector and a calcium supplement."])
    monkeypatch.setattr(agent.engine, "providers", [NoPhotoAI()])

    def slow_ai_why(analysis, lang, rid, use_ai=False):
        _t.sleep(0.3)
        return {"overall": "AI: for the knee pain written on the slip.", "items": [], "ai": True, "written": "knee pain"}

    monkeypatch.setattr(agent.engine, "why_given", lambda a, lang, rid, use_ai=False:
                        slow_ai_why(a, lang, rid, use_ai) if use_ai else ENGINE.__class__.why_given(ENGINE, a, lang, rid, use_ai=False))
    img, fp = photo()
    ev = list(agent.run(Sessions().get("t2b"), "", "en", img, "prescription", fp))
    whys = [e for e in ev if e["type"] == "why"]
    assert len(whys) == 2 and whys[-1]["per_lang"]["en"]["ai"] is True   # rule card first, AI reasoning replaces it
    assert any(e.get("tool") == "explain_why_given" and e.get("ai") for e in ev if e["type"] == "timing")


def test_guard_blocks_new_numbers_then_model_rewrites():
    agent = make_agent([
        [("find_medicine", {"name": "Dolo 650"})],
        "Take 2000 mg a day.",                       # invented number -> blocked
        "Dolo 650 is a pain reliever and fever reducer.",
    ])
    ev = events(agent.run(Sessions().get("t3"), "what is dolo 650", "en"))
    assert any(e.get("key") == "guard_retry" for e in ev)
    assert ev[-1]["text"].startswith("Dolo 650 is a pain reliever")


def test_guard_replaces_unsafe_advice_when_rewrite_fails():
    agent = make_agent([
        [("find_medicine", {"name": "Dolo 650"})],
        "You can stop taking your BP medicine.",
        "Just stop taking it.",
    ])
    ev = events(agent.run(Sessions().get("t4"), "what is dolo 650", "en"))
    assert any(e.get("key") == "guard_replaced" for e in ev)
    assert "stop taking" not in ev[-1]["text"] and "Dolo 650" in ev[-1]["text"]


def test_negated_advice_is_allowed():
    agent = make_agent([[("find_medicine", {"name": "Dolo 650"})], "Don't stop taking it without asking your doctor."])
    ev = events(agent.run(Sessions().get("t5"), "dolo 650?", "en"))
    assert not any(e.get("key", "").startswith("guard") for e in ev)


def test_danger_words_never_reach_the_ai():
    agent = make_agent([])  # any AI call would fail: the script is empty
    ev = events(agent.run(Sessions().get("t6"), "my father has chest pain after the tablet", "en"))
    assert kinds(ev)[-2:] == ["emergency", "answer"] and "112" in ev[-1]["text"]
    ev = events(agent.run(Sessions().get("t7"), "मुझे जीना नहीं है", "hi"))
    assert "14416" in ev[-1]["text"]


def test_ai_failure_falls_back_to_rules():
    agent = make_agent([RuntimeError("503 UNAVAILABLE"), RuntimeError("503 UNAVAILABLE")])
    ev = events(agent.run(Sessions().get("t8"), "why was pantocid given?", "en"))
    assert ev[-1]["by"] == "rules" and "result" in kinds(ev)
    assert any(e.get("key") == "fallback" for e in ev)


def test_offline_rules_helper_still_works():
    agent = Agent(ENGINE)  # tests run with LLM_PROVIDER=offline
    assert not agent.ai_ready
    s = Sessions().get("t9")
    img, fp = photo()
    ev = events(agent.run(s, "", "hi", img, "prescription", fp))
    assert {"result", "why", "answer"} <= set(kinds(ev))
    ev = events(agent.run(s, "what is dolo 650", "en"))
    assert "Dolo 650 Tablet" in ev[-1]["text"]
    ev = events(agent.run(s, "Zyxolinn", "en"))
    assert ev[-1]["by"] == "rules"


def test_why_question_uses_the_prescription_that_has_the_medicine():
    agent = Agent(ENGINE)  # rules helper
    s = Sessions().get("t11")
    img, fp = photo("rx_ortho.png")
    events(agent.run(s, "", "en", img, "prescription", fp))
    img, fp = photo("rx_fever_gp.png")
    events(agent.run(s, "", "en", img, "prescription", fp))
    ev = events(agent.run(s, "why was pantocid given?", "en"))
    why = next(e for e in ev if e["type"] == "why")
    assert why["rid"] == "r1"  # Pantocid is on the first (orthopaedic) prescription
    assert "Pantocid Tablet" in ev[-1]["text"]


def test_names_inside_sentences():
    agent = Agent(ENGINE)
    assert agent.names_in("why was pantocid given with combiflam?") == ["pantocid", "combiflam"]
    assert agent.names_in("is dolo 650 safe at night") == ["dolo 650"]
    assert agent.names_in("what should i do") == []


def test_dose_tool_and_duplicate_cards():
    agent = make_agent([
        [("explain_dose", {"text": "1-0-1 after food"}), ("find_medicine", {"name": "Dolo 650"})],
        [("find_medicine", {"name": "Dolo 650 Tablet"})],
        "Morning and night, after food.",
    ])
    ev = events(agent.run(Sessions().get("t10"), "1-0-1 after food for dolo 650?", "en"))
    assert kinds(ev).count("result") == 1  # the second lookup reused the card already shown
    fr = [p.function_response for c in agent._client.models.calls[-1]["contents"] for p in (c.parts or []) if p.function_response]
    assert "morning" in fr[0].response["result"]["meaning"].lower()


# --------------------------------------------------------------------------- commands, options, cheaper medicines
def offline_agent():
    agent = Agent(ENGINE)
    agent._client = None  # the AI is off: everything below must still work
    return agent


def test_simple_commands_are_recognised_in_every_language():
    agent, s = offline_agent(), Sessions().get("cmd")
    cases = {
        "read prescription": "photo_rx", "Read my prescription": "photo_rx", "scan prescription": "photo_rx",
        "parchi padho": "photo_rx", "पर्ची पढ़ो": "photo_rx", "प्रिस्क्रिप्शन वाचा": "photo_rx", "prescription": "photo_rx",
        "explain my prescription": "photo_rx", "photo of strip": "photo_strip", "scan the box": "photo_strip",
        "medicine name": "ask_name", "search medicine": "ask_name", "दवा का नाम": "ask_name",
        "options": "options", "menu": "options", "help": "options",
        "cheaper options": "ask_cheaper", "jan aushadhi": "ask_cheaper", "generic": "ask_cheaper", "सस्ती दवा": "ask_cheaper",
        "cheaper options for dolo 650": "cheaper", "jan aushadhi telma 40": "cheaper", "price of pan 40": "cheaper",
        "what is dolo 650": None, "why was this prescription given": None, "is generic medicine safe?": None,
        "my father has sugar and BP": None,
    }
    for text, want in cases.items():
        assert agent.detect(text, s)[0] == want, text
    assert agent.detect("cheaper options for dolo 650", s)[1] == ["dolo 650"]
    assert agent.detect("Cheaper options for Paracetamol 650mg", s)[1] == ["Paracetamol 650mg"]  # the strength chip


def test_strength_chip_leads_to_prices_not_another_question():
    agent = offline_agent()
    s = Sessions().get("c11")
    ev = events(agent.run(s, "cheaper paracetamol", "en"))
    card = next(e for e in ev if e["type"] == "alternatives")["items"][0]
    assert card["need_strength"] and card["options"]
    chip = next(o for o in card["options"] if "650" in o)
    ev = events(agent.run(s, f"Cheaper options for {chip}", "en"))
    card = next(e for e in ev if e["type"] == "alternatives")["items"][0]
    assert not card.get("need_strength") and card["jan_aushadhi"][0]["name"] == "Paracetamol Tablets IP 650 mg"


def test_read_prescription_command_opens_the_camera_instantly():
    agent = make_agent([])  # any AI call would fail: commands must not need it
    ev = events(agent.run(Sessions().get("c1"), "read prescription", "en"))
    assert {"type": "action", "action": "open_photo", "kind": "prescription"} in ev
    assert ev[-1]["type"] == "answer" and ev[-1]["by"] == "rules"
    ev = events(agent.run(Sessions().get("c2"), "दवा का नाम", "hi"))
    assert any(e.get("action") == "await" and e.get("mode") == "lookup" for e in ev)


def test_cheaper_command_shows_jan_aushadhi_card_then_ai_comment():
    agent = make_agent(["Jan Aushadhi sells the same paracetamol 650 mg for about half the price. Ask your pharmacist first."])
    ev = events(agent.run(Sessions().get("c3"), "cheaper options for Dolo 650", "en"))
    card = next(e for e in ev if e["type"] == "alternatives")["items"][0]
    assert card["medicine"]["contains"].lower().startswith("paracetamol 650")
    assert card["jan_aushadhi"] and card["jan_aushadhi"][0]["mrp"] > 0 and card["jan_aushadhi"][0]["saving_pct"] > 0
    assert card["n_brands"] > 10 and card["brands"][0]["unit_price"] <= card["brands"][-1]["unit_price"]
    assert ev[-1]["by"] == "ai" and "half" in ev[-1]["text"]
    sent = agent._client.models.calls[0]["contents"][-1].parts[0].text
    assert "find_cheaper_options" in sent and "Paracetamol Tablets IP 650 mg" in sent  # the AI saw the real price card


def test_cheaper_for_everything_after_a_prescription_offline():
    agent, s = offline_agent(), Sessions().get("c4")
    img, fp = photo("rx_diabetes.png")
    events(agent.run(s, "", "en", photo=img, fingerprint=fp))
    ev = events(agent.run(s, "cheaper", "en"))
    items = next(e for e in ev if e["type"] == "alternatives")["items"]
    names = " ".join(i["medicine"]["contains"] for i in items if i.get("found"))
    assert "Telmisartan" in names and "Atorvastatin" in names
    thyro = next(i for i in items if "50mcg" in i["medicine"]["contains"].replace(" ", ""))
    assert thyro["narrow"] == ["levothyroxine"]  # thyroid: switch only with the doctor
    assert ev[-1]["by"] == "rules"


def test_lookup_intent_from_the_option_button():
    agent = offline_agent()
    ev = events(agent.run(Sessions().get("c5"), "Telma 40", "en", intent="lookup"))
    assert any(e["type"] == "result" for e in ev) and "Telma 40" in ev[-1]["text"]


def test_first_message_gets_the_three_options():
    agent = make_agent(["I'm sorry it's hard to read. I can read it for you: tap Read a prescription below."])
    ev = events(agent.run(Sessions().get("c6"), "my father got a new prescription from the doctor and we can't read the handwriting", "en", first=True))
    assert ev[-1] == {"type": "options", "highlight": "rx"}
    assert "first message" in agent._client.models.calls[0]["contents"][-1].parts[0].text
    ev = events(offline_agent().run(Sessions().get("c7"), "I want to save money on my mother's BP tablets", "en", first=True))
    assert ev[-1] == {"type": "options", "highlight": "cheaper"}


def test_general_questions_get_a_real_answer():
    agent = make_agent(["Normal blood pressure for adults is about 120/80 mmHg. HbA1c below 7% is a common goal in diabetes. "
                        "Your doctor will tell you your own target."])
    ev = events(agent.run(Sessions().get("c8"), "what is normal blood pressure and hba1c?", "en"))
    assert not any(e.get("key", "").startswith("guard") for e in ev)
    assert ev[-1]["by"] == "ai" and "120/80" in ev[-1]["text"]


def test_model_can_open_the_camera_itself():
    agent = make_agent([[("ask_for_photo", {"kind": "prescription"})], "Sure! Take a clear photo and I'll read it."])
    ev = events(agent.run(Sessions().get("c9"), "the doctor's writing is so bad, can you help me understand what he wrote for my mom", "en"))
    assert {"type": "action", "action": "open_photo", "kind": "prescription"} in ev and ev[-1]["by"] == "ai"


def test_invented_dose_amounts_are_still_blocked():
    agent = make_agent(["You can take 2 tablets every 6 hours.", "Please follow the dose on your prescription."])
    ev = events(agent.run(Sessions().get("c10"), "how much paracetamol can I take for fever", "en"))
    assert any(e.get("key") == "guard_retry" for e in ev) and "2 tablets" not in ev[-1]["text"]


def test_every_message_reports_its_timing():
    agent = offline_agent()
    img, fp = photo("rx_fever_gp.png")
    ev = list(agent.run(Sessions().get("c12"), "", "en", photo=img, fingerprint=fp))
    read = next(e for e in ev if e["type"] == "timing" and e.get("tool") == "read_photo")
    assert read["ms"] >= 0 and read["from_cache"] and "match_ms" in read
    total = ev[-1]
    assert total["type"] == "timing" and total["key"] == "total" and total["ms"] >= read["ms"]


def test_an_overloaded_model_is_skipped_after_one_failure():
    from rxsaathi.llm import HEALTH

    class Picky(FakeModels):
        def generate_content(self, model, contents, config):
            if model == "gemini-slow":
                self.calls.append({"model": model})
                raise RuntimeError("503 UNAVAILABLE. The model is overloaded. Please try again later.")
            return super().generate_content(model, contents, config)

    agent = make_agent([])
    agent._client.models = Picky(["Hello! I can read prescriptions, explain medicines and find cheaper ones.",
                                  "A generic medicine has the same salt as the brand, usually at a lower price."])
    agent.models = ["gemini-slow", "gemini-fast"]
    try:
        events(agent.run(Sessions().get("h1"), "hi there, what can you do", "en"))
        ev = events(agent.run(Sessions().get("h2"), "what is a generic medicine", "en"))
        assert [c["model"] for c in agent._client.models.calls] == ["gemini-slow", "gemini-fast", "gemini-fast"]
        assert ev[-1]["by"] == "ai" and "gemini-slow" in HEALTH.report()["skipped_for_now"]
    finally:
        HEALTH.slow_until.pop("gemini-slow", None)


def test_named_medicine_is_looked_up_before_the_ai_answers():
    agent = make_agent(["Dolo 650 is paracetamol: it brings down fever and eases pain. Tap More info for details."])
    ev = events(agent.run(Sessions().get("p1"), "what is dolo 650 used for", "en"))
    k = kinds(ev)
    assert k.index("result") < k.index("answer") and len(agent._client.models.calls) == 1  # one AI round, card first
    assert "already looked up" in agent._client.models.calls[0]["contents"][-1].parts[0].text


def test_rule_replies_come_in_all_three_languages():
    agent = offline_agent()
    ev = events(agent.run(Sessions().get("l1"), "read prescription", "en"))
    ans = next(e for e in ev if e["type"] == "answer")
    assert set(ans["texts"]) == {"en", "hi", "mr"} and ans["texts"]["hi"] != ans["texts"]["en"]
    ev = events(agent.run(Sessions().get("l2"), "Telma 40", "hi", intent="lookup"))
    ans = next(e for e in ev if e["type"] == "answer")
    assert set(ans["texts"]) == {"en", "hi", "mr"} and "Telma 40" in ans["texts"]["mr"]


def test_saved_medicines_are_not_mixed_into_a_new_chat_unless_asked():
    agent = offline_agent()
    saved = [{"id": "old1", "date": "1 Dec 2026", "medicines": [{"label": "Crocin Advance", "salts": ["paracetamol"],
                                                                  "contains": ["Paracetamol 500mg"]}]}]
    img, fp = photo("rx_fever_gp.png")           # has Dolo 650 (paracetamol) in it
    s = Sessions().get("h-new")
    ev = events(agent.run(s, "", "en", photo=img, fingerprint=fp, history=saved))
    texts = json.dumps([e for e in ev if e["type"] in ("result", "alerts")])
    assert "Crocin Advance" not in texts          # a new chat starts clean
    ev = events(agent.run(s, "Check these with my saved medicines", "en", history=saved, intent="check_saved"))
    assert "Crocin Advance" in json.dumps(next(e for e in ev if e["type"] == "alerts"))


def test_when_every_model_is_busy_it_waits_and_asks_again():
    from rxsaathi.llm import HEALTH

    busy = RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand. Please try again later.")
    agent = make_agent([busy, busy, "A generic medicine has the same salt as the brand, usually at a lower price."])
    agent.models = ["gemini-busy-a", "gemini-busy-b"]
    try:
        ev = events(agent.run(Sessions().get("busy1"), "what is a generic medicine", "en"))
        # each model is tried once; when both are busy the app waits and asks again instead of giving up
        assert [c["model"] for c in agent._client.models.calls] == ["gemini-busy-a", "gemini-busy-b", "gemini-busy-a"]
        assert ev[-1]["by"] == "ai" and "same salt" in ev[-1]["text"]
    finally:
        for m in agent.models:
            HEALTH.slow_until.pop(m, None)
            HEALTH.errors.pop(m, None)


def test_busy_is_skipped_briefly_but_a_missing_model_for_good():
    from rxsaathi.llm import ModelHealth, is_busy

    h = ModelHealth()
    assert h.failed("m-busy", RuntimeError("503 UNAVAILABLE: high demand")) == "slow"
    assert h.failed("m-gone", RuntimeError("404 NOT_FOUND: models/m-gone is not found")) == "dead"
    assert h.failed("m-hang", TimeoutError("read timed out")) == "slow"
    import time as _t
    left_busy = h.slow_until["m-busy"] - _t.time()
    left_hang = h.slow_until["m-hang"] - _t.time()
    assert 0 < left_busy <= 60 < left_hang          # busy: about a minute; hanging: much longer
    assert h.order(["m-gone", "m-busy", "m-ok"]) == ["m-ok"]
    assert is_busy("ServerError: 503 UNAVAILABLE") and is_busy("429 RESOURCE_EXHAUSTED")
    assert not is_busy("404 NOT_FOUND") and not is_busy(TimeoutError("timed out"))


def test_the_model_that_answered_last_is_asked_first():
    from rxsaathi.llm import ModelHealth

    h = ModelHealth()
    models = ["m-first", "m-second", "m-third"]
    assert h.order(models) == models
    h.ok("m-second", 1.2)
    assert h.order(models) == ["m-second", "m-first", "m-third"]   # no waiting on a struggling first model every time
    h.failed("m-second", RuntimeError("503 UNAVAILABLE: high demand"))
    assert h.order(models) == ["m-first", "m-third"]                # when it struggles, the others step in
    assert h.report()["answered_last"] == "m-second"


def test_a_slow_google_gets_a_quick_backup_answer_instead_of_a_long_wait(monkeypatch):
    import time
    import rxsaathi.llm as llm
    from rxsaathi.llm import HEALTH

    monkeypatch.setattr(llm, "CHAT_BUDGET_S", 0.5)    # stands in for 30 s
    monkeypatch.setattr(llm, "MIN_TRY_S", 0.2)

    class Hanging(FakeModels):
        def generate_content(self, model, contents, config):
            self.calls.append({"model": model})
            time.sleep(0.35)
            raise TimeoutError("504 DEADLINE_EXCEEDED: the request timed out")

    agent = make_agent([])
    agent._client.models = Hanging([])
    agent.models = ["gemini-hang-a", "gemini-hang-b", "gemini-hang-c"]
    try:
        t0 = time.perf_counter()
        ev = events(agent.run(Sessions().get("slow1"), "what is a generic medicine", "en"))
        assert time.perf_counter() - t0 < 2
        assert [c["model"] for c in agent._client.models.calls] == ["gemini-hang-a"]  # out of time: no more models
        assert ev[-1]["by"] == "rules" and ev[-1]["text"]                             # the rules helper answered
    finally:
        for m in agent.models:
            HEALTH.slow_until.pop(m, None)
            HEALTH.errors.pop(m, None)


def test_photo_reading_also_stops_at_its_time_limit_and_says_try_again(monkeypatch):
    import time
    import rxsaathi.llm as llm
    from pydantic import BaseModel

    monkeypatch.setattr(llm, "PHOTO_BUDGET_S", 0.5)   # stands in for 60 s
    monkeypatch.setattr(llm, "MIN_TRY_S", 0.2)
    calls = []

    class Hanging:
        def generate_content(self, model, contents, config):
            calls.append(model)
            time.sleep(0.35)
            raise TimeoutError("504 DEADLINE_EXCEEDED")

    class Out(BaseModel):
        text: str = ""

    p = llm.GeminiProvider("not-a-real-key", ["gm-a", "gm-b", "gm-c"])
    p.client = type("C", (), {"models": Hanging()})()
    try:
        p.generate("system", "read this", Out, images=[b"not really a photo"])
        raise AssertionError("it should have stopped")
    except llm.LLMUnavailable as e:
        assert calls == ["gm-a"] and llm.is_timeout(str(e))   # counts as "AI busy, try again", not "bad photo"
    finally:
        for m in ("gm-a", "gm-b", "gm-c"):
            llm.HEALTH.slow_until.pop(m, None)
            llm.HEALTH.errors.pop(m, None)

def test_photo_failing_because_ai_is_busy_says_try_again_not_take_a_clearer_photo():
    img, fp = photo()
    agent = make_agent([])
    agent.engine = type("BusyEngine", (), {"analyze_image": staticmethod(
        lambda *a, **k: {"ok": False, "error": "Gemini: ServerError: 503 UNAVAILABLE. high demand"})})()
    ev = events(agent.run(Sessions().get("busy2"), "", "hi", img, "prescription", fp))
    texts = " ".join(e.get("text", "") for e in ev)
    assert "व्यस्त" in texts and "साफ़ फ़ोटो" not in texts
