import pytest

from rxsaathi.identify import brand_key, get_db, parse_strength


@pytest.fixture(scope="module")
def db():
    return get_db()


def test_brand_key():
    assert brand_key("Dolo 650 Tablet")[0] == "dolo 650"
    assert brand_key("Tab. dolo650")[0] == "dolo 650"
    assert brand_key("Gemer 1 Tablet PR")[:3] == ("gemer 1", "tablet", "pr")


def test_parse_strength():
    assert parse_strength("650mg") == (650.0, "mg")
    assert parse_strength("1g") == (1000.0, "mg")
    assert parse_strength("500mcg") == (0.5, "mg")
    assert parse_strength("30mg/5ml") == (30.0, "mg/5ml")


@pytest.mark.parametrize("name, salts", [
    ("Dolo 650", {"paracetamol"}),
    ("Tab. Dolo-650", {"paracetamol"}),
    ("Combiflam", {"ibuprofen", "paracetamol"}),
    ("Pan 40", {"pantoprazole"}),
    ("Pan-D", {"pantoprazole", "domperidone"}),
    ("Pantocid 40", {"pantoprazole"}),
    ("Telma 40", {"telmisartan"}),
    ("Gemer 1", {"glimepiride", "metformin"}),
    ("Thyronorm 50", {"levothyroxine"}),
    ("Montair LC", {"montelukast", "levocetirizine"}),
    ("Paracetamol 650", {"paracetamol"}),
    ("Amoxicillin 500 + Clavulanic acid 125", {"amoxicillin", "clavulanic acid"}),
])
def test_identifies_common_indian_brands(db, name, salts):
    r = db.identify(name, form="tablet" if "+" not in name else None)
    assert r.found, name
    assert set(r.salt_keys) == salts


def test_misspelling_is_only_medium_confidence(db):
    r = db.identify("Pantocld 40", form="tablet")
    assert r.found and set(r.salt_keys) == {"pantoprazole"}
    assert r.confidence_level() != "high"


def test_unknown_name_is_not_guessed(db):
    r = db.identify("Zyxolin 20")
    assert r.status == "not_found" and not r.ingredients


def test_brand_family_without_strength(db):
    r = db.identify("Crocin")
    assert r.found and "paracetamol" in r.salt_keys and r.confidence_level() == "medium"


def test_printed_composition_wins(db):
    r = db.identify("Dolo 650", composition="Paracetamol IP 650 mg")
    assert r.found and r.confidence >= 0.97


def test_one_al_is_an_antihistamine_not_a_diabetes_tablet():
    from rxsaathi.identify import get_db
    db = get_db()
    for q in ["1-AL", "1 AL", "1AL", "one al", "1-AL Tablet"]:
        r = db.identify(q)
        assert r.status == "brand" and [i.key for i in r.ingredients] == ["levocetirizine"], q
    for q in ["Liv 52", "Ferium XT"]:   # short or variant names must not be guessed into a different medicine
        r = db.identify(q)
        assert r.status == "not_found" or "levocetirizine" not in [i.key for i in r.ingredients], q
    assert db.identify("Dollo 650").product_name == "Dolo 650 Tablet"   # real typos still work
