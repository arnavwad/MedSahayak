"""The web API behind the page: fast lookups, three languages at once, privacy and safety."""
import io
import json
import time

from fastapi.testclient import TestClient
from PIL import Image

import app as webapp
from rxsaathi.config import SAMPLES_DIR

client = TestClient(webapp.app)


def test_page_and_assets_load():
    r = client.get("/")
    assert r.status_code == 200 and "MedSahayak" in r.text
    assert client.get("/web/app.js").status_code == 200
    assert client.get("/web/app.css").status_code == 200
    assert client.get("/web/fonts/anek-latin.woff2").status_code == 200


def test_status_reports_offline_in_tests():
    s = client.get("/api/status").json()
    assert s["ai"] is False and "prescription" in s["samples"]


def test_suggest_is_fast_and_useful():
    t0 = time.perf_counter()
    items = client.get("/api/suggest", params={"q": "dolo 6"}).json()["items"]
    assert time.perf_counter() - t0 < 0.5
    assert items and items[0]["label"] == "Dolo 650 Tablet"
    assert "Paracetamol" in items[0]["contains"]
    generic = client.get("/api/suggest", params={"q": "parac"}).json()["items"]
    assert generic[0]["generic"] is True and generic[0]["label"].lower().startswith("paracetamol")
    assert client.get("/api/suggest", params={"q": "d"}).json()["items"] == []


def test_lookup_returns_all_three_languages():
    d = client.post("/api/lookup", json={"q": "Dolo 650"}).json()
    assert d["ok"] and set(d["views"]) == {"en", "hi", "mr"}
    en, hi = d["views"]["en"]["cards"][0], d["views"]["hi"]["cards"][0]
    assert en["title"] == hi["title"] == "Dolo 650 Tablet"
    assert en["what_it_is"][0][1] != hi["what_it_is"][0][1]  # translated
    assert d["history_entry"]["medicines"][0]["salts"] == ["paracetamol"]


def test_lookup_danger_words_give_emergency_not_answer():
    d = client.post("/api/lookup", json={"q": "chest pain"}).json()
    assert "emergency" in d and "112" in d["emergency"]["en"][0]["text"]


def test_lookup_rejects_empty_and_huge_input():
    assert client.post("/api/lookup", json={"q": "  "}).status_code == 400
    assert client.post("/api/lookup", json={"q": "x" * 500}).status_code == 422


def _png(path):
    return {"photo": (path.name, path.read_bytes(), "image/png")}


def test_prescription_flow_with_cross_check():
    first = client.post("/api/prepare", files=_png(SAMPLES_DIR / "rx_fever_gp.png")).json()
    assert first["image"].startswith("data:image/jpeg;base64,") and len(first["fingerprint"]) == 64
    # the page sends back the blacked-out picture + the fingerprint of the original
    img = Image.open(io.BytesIO(__import__("base64").b64decode(first["image"].split(",", 1)[1])))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    r1 = client.post("/api/read", files={"photo": ("rx.jpg", buf.getvalue(), "image/jpeg")},
                     data={"fingerprint": first["fingerprint"]}).json()
    assert r1["ok"] and r1["meta"]["from_cache"] is True
    titles = [c["title"] for c in r1["views"]["en"]["cards"]]
    assert "Dolo 650 Tablet" in titles
    dolo = next(c for c in r1["views"]["en"]["cards"] if c["title"] == "Dolo 650 Tablet")
    assert [s["n"] for s in dolo["dose"]["slots"]] == [1, 1, 1] and dolo["dose"]["food"] == "after"

    # second prescription from another doctor: duplicates are caught across both
    second = client.post("/api/prepare", files=_png(SAMPLES_DIR / "rx_ortho.png")).json()
    session = [m for m in r1["analysis"]["meds"] if not m.get("unclear")]
    import json
    r2 = client.post("/api/read", files={"photo": ("rx.jpg", (SAMPLES_DIR / "rx_ortho.png").read_bytes(), "image/png")},
                     data={"fingerprint": second["fingerprint"], "session": json.dumps(session)}).json()
    codes = [a["code"] for a in r2["views"]["en"]["alerts"]]
    assert codes.count("dup_salt") >= 2  # paracetamol twice, pantoprazole twice


def test_unknown_photo_without_ai_fails_politely():
    img = Image.new("RGB", (400, 300), "white")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    d = client.post("/api/read", files={"photo": ("x.png", buf.getvalue(), "image/png")}).json()
    assert d["ok"] is False and "GEMINI_API_KEY" in d["error"]


def test_not_an_image_is_rejected():
    r = client.post("/api/prepare", files={"photo": ("x.png", b"not a picture", "image/png")})
    assert r.status_code == 400


def test_strip_sample_identifies_dolo():
    d = client.post("/api/strip", files=_png(SAMPLES_DIR / "strip_dolo.png")).json()
    assert d["ok"] and d["views"]["en"]["cards"][0]["title"].startswith("Dolo 650")


def test_more_info_offline_is_quick_and_safe():
    d = client.post("/api/lookup", json={"q": "Dolo 650"}).json()
    t0 = time.perf_counter()
    m = client.post("/api/more", json={"analysis": d["analysis"], "med_id": "m0", "lang": "hi"}).json()
    assert time.perf_counter() - t0 < 1.0
    assert m["ok"] and m["ai"] is False
    bad = client.post("/api/more", json={"analysis": d["analysis"], "med_id": "m9", "lang": "hi"}).json()
    assert bad["ok"] is False


def test_ask_offline_says_dont_know_and_flags_danger():
    d = client.post("/api/lookup", json={"q": "Dolo 650"}).json()
    a = client.post("/api/ask", json={"question": "Can I take it at night?", "analysis": d["analysis"], "lang": "en"}).json()
    assert a["type"] == "answer" and "don't know" in a["text"]
    e = client.post("/api/ask", json={"question": "I want to end my life", "analysis": d["analysis"], "lang": "en"}).json()
    assert e["type"] == "emergency" and "14416" in e["messages"][0]["text"]


def test_samples_are_allowlisted():
    assert client.get("/samples/rx_fever_gp.png").status_code == 200
    assert client.get("/samples/../app.py").status_code == 404
    assert client.get("/samples/ground_truth.json").status_code == 404


def _chat(**form):
    r = client.post("/api/chat", data={"sid": "api-test", "lang": "en", **form})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    return [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]


def test_chat_commands_options_and_prices_over_http():
    ev = _chat(message="read prescription")
    assert {"type": "action", "action": "open_photo", "kind": "prescription"} in ev and ev[-1] == {"type": "done"}
    ev = _chat(message="My mother takes Telma 40 every day and it costs a lot", first="1")
    assert any(e["type"] == "options" for e in ev)
    ev = _chat(message="Telma 40", intent="cheaper")
    card = next(e for e in ev if e["type"] == "alternatives")["items"][0]
    assert card["jan_aushadhi"][0]["name"].startswith("Telmisartan") and card["jan_aushadhi"][0]["saving_pct"] > 50
    assert client.get("/api/status").json()["jan_aushadhi"]


def test_translate_needs_the_ai_and_never_changes_numbers(monkeypatch):
    r = client.post("/api/translate", json={"lang": "hi", "items": [{"id": "a", "text": "Take 1 tablet."}]})
    assert r.status_code == 503   # tests run without a key
    from rxsaathi import llm
    from rxsaathi.schemas import TranslationItem, Translations

    def fake(providers, system, prompt, schema, images=None, temperature=0.1):
        assert "Hindi" in system and schema is Translations
        return Translations(items=[TranslationItem(id="a", text="**Dolo 650** बुखार और दर्द की दवा है।"),
                                   TranslationItem(id="b", text="दिन में दो बार लें।")]), "fake"
    monkeypatch.setattr(llm, "run_with_fallback", fake)
    monkeypatch.setattr(webapp.ENGINE, "providers", [object()])
    out = webapp.ENGINE.translate([("a", "**Dolo 650** is for fever and pain."), ("b", "Take it 3 times a day.")], "hi")
    assert [x["id"] for x in out] == ["a"]        # "b" lost the number 3, so the English stays


def test_quick_facts_are_checked_and_saved(monkeypatch, tmp_path):
    assert client.post("/api/facts", json={"salts": [{"key": "cefixime", "name": "Cefixime"}]}).status_code == 503
    from rxsaathi import llm, pipeline
    from rxsaathi.schemas import QuickFact, QuickFacts

    def fake(providers, system, prompt, schema, images=None, temperature=0.1):
        assert schema is QuickFacts and "no doses" in system.lower()
        ok = dict(what_en="Antibiotic (cephalosporin)", used_en="Used to treat bacterial infections such as throat, ear and urine infections.",
                  what_hi="एंटीबायोटिक", used_hi="गले, कान और पेशाब के बैक्टीरियल संक्रमण।",
                  what_mr="प्रतिजैविक", used_mr="घसा, कान आणि लघवीचे जिवाणू संसर्ग.")
        bad = dict(ok, used_en="Take 2 tablets a day for infections.")
        return QuickFacts(items=[QuickFact(key="cefixime", **ok), QuickFact(key="xyz", **bad)]), "fake"

    monkeypatch.setattr(llm, "run_with_fallback", fake)
    monkeypatch.setattr(pipeline, "DATA_DIR", tmp_path)
    monkeypatch.setattr(webapp.ENGINE, "providers", [object()])
    out = webapp.ENGINE.quick_facts([("cefixime", "Cefixime 200mg"), ("xyz", "Xyz")])
    assert list(out) == ["cefixime"] and out["cefixime"]["hi"]["what"] == "एंटीबायोटिक"   # the dose-giving one is dropped
    assert out["cefixime"]["en"]["used"].startswith("Bacterial infections")   # not "Used for: Used to treat ..."
    assert (tmp_path / "runtime" / "ai_facts3.json").exists()


def test_side_effects_dropdown_offline_shows_the_checked_list():
    d = client.post("/api/lookup", json={"q": "Dolo 650"}).json()
    se = client.post("/api/side_effects", json={"analysis": d["analysis"], "med_id": "m0", "lang": "en"}).json()
    assert se["ok"] and se["checked"] and se["ai"] == [] and not se["in_english"]
    hi = client.post("/api/side_effects", json={"analysis": d["analysis"], "med_id": "m0", "lang": "hi"}).json()
    assert hi["checked"] and hi["in_english"]          # no AI here: the checked list stays in English, marked as such
    assert client.post("/api/side_effects", json={"analysis": d["analysis"], "med_id": "m9", "lang": "en"}).json()["ok"] is False



def test_quick_facts_ask_again_for_an_ingredient_skipped_in_the_batch(monkeypatch, tmp_path):
    from rxsaathi import llm, pipeline
    from rxsaathi.schemas import QuickFact, QuickFacts

    ok = dict(what_en="Enzyme that eases swelling", used_en="Swelling after an injury or surgery",
              what_hi="सूजन कम करने वाला एंजाइम", used_hi="चोट या सर्जरी के बाद सूजन",
              what_mr="सूज कमी करणारे एन्झाईम", used_mr="दुखापत किंवा शस्त्रक्रियेनंतरची सूज")
    calls = []

    def fake(providers, system, prompt, schema, images=None, temperature=0.1):
        calls.append(prompt)
        if len(calls) == 1:   # first batch: one answered under a capitalised key, one skipped
            return QuickFacts(items=[QuickFact(key="Aceclofenac", **dict(ok, what_en="Painkiller (NSAID)")),
                                     QuickFact(key="serratiopeptidase", known=False)]), "fake"
        return QuickFacts(items=[QuickFact(key="serratiopeptidase", **ok)]), "fake"

    monkeypatch.setattr(llm, "run_with_fallback", fake)
    monkeypatch.setattr(pipeline, "DATA_DIR", tmp_path)
    monkeypatch.setattr(webapp.ENGINE, "providers", [object()])
    out = webapp.ENGINE.quick_facts([("aceclofenac", "Aceclofenac"), ("serratiopeptidase", "Serratiopeptidase")])
    assert out["aceclofenac"]["en"]["what"] == "Painkiller (NSAID)" and out["serratiopeptidase"]["en"]["what"].startswith("Enzyme")
    assert len(calls) == 2 and "aceclofenac" not in calls[1]          # only the skipped one is asked again
