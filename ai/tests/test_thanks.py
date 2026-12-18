"""Unit tests for thanks.py. Gemini is mocked, so no API key or network is needed.

Run from the ai/ folder:  python -m pytest -q
"""

import json
import os
import sys
from unittest import mock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract  # noqa: E402
import thanks  # noqa: E402

COUPLE = "Anjali & Vishnu"
FAMILY = "Nair family"

RAMESH = {"name": "Rameshettan", "name_native": "രമേശേട്ടൻ", "place": "Kollam", "amount": 2001,
          "amount_words": "two thousand one", "message": "Best wishes", "script": "ml"}
SHARMA = {"name": "Sharma ji", "name_native": "शर्मा जी", "place": "Delhi", "amount": 5100, "script": "hi"}
PRIYA = {"name": "Priya", "amount": 1001, "script": "en"}

ML_TEXT = "പ്രിയപ്പെട്ട രമേശേട്ടാ, അനുഗ്രഹത്തിനും സമ്മാനത്തിനും നന്ദി. സ്നേഹത്തോടെ, Anjali & Vishnu"
HI_TEXT = "प्रिय शर्मा जी, आपके आशीर्वाद और उपहार के लिए धन्यवाद। सप्रेम, Anjali & Vishnu"


def gemini_reply(*messages):
    """Patch thanks._generate_text to return these messages (list of (id, text, text_en))."""
    payload = {"messages": [{"id": i, "text": t, "text_en": e} for i, t, e in messages]}
    return mock.patch.object(thanks, "_generate_text", return_value=payload)


def sent_prompt(mocked) -> str:
    return mocked.call_args[0][0]


# ---------------------------------------------------------------- language and address

@pytest.mark.parametrize("entry,language,expected", [
    ({"script": "ml"}, None, "ml"), ({"script": "hi"}, None, "hi"), ({"script": "en"}, None, "en"),
    ({}, None, "en"), ({"script": "ta"}, None, "en"), ({"script": "ml"}, "en", "en"),
    ({"script": "en"}, "HI", "hi"),
])
def test_pick_language(entry, language, expected):
    assert thanks.pick_language(entry, language) == expected


def test_address_keeps_kin_term():
    assert thanks.address_as(RAMESH, "en") == "Rameshettan"
    assert thanks.address_as(RAMESH, "ml") == "രമേശേട്ടൻ"
    assert thanks.address_as(SHARMA, "hi") == "शर्मा जी"


def test_address_as_override_wins():
    entry = dict(RAMESH, name="Ramesh Nair", address_as="Rameshettan")
    assert thanks.address_as(entry, "ml") == "Rameshettan"
    assert thanks.address_as(entry, "en") == "Rameshettan"


def test_address_ignores_native_in_wrong_script():
    entry = {"name": "Ramesh", "name_native": "रमेश"}
    assert thanks.address_as(entry, "ml") == "Ramesh"


def test_address_with_no_name():
    assert thanks.address_as({}, "en") == "dear one"


# ---------------------------------------------------------------- privacy: amount

def test_amount_not_sent_to_gemini_by_default():
    with gemini_reply((0, ML_TEXT, "Dear Rameshettan, thank you!")) as m:
        thanks.thank(RAMESH, COUPLE, FAMILY)
    prompt = sent_prompt(m)
    assert "2001" not in prompt and "2,001" not in prompt
    assert "two thousand" not in prompt
    assert '"amount"' not in prompt.split("Givers:", 1)[1]


def test_amount_sent_when_asked():
    with gemini_reply((0, ML_TEXT + " ₹2,001", "Thank you for ₹2,001")) as m:
        out = thanks.thank(RAMESH, COUPLE, FAMILY, include_amount=True)
    assert "₹2,001" in sent_prompt(m)
    assert out["source"] == "gemini"
    assert "2,001" in out["text_en"]


def test_leaked_amount_is_rejected():
    # Gemini should never see it, but if a number matching the amount shows up, use the template.
    with gemini_reply((0, "Dear Priya, thanks for the ₹1,001!", "Dear Priya, thanks for the ₹1,001!")):
        out = thanks.thank(PRIYA, COUPLE)
    assert out["source"] == "template"
    assert "1,001" not in out["text"] and "1001" not in out["text"]


@pytest.mark.parametrize("lang", ["ml", "hi", "en"])
def test_template_never_mentions_amount_by_default(lang):
    out = thanks.template_message(RAMESH, COUPLE, language=lang)
    for t in (out["text"], out["text_en"]):
        assert "2001" not in t and "2,001" not in t and "₹" not in t


@pytest.mark.parametrize("lang", ["ml", "hi", "en"])
def test_template_with_amount(lang):
    out = thanks.template_message(RAMESH, COUPLE, include_amount=True, language=lang)
    assert "₹2,001" in out["text"] and "₹2,001" in out["text_en"]


# ---------------------------------------------------------------- single message

def test_malayalam_message():
    with gemini_reply((0, ML_TEXT, "Dear Rameshettan, thank you for your blessings. Love, Anjali & Vishnu")) as m:
        out = thanks.thank(RAMESH, COUPLE, FAMILY)
    assert out == {"text": ML_TEXT, "text_en": "Dear Rameshettan, thank you for your blessings. Love, Anjali & Vishnu",
                   "language": "ml", "to": "രമേശേട്ടൻ", "source": "gemini"}
    prompt = sent_prompt(m)
    assert COUPLE in prompt and FAMILY in prompt
    assert "രമേശേട്ടൻ" in prompt and "Rameshettan" in prompt
    assert "Best wishes" in prompt  # their message is passed so it can be acknowledged


def test_hindi_message():
    with gemini_reply((0, HI_TEXT, "Dear Sharma ji, thank you!")):
        out = thanks.thank(SHARMA, COUPLE)
    assert out["language"] == "hi" and out["text"] == HI_TEXT and out["source"] == "gemini"


def test_english_text_equals_text_en():
    with gemini_reply((0, "ignored", "Dear Priya, thank you so much! Love, Anjali & Vishnu")):
        out = thanks.thank(PRIYA, COUPLE)
    assert out["language"] == "en"
    assert out["text"] == out["text_en"] == "Dear Priya, thank you so much! Love, Anjali & Vishnu"


def test_name_string_entry():
    with gemini_reply((0, "x", "Dear Ramesh Uncle, thank you!")):
        out = thanks.thank("Ramesh Uncle", COUPLE)
    assert out["to"] == "Ramesh Uncle" and out["language"] == "en"


def test_forced_language():
    with gemini_reply((0, "x", "Dear Rameshettan, thank you!")) as m:
        out = thanks.thank(RAMESH, COUPLE, language="en")
    assert out["language"] == "en" and out["to"] == "Rameshettan"
    assert '"language": "en"' in sent_prompt(m)


def test_sender_sign_off():
    with gemini_reply((0, "x", "Thanks!")) as m:
        thanks.thank(PRIYA, COUPLE, sender="Lakshmi & family")
    assert "Sign off as: Lakshmi & family" in sent_prompt(m)


def test_couple_required():
    with pytest.raises(ValueError):
        thanks.thank(PRIYA, "")


# ---------------------------------------------------------------- bad Gemini output -> template

@pytest.mark.parametrize("text,text_en", [
    ("", "Thanks"),                                     # empty
    ("Dear Rameshettan, thank you", "Thanks"),          # asked for Malayalam, got English
    (ML_TEXT * 20, "Thanks"),                           # far too long for WhatsApp
])
def test_unusable_reply_falls_back(text, text_en):
    with gemini_reply((0, text, text_en)):
        out = thanks.thank(RAMESH, COUPLE)
    assert out["source"] == "template" and out["language"] == "ml"
    assert "രമേശേട്ടൻ" in out["text"] and "Rameshettan" in out["text_en"]


def test_missing_id_falls_back():
    with gemini_reply((5, ML_TEXT, "Thanks")):
        out = thanks.thank(RAMESH, COUPLE)
    assert out["source"] == "template"


def test_gemini_down_falls_back():
    with mock.patch.object(thanks, "_generate_text", side_effect=extract.ExtractionError("quota")):
        out = thanks.thank(SHARMA, COUPLE)
    assert out["source"] == "template" and "शर्मा जी" in out["text"] and "Anjali & Vishnu" in out["text"]


def test_gemini_down_no_fallback_raises():
    with mock.patch.object(thanks, "_generate_text", side_effect=extract.ExtractionError("quota")):
        with pytest.raises(extract.ExtractionError):
            thanks.thank(SHARMA, COUPLE, fallback=False)


def test_unusable_reply_no_fallback_raises():
    with gemini_reply((0, "", "")):
        with pytest.raises(extract.ExtractionError):
            thanks.thank(SHARMA, COUPLE, fallback=False)


# ---------------------------------------------------------------- batch

def test_batch_keeps_order_and_languages():
    with gemini_reply((2, "x", "Dear Priya, thanks!"), (0, ML_TEXT, "Dear Rameshettan, thanks!"),
                      (1, HI_TEXT, "Dear Sharma ji, thanks!")) as m:
        out = thanks.thank_all([RAMESH, SHARMA, PRIYA], COUPLE, FAMILY)
    assert m.call_count == 1
    assert [o["language"] for o in out] == ["ml", "hi", "en"]
    assert [o["text_en"] for o in out] == ["Dear Rameshettan, thanks!", "Dear Sharma ji, thanks!", "Dear Priya, thanks!"]
    assert all(o["source"] == "gemini" for o in out)


def test_batch_partial_fallback():
    with gemini_reply((0, ML_TEXT, "Dear Rameshettan, thanks!")):
        out = thanks.thank_all([RAMESH, SHARMA], COUPLE)
    assert [o["source"] for o in out] == ["gemini", "template"]


def test_batch_is_chunked():
    entries = [{"name": f"Guest {i}", "script": "en"} for i in range(23)]

    def fake(prompt, schema):
        givers = json.loads(prompt.split("Givers:\n", 1)[1])
        return {"messages": [{"id": g["id"], "text": "x", "text_en": f"Thanks {g['address_as']}"} for g in givers]}

    with mock.patch.object(thanks, "_generate_text", side_effect=fake) as m:
        out = thanks.thank_all(entries, COUPLE)
    assert m.call_count == 3
    assert [o["text_en"] for o in out] == [f"Thanks Guest {i}" for i in range(23)]


def test_batch_empty():
    with mock.patch.object(thanks, "_generate_text") as m:
        assert thanks.thank_all([], COUPLE) == []
    m.assert_not_called()


def test_batch_must_be_list():
    with pytest.raises(ValueError):
        thanks.thank_all("Priya", COUPLE)


# ---------------------------------------------------------------- Gemini call (SDK mocked)

class _FakeErr(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        self.code = code


def _fake_sdk(responses):
    """Patch the client so generate_content returns/raises each item in turn."""
    client = mock.MagicMock()
    client.models.generate_content.side_effect = responses
    types = mock.MagicMock()
    genai = mock.MagicMock(types=types)
    return client, mock.patch.dict(sys.modules, {"google.genai": genai, "google.genai.types": types,
                                                 "google": mock.MagicMock(genai=genai)})


def test_generate_text_falls_through_models(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    ok = mock.MagicMock(text='{"messages": []}')
    client, mods = _fake_sdk([_FakeErr("quota", 429), ok])
    with mods, mock.patch.object(extract, "_get_client", return_value=client):
        assert thanks._generate_text("p", thanks.SCHEMA) == {"messages": []}
    models = [c.kwargs["model"] for c in client.models.generate_content.call_args_list]
    assert models == extract.DEFAULT_MODELS[:2]


def test_generate_text_bad_key_stops(monkeypatch):
    client, mods = _fake_sdk([_FakeErr("API_KEY_INVALID", 400)])
    with mods, mock.patch.object(extract, "_get_client", return_value=client):
        with pytest.raises(extract.ExtractionError, match="API key"):
            thanks._generate_text("p", thanks.SCHEMA)
    assert client.models.generate_content.call_count == 1


def test_no_key_uses_template(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(extract, "_client", None)
    out = thanks.thank(PRIYA, COUPLE)
    assert out["source"] == "template" and out["text"].startswith("Dear Priya")


# ---------------------------------------------------------------- Lambda

def _body(resp):
    return json.loads(resp["body"])


def test_handler_single():
    with gemini_reply((0, ML_TEXT, "Dear Rameshettan, thanks!")):
        resp = thanks.handler({"body": json.dumps({"envelope": RAMESH, "couple": COUPLE, "host_family": FAMILY})})
    assert resp["statusCode"] == 200
    assert _body(resp)["text"] == ML_TEXT
    assert resp["headers"]["Access-Control-Allow-Origin"] == "*"


def test_handler_batch_direct_invoke():
    with gemini_reply((0, ML_TEXT, "a"), (1, HI_TEXT, "b")):
        resp = thanks.handler({"envelopes": [RAMESH, SHARMA], "couple": COUPLE})
    assert resp["statusCode"] == 200
    assert [m["text_en"] for m in _body(resp)["messages"]] == ["a", "b"]


def test_handler_include_amount_string():
    with gemini_reply((0, "x", "Thanks for ₹1,001")) as m:
        resp = thanks.handler({"body": json.dumps({"envelope": PRIYA, "couple": COUPLE, "include_amount": "true"})})
    assert resp["statusCode"] == 200 and "₹1,001" in sent_prompt(m)


def test_handler_include_amount_false_string():
    with gemini_reply((0, "x", "Thanks!")) as m:
        thanks.handler({"envelope": PRIYA, "couple": COUPLE, "include_amount": "false"})
    assert "1,001" not in sent_prompt(m)


@pytest.mark.parametrize("payload", [
    {"couple": COUPLE},                                       # no envelope
    {"envelope": PRIYA},                                      # no couple
    {"envelopes": "Priya", "couple": COUPLE},                 # not a list
    {"envelope": PRIYA, "couple": COUPLE, "language": "ta"},  # bad language
])
def test_handler_400(payload):
    assert thanks.handler({"body": json.dumps(payload)})["statusCode"] == 400


def test_handler_bad_json():
    assert thanks.handler({"body": "{not json"})["statusCode"] == 400


def test_handler_502_without_fallback():
    with mock.patch.object(thanks, "_generate_text", side_effect=extract.ExtractionError("down")):
        resp = thanks.handler({"envelope": PRIYA, "couple": COUPLE, "fallback": False})
    assert resp["statusCode"] == 502


def test_handler_options():
    assert thanks.handler({"httpMethod": "OPTIONS"})["statusCode"] == 200


def test_handler_base64_body():
    import base64
    raw = base64.b64encode(json.dumps({"envelope": PRIYA, "couple": COUPLE}).encode()).decode()
    with gemini_reply((0, "x", "Thanks!")):
        resp = thanks.handler({"body": raw, "isBase64Encoded": True})
    assert resp["statusCode"] == 200
