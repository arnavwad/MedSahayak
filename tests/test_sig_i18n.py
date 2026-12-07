import pytest

from rxsaathi.i18n import schedule_text
from rxsaathi.safety import numbers_in_text
from rxsaathi.sig import parse_sig


@pytest.mark.parametrize("kw, expect", [
    (dict(frequency="1-0-1", timing="after food", duration="x 5 days"), dict(morning=1, night=1, food="after", duration_days=5)),
    (dict(frequency="1-1-1", duration="3 days"), dict(morning=1, afternoon=1, night=1, duration_days=3)),
    (dict(frequency="½-0-½", duration="5/7"), dict(morning=0.5, night=0.5, duration_days=5)),
    (dict(frequency="BD", timing="AC", duration="2/52"), dict(times_per_day=2, food="before", duration_days=14)),
    (dict(frequency="TDS", dose="5 ml", form="syrup"), dict(times_per_day=3, dose_amount=5, dose_unit="ml")),
    (dict(frequency="0-0-1", timing="HS", duration="cont."), dict(night=1, bedtime=True, duration_note="continue")),
    (dict(frequency="OD", timing="empty stomach", duration="till next visit"), dict(times_per_day=1, food="empty", duration_note="until_review")),
    (dict(frequency="once a week"), dict(weekly=True)),
    (dict(frequency="SOS"), dict(as_needed=True)),
    (dict(frequency="q8h", duration="7 days"), dict(every_hours=8, duration_days=7)),
    (dict(frequency="1-0-1", timing="खाने के बाद", duration="५ दिन"), dict(morning=1, night=1, food="after", duration_days=5)),
    (dict(frequency="1-0-0", timing="BBF", duration="x 1 month"), dict(morning=1, food="before", duration_days=30)),
])
def test_parse_sig(kw, expect):
    s = parse_sig(**kw)
    for k, v in expect.items():
        assert getattr(s, k) == v, (kw, k, getattr(s, k))


def test_conflicting_codes_are_flagged():
    s = parse_sig(frequency="1-1-1", timing="BD")
    assert s.conflicts


def test_unknown_codes_are_reported_not_guessed():
    s = parse_sig(frequency="blah zorp")
    assert s.is_empty() and s.unparsed == ["blah", "zorp"]


@pytest.mark.parametrize("lang", ["en", "hi", "mr"])
def test_templates_keep_the_numbers(lang):
    s = parse_sig(frequency="1-0-1", timing="after food", duration="x 5 days")
    txt = schedule_text(s, lang)
    assert {"1", "5"} <= numbers_in_text(txt)
    assert numbers_in_text(txt) <= {"1", "5"}


def test_no_double_verb_in_hindi_marathi():
    s = parse_sig(frequency="1-0-0", timing="empty stomach", duration="cont.")
    assert "लें, और" in schedule_text(s, "hi") and schedule_text(s, "hi").count("लें") == 1
    assert schedule_text(s, "mr").count("घ्या") == 1


def test_bedtime_wording():
    s = parse_sig(frequency="0-0-1", timing="HS")
    assert "at bedtime" in schedule_text(s, "en") and "at night" not in schedule_text(s, "en")
