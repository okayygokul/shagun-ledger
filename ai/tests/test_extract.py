"""Unit tests for extract.py. Gemini is mocked, so no API key or network is needed.

Run from the ai/ folder:  python -m pytest -q
"""

import base64
import json
import os
import sys
from datetime import date, timedelta
from unittest import mock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extract  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
FUTURE = (date.today() + timedelta(days=60)).isoformat()


def fake_gemini(payload):
    """Patch extract._generate to return payload (a dict) without calling Gemini."""
    return mock.patch.object(extract, "_generate", return_value=payload)


# ---------------------------------------------------------------- amount parsing

@pytest.mark.parametrize("text,expected", [
    ("two thousand one", 2001),
    ("Two Thousand and One Rupees Only", 2001),
    ("five hundred one", 501),
    ("eleven hundred one", 1101),
    ("twenty-five thousand one", 25001),
    ("one lakh one", 100001),
    ("1 lakh", 100000),
    ("Rs. ten thousand one only", 10001),
    ("hundred and one", 101),
    ("", None),
    (None, None),
    ("best wishes", None),
])
def test_words_to_number(text, expected):
    assert extract.words_to_number(text) == expected


@pytest.mark.parametrize("value,expected", [
    (2001, 2001), ("2,001", 2001), ("₹ 2001/-", 2001), ("Rs.501", 501),
    ("൨൦൦൧", 2001), ("२५०१", 2501), ("1,00,001", 100001), (None, None), ("", None), (-5, None),
])
def test_parse_amount(value, expected):
    assert extract.parse_amount(value) == expected


# ---------------------------------------------------------------- envelopes

GOOD = {
    "name": "Ramesh Nair", "name_native": "രമേശ് നായർ", "place": "Kollam",
    "amount": 2001, "amount_words": "two thousand one", "message": "Best wishes",
    "script": "ml", "confidence": {"name": 0.92, "place": 0.8, "amount": 0.97},
}


def test_extract_envelope_clean():
    with fake_gemini({"envelopes": [GOOD]}):
        out = extract.extract_envelopes(JPEG)
    env = out["envelopes"][0]
    for key in ("name", "name_native", "place", "amount", "amount_words", "message", "script"):
        assert env[key] == GOOD[key]
    assert env["confidence"] == GOOD["confidence"]
    assert env["checks"] == {"amount_words_match": True, "low_confidence": [],
                             "needs_review": False, "issues": []}


def test_digits_and_words_disagree():
    bad = {**GOOD, "amount": 2501}
    with fake_gemini({"envelopes": [bad]}):
        env = extract.extract_envelopes(JPEG)["envelopes"][0]
    assert env["checks"]["amount_words_match"] is False
    assert env["checks"]["needs_review"] is True
    assert "digits say 2501 but words say 2001" in env["checks"]["issues"]


def test_low_confidence_flagged():
    shaky = {**GOOD, "confidence": {"name": 0.55, "place": 0.4, "amount": 0.95}}
    with fake_gemini({"envelopes": [shaky]}):
        env = extract.extract_envelopes(JPEG)["envelopes"][0]
    assert env["checks"]["low_confidence"] == ["name", "place"]
    assert env["checks"]["needs_review"] is True


def test_amount_from_words_only():
    words_only = {**GOOD, "amount": None, "amount_words": "five hundred one"}
    with fake_gemini({"envelopes": [words_only]}):
        env = extract.extract_envelopes(JPEG)["envelopes"][0]
    assert env["amount"] == 501
    assert env["confidence"]["amount"] <= 0.6
    assert "amount" in env["checks"]["low_confidence"]
    assert env["checks"]["needs_review"] is True


def test_no_amount_at_all():
    none = {**GOOD, "amount": None, "amount_words": None}
    with fake_gemini({"envelopes": [none]}):
        env = extract.extract_envelopes(JPEG)["envelopes"][0]
    assert env["amount"] is None
    assert "no amount found" in env["checks"]["issues"]


def test_messy_model_output_is_normalized():
    messy = {"name": "  Sharma ji ", "amount": "₹ 1,101/-", "script": "devanagari",
             "confidence": {"name": "0.9", "amount": 1.4}}
    with fake_gemini({"envelopes": [messy]}):
        env = extract.extract_envelopes(JPEG)["envelopes"][0]
    assert env["name"] == "Sharma ji"
    assert env["amount"] == 1101
    assert env["script"] == "en"  # unknown script falls back
    assert env["confidence"] == {"name": 0.9, "place": 0.0, "amount": 1.0}
    assert env["amount_words"] is None and env["checks"]["amount_words_match"] is None


def test_notebook_page_many_entries():
    rows = [{**GOOD, "name": f"Guest {i}", "amount": 1001, "amount_words": None} for i in range(5)]
    with fake_gemini({"envelopes": rows}):
        out = extract.extract_envelopes(JPEG)
    assert len(out["envelopes"]) == 5


def test_single_object_response_is_wrapped():
    with fake_gemini(GOOD):
        out = extract.extract_envelopes(JPEG)
    assert out["envelopes"][0]["name"] == "Ramesh Nair"


def test_empty_image_rejected():
    with pytest.raises(ValueError):
        extract.extract_envelopes(b"")


# ---------------------------------------------------------------- invites

def test_extract_invite():
    raw = {"couple": "Anjali & Vishnu", "host_family": "Nair family", "date": FUTURE,
           "venue": "Kollam", "confidence": {"couple": 0.95, "host_family": 0.9, "date": 0.9, "venue": 0.85}}
    with fake_gemini(raw):
        inv = extract.extract_invite(JPEG)
    assert inv["couple"] == "Anjali & Vishnu"
    assert inv["date"] == FUTURE
    assert inv["checks"]["needs_review"] is False


@pytest.mark.parametrize("value,expected", [
    ("2027-01-15", "2027-01-15"), ("15/01/2027", "2027-01-15"), ("15th January 2027", "2027-01-15"),
    ("January 15, 2027", "2027-01-15"), ("൧൫-൦൧-൨൦൨൭", "2027-01-15"), ("next Sunday", None), (None, None),
])
def test_normalize_date(value, expected):
    assert extract.normalize_date(value) == expected


def test_invite_unreadable_date_flagged():
    with fake_gemini({"couple": "A & B", "host_family": "X family", "date": "Thulam 12", "venue": "Kochi"}):
        inv = extract.extract_invite(JPEG)
    assert inv["date"] is None
    assert inv["checks"]["needs_review"] is True


# ---------------------------------------------------------------- Gemini plumbing

def test_parse_json_strips_code_fence():
    assert extract._parse_json('```json\n{"envelopes": []}\n```') == {"envelopes": []}


def test_parse_json_rejects_garbage():
    with pytest.raises(extract.ExtractionError):
        extract._parse_json("sorry, I can't read that")


def test_missing_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(extract, "_client", None)
    with pytest.raises(extract.ExtractionError, match="GEMINI_API_KEY"):
        extract._get_client()


@pytest.fixture
def no_sleep(monkeypatch):
    sleeps = []
    monkeypatch.setattr(extract.time, "sleep", sleeps.append)
    return sleeps


class _CodeErr(Exception):
    def __init__(self, msg, code):
        super().__init__(msg)
        self.code = code


def test_model_fallback(monkeypatch):
    calls = []

    class Models:
        def generate_content(self, model, contents, config):
            calls.append(model)
            if len(calls) == 1:
                raise RuntimeError("429 quota exhausted")
            return mock.Mock(text='{"envelopes": []}')

    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    monkeypatch.setenv("GEMINI_MODEL", "my-model")
    assert extract._generate(JPEG, "image/jpeg", "p", {}) == {"envelopes": []}
    assert calls == ["my-model", extract.DEFAULT_MODELS[0]]


def test_all_models_fail(monkeypatch, no_sleep):
    class Models:
        def generate_content(self, **kw):
            raise RuntimeError("down")

    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    with pytest.raises(extract.ExtractionError, match="All Gemini models failed"):
        extract._generate(JPEG, "image/jpeg", "p", {})


def test_bad_key_does_not_try_other_models(monkeypatch):
    calls = []

    class Models:
        def generate_content(self, model, **kw):
            calls.append(model)
            raise RuntimeError("400 INVALID_ARGUMENT API_KEY_INVALID")

    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    with pytest.raises(extract.ExtractionError, match="API key"):
        extract._generate(JPEG, "image/jpeg", "p", {})
    assert len(calls) == 1


def test_detect_mime():
    assert extract.detect_mime(JPEG) == "image/jpeg"
    assert extract.detect_mime(b"\x89PNG\r\n\x1a\n....") == "image/png"
    assert extract.detect_mime(b"RIFF\0\0\0\0WEBPVP8 ") == "image/webp"


# ---------------------------------------------------------------- Lambda handler

def api_event(body, b64=False):
    text = json.dumps(body)
    if b64:
        text = base64.b64encode(text.encode()).decode()
    return {"httpMethod": "POST", "body": text, "isBase64Encoded": b64}


IMG_B64 = base64.b64encode(JPEG).decode()


def test_handler_envelope_via_api_gateway():
    with fake_gemini({"envelopes": [GOOD]}) as gen:
        resp = extract.handler(api_event({"image": IMG_B64}), None)
    assert resp["statusCode"] == 200
    assert resp["headers"]["Access-Control-Allow-Origin"] == "*"
    body = json.loads(resp["body"])
    assert body["envelopes"][0]["name_native"] == "രമേശ് നായർ"
    assert gen.call_args.args[0] == JPEG


def test_handler_base64_encoded_body_and_invite():
    with fake_gemini({"couple": "A & B", "host_family": "N family", "date": FUTURE, "venue": "Kollam"}):
        resp = extract.handler(api_event({"image": IMG_B64, "kind": "invite"}, b64=True), None)
    assert resp["statusCode"] == 200
    assert json.loads(resp["body"])["date"] == FUTURE


def test_handler_direct_invoke_with_data_url():
    with fake_gemini({"envelopes": []}) as gen:
        resp = extract.handler({"image": "data:image/png;base64," + IMG_B64}, None)
    assert resp["statusCode"] == 200
    assert gen.call_args.args[1] == "image/png"


def test_handler_errors():
    assert extract.handler(api_event({}), None)["statusCode"] == 400
    assert extract.handler(api_event({"image": IMG_B64, "kind": "selfie"}), None)["statusCode"] == 400
    assert extract.handler({"httpMethod": "POST", "body": "not json"}, None)["statusCode"] == 400
    assert extract.handler({"httpMethod": "OPTIONS"}, None)["statusCode"] == 200
    with mock.patch.object(extract, "_generate", side_effect=extract.ExtractionError("down")):
        assert extract.handler(api_event({"image": IMG_B64}), None)["statusCode"] == 502


# ---------------------------------------------------------------- CLI

def test_cli(tmp_path, capsys):
    photo = tmp_path / "env.jpg"
    photo.write_bytes(JPEG)
    with fake_gemini({"envelopes": [GOOD]}):
        assert extract.main([str(photo)]) == 0
    assert json.loads(capsys.readouterr().out)["envelopes"][0]["amount"] == 2001


def test_default_models_have_no_alias_names():
    # "gemini-flash-latest" returned 404 on the v1 API; keep to concrete model names.
    assert "gemini-flash-latest" not in extract.DEFAULT_MODELS
    assert all(m.startswith("gemini-") and m[7].isdigit() for m in extract.DEFAULT_MODELS)


def test_busy_models_retry_with_backoff(monkeypatch, no_sleep):
    calls = []
    n_models = len(extract.DEFAULT_MODELS)

    class Models:
        def generate_content(self, model, **kw):
            calls.append(model)
            if len(calls) <= n_models:  # whole first round is busy
                raise _CodeErr("503 UNAVAILABLE high demand", 503)
            return mock.Mock(text='{"envelopes": []}')

    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    assert extract._generate(JPEG, "image/jpeg", "p", {}) == {"envelopes": []}
    assert len(calls) == n_models + 1
    assert len(no_sleep) == 1 and no_sleep[0] >= extract.RETRY_BASE_DELAY


def test_missing_model_is_not_retried(monkeypatch, no_sleep):
    calls = []

    class Models:
        def generate_content(self, model, **kw):
            calls.append(model)
            if model == "gone-model":
                raise _CodeErr("404 NOT_FOUND", 404)
            raise _CodeErr("503 UNAVAILABLE", 503)

    monkeypatch.setenv("GEMINI_MODEL", "gone-model")
    monkeypatch.setattr(extract, "RETRY_ROUNDS", 3)
    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    with pytest.raises(extract.ExtractionError, match="All Gemini models failed"):
        extract._generate(JPEG, "image/jpeg", "p", {})
    assert calls.count("gone-model") == 1
    assert calls.count(extract.DEFAULT_MODELS[0]) == 3
    assert len(no_sleep) == 2


def test_only_404s_give_up_without_sleeping(monkeypatch, no_sleep):
    class Models:
        def generate_content(self, model, **kw):
            raise _CodeErr("404 NOT_FOUND", 404)

    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    with pytest.raises(extract.ExtractionError):
        extract._generate(JPEG, "image/jpeg", "p", {})
    assert no_sleep == []


class _TimeoutErr(Exception):
    pass


def test_slow_model_times_out_and_next_model_answers(monkeypatch, no_sleep):
    calls = []

    class Models:
        def generate_content(self, model, **kw):
            calls.append(model)
            if len(calls) == 1:
                raise _TimeoutErr("Read timed out")
            return mock.Mock(text='{"envelopes": []}')

    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    assert extract._generate(JPEG, "image/jpeg", "p", {}) == {"envelopes": []}
    assert calls == extract.DEFAULT_MODELS[:2]
    assert no_sleep == []


def test_every_call_has_timeout_and_low_thinking(monkeypatch):
    configs = []

    class Models:
        def generate_content(self, model, contents, config):
            configs.append(config)
            return mock.Mock(text='{"envelopes": []}')

    monkeypatch.setattr(extract, "_use_thinking", True)
    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    extract._generate(JPEG, "image/jpeg", "p", {})
    cfg = configs[0]
    assert cfg.http_options.timeout == int(extract.CALL_TIMEOUT * 1000)
    assert extract.CALL_TIMEOUT >= 10  # Gemini rejects deadlines under 10 s
    assert str(cfg.thinking_config.thinking_level).upper().endswith("LOW")


def test_model_without_thinking_support_is_retried_without_it(monkeypatch):
    configs = []

    class Models:
        def generate_content(self, model, contents, config):
            configs.append(config)
            if config.thinking_config is not None:
                raise _CodeErr("400 INVALID_ARGUMENT thinking_level is not supported", 400)
            return mock.Mock(text='{"envelopes": []}')

    monkeypatch.setattr(extract, "_use_thinking", True)
    monkeypatch.setattr(extract, "_client", mock.Mock(models=Models()))
    assert extract._generate(JPEG, "image/jpeg", "p", {}) == {"envelopes": []}
    assert len(configs) == 2 and configs[1].thinking_config is None


def test_invite_prompt_builds_host_family_from_parents():
    p = extract.INVITE_PROMPT
    assert "D/O" in p and "S/O" in p
    assert "bride's father's surname" in p and "Naicker family" in p
