import json
from datetime import date

import pytest

from app import llm
from app.explain import T, explain
from app.reader import read
from eval.run import load, score

ALL = [it for s in ("dev", "heldout", "stress", "fresh", "final") for it in load(s)]


@pytest.mark.parametrize("item", ALL, ids=lambda i: i["gold"]["id"])
def test_every_card_points_at_real_text_and_has_both_languages(item):
    result = explain(read(item["text"]))
    assert result["ok"]
    for c in result["cards"]:
        assert c["text"]["en"] and c["text"]["ur"]
        if c["source"]:
            a, b = c["source"]
            assert result["text"][a:b].strip()


@pytest.mark.parametrize("item", ALL, ids=lambda i: i["gold"]["id"])
def test_a_missed_date_is_never_silent(item):
    r = read(item["text"])
    if item["gold"]["key_date"] and not (r.key_date and r.key_date.value):
        assert r.unread_dates or (r.key_date and r.key_date.value is None)


def test_no_confident_wrong_dates_in_any_set():
    assert all(score(s)["wrong_dates"] == 0 for s in ("dev", "heldout", "stress", "fresh", "final"))


def test_unwrap_keeps_positions():
    text = "Toimita työsopimuksesi ja viimeisin palkkalaskelmasi viimeistään\n1.2.2027. Kiitos."
    r = read("Kela\n11.1.2027\n\n" + text)
    assert r.key_date.value == date(2027, 2, 1) and len(r.text) == len("Kela\n11.1.2027\n\n" + text)


def test_missing_letter_date_is_asked_for_and_can_be_given():
    text = next(i["text"] for i in ALL if i["gold"]["id"] == "H12")
    assert read(text).key_date.value is None
    assert read(text, sent_override=date(2027, 1, 11)).key_date.value == date(2027, 2, 17)


@pytest.mark.parametrize("text", [
    "Dear customer, your application has been received and we will contact you soon.",
    "Hej, du måste betala fakturan senast den 5.2.2027 och skicka in blanketten till oss.",
])
def test_other_languages_are_refused(text):
    assert "not_finnish" in read(text).warnings


def test_unknown_number_word_is_left_unread():
    r = read("Kela\n11.1.2027\n\nToimita vuokrasopimus kahdeksan viikon kuluessa tämän kirjeen päiväyksestä.")
    assert r.key_date is None and r.unread_dates


def test_every_value_the_reader_can_return_has_text():
    from app import reader
    assert {n for n, _ in reader.SENDERS} <= set(T["sender"])
    assert set(reader.DOCS) <= set(T["document"])
    assert {n for n, _ in reader.CONSEQUENCES} <= set(T["consequence"])


# ---- the model may only point ------------------------------------------------
def letter():
    return read(next(i["text"] for i in ALL if i["gold"]["id"] == "Z04"))


def test_model_can_point_and_code_reads_the_date():
    r = letter()
    n = next(i for i, s in enumerate(r.sentences) if "2.3.2027" in s.text) + 1
    assert llm.point_at_date(r, ask=lambda *_: json.dumps({"sentence": n})).value == date(2027, 3, 2)


@pytest.mark.parametrize("answer", ['{"sentence": 0}', '{"sentence": 999}', '{"sentence": -1}', "The date is 9.9.2027", "", '{"date": "2027-09-09"}', '{"sentence": "x"}', '{"sentence": 1}'])
def test_bad_model_answers_are_thrown_away(answer):
    assert llm.point_at_date(letter(), ask=lambda *_: answer) is None


def test_personal_id_is_masked():
    assert "131052-308T" not in llm.mask("Henkilötunnus 131052-308T") and "010101A" not in llm.mask("010101A123N")
