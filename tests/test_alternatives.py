"""Cheaper same-salt medicines: other brands and Jan Aushadhi generics."""
from rxsaathi.alternatives import Alternatives, ja_units, pack_units, signature
from rxsaathi.identify import get_db
from rxsaathi.jan_aushadhi import parse_rows

DB = get_db()
ALTS = Alternatives(DB)


def find(name):
    return ALTS.find(DB.identify(name), name)


def test_every_bundled_jan_aushadhi_row_is_understood():
    ALTS.warm()
    assert ALTS.meta["matched"] == ALTS.meta["curated"]["rows"] >= 120


def test_exact_match_only_same_salt_strength_and_form():
    r = find("Dolo 650")
    assert [j["name"] for j in r["jan_aushadhi"]] == ["Paracetamol Tablets IP 650 mg"]
    assert "Paracetamol Tablets IP 500 mg" in [j["name"] for j in r["ja_other_strengths"]]  # shown, never as a swap
    assert all(b["unit_price"] > 0 for b in r["brands"]) and r["medicine"]["unit_price"] > r["jan_aushadhi"][0]["unit_price"]


def test_combination_and_slow_release_medicines():
    r = find("Gemer 1")  # glimepiride 1 mg + metformin 500 mg prolonged release
    assert r["jan_aushadhi"] and "Prolonged release" in r["jan_aushadhi"][0]["name"]
    r = find("Augmentin 625 Duo")
    assert r["jan_aushadhi"][0]["name"].startswith("Amoxycillin 500 mg and Potassium Clavulanate 125 mg")


def test_different_strength_syrup_is_not_offered_as_a_swap():
    r = find("Ascoril LS")
    assert r["jan_aushadhi"] == [] and r["ja_other_strengths"]


def test_narrow_therapeutic_index_warning():
    r = find("Thyronorm 50mcg")
    assert r["narrow"] == ["levothyroxine"]
    assert "doctor" in ALTS.summary(r, "en").lower() and "**" in ALTS.summary(r, "en")


def test_no_strength_asks_which_one():
    from rxsaathi.identify import Identification, Ingredient
    ident = Identification(query="paracetamol", status="generic", ingredients=[Ingredient(key="paracetamol", name="Paracetamol")])
    r = ALTS.find(ident, "paracetamol")
    assert r["need_strength"] and any("650" in o for o in r["options"])


def test_pack_and_unit_parsing():
    assert pack_units("strip of 15 tablets", "oral") == (15.0, "unit")
    assert pack_units("bottle of 100 ml Syrup", "liquid") == (100.0, "ml")
    assert ja_units("100's in Bottle", "oral") == (100.0, "unit")
    assert ja_units("60 ml", "liquid") == (60.0, "ml")
    assert signature(DB.identify("Dolo 650").ingredients) == (("paracetamol", 650.0, "mg"),)


def test_full_list_page_parser():
    html = """<table><tr><th>Drug Code</th><th>Generic Name</th><th>Unit Size</th><th>MRP (₹)</th><th>Group</th></tr>
    <tr><td>511</td><td>Paracetamol Tablets IP 650 mg</td><td>15's</td><td>15.47</td><td>Analgesic</td></tr>
    <tr><td>23</td><td>Paracetamol Tablets IP 500 mg</td><td>10's</td><td>₹ 6.56</td><td>Analgesic</td></tr>
    <tr><td>x</td><td>bad row</td><td>1</td><td>2</td></tr></table>"""
    assert parse_rows(html) == [["511", "Paracetamol Tablets IP 650 mg", "15's", 15.47, "Analgesic"],
                                ["23", "Paracetamol Tablets IP 500 mg", "10's", 6.56, "Analgesic"]]


def test_traffic_light_green_yellow_red():
    green = find("Dolo 650")
    assert green["ja_status"] == "green"
    yellow = find("Ascoril LS")        # Jan Aushadhi has these salts, but at another strength
    assert yellow["ja_status"] == "yellow" and yellow["ja_close"][0]["why"] == "strength"
    assert "chemist" in ALTS.summary(yellow, "en")
    release = find("Pan-D")            # same salts and strength; the slow-release part may differ
    assert release["ja_status"] == "yellow" and release["ja_close"][0]["why"] == "release"
    red = find("Ecosprin AV 75")       # aspirin + atorvastatin: not in the list at all
    assert red["ja_status"] == "red" and red["ja_close"] == [] and "not in the Jan Aushadhi list" in ALTS.summary(red, "en")
    assert ALTS.for_ai(yellow)["jan_aushadhi_match"].startswith("close")
