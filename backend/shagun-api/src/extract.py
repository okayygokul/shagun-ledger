"""Shagun Ledger: read handwritten gift envelopes and wedding invites with Gemini.

Public API
    extract_envelopes(image_bytes, mime_type=None) -> {"envelopes": [...]}
    extract_invite(image_bytes, mime_type=None)    -> {"couple", "host_family", "date", "venue", ...}
    handler(event, context)                        -> AWS Lambda / API Gateway entry point

CLI
    python extract.py envelope.jpg            # read envelopes
    python extract.py invite.jpg --invite     # read a wedding invite

The Gemini API key is read from the GEMINI_API_KEY environment variable. It is never
hard-coded. The model can be changed with GEMINI_MODEL.
"""

from __future__ import annotations

import base64
import binascii
import json
import logging
import os
import re
import random
import sys
import time
from datetime import date, datetime

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- config

# Tried in order. 3.5-flash-lite is usually the least busy on the free tier.
DEFAULT_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash"]
# HTTP codes that mean "busy / try again": retried with backoff after every model has had a go.
RETRY_CODES = {408, 429, 500, 502, 503, 504}
RETRY_ROUNDS = int(os.environ.get("GEMINI_RETRY_ROUNDS", "3"))  # passes over the model list
RETRY_BASE_DELAY = float(os.environ.get("GEMINI_RETRY_DELAY", "2"))  # seconds, doubles each round
# Hard limit for one request. Without it a stuck model could hang for 10 minutes.
# Gemini refuses deadlines under 10 s. A normal read takes 3-8 s with low thinking.
CALL_TIMEOUT = max(10.5, float(os.environ.get("GEMINI_CALL_TIMEOUT", "30")))
# Reading a card needs little reasoning; LOW thinking makes Gemini 3.x much faster.
THINKING_LEVEL = os.environ.get("GEMINI_THINKING", "LOW")
_use_thinking = bool(THINKING_LEVEL)
LOW_CONFIDENCE = 0.7
MAX_IMAGE_BYTES = 7 * 1024 * 1024  # keep well under Gemini's inline 20 MB limit

ENVELOPE_PROMPT = """You are reading photos of handwritten Indian wedding gift envelopes
(called moi / shagun / panapayattu). Writing may be in Malayalam, Hindi (Devanagari) or English,
often mixed. The photo may show one envelope, several envelopes, or a notebook page listing many gifts.
Return ONE entry per gift giver.

For each entry:
- name: the giver's name in English (Latin) letters, transliterated if written in another script.
  Keep honorifics and kinship words as written (e.g. "Rameshettan", "Sharma ji").
- name_native: the name exactly as written in its original script, or null if written in English.
- place: town/house name written with the name, in English letters, or null.
- amount: the rupee amount written in DIGITS, as an integer (convert Malayalam or Devanagari numerals).
  null if no digits are written.
- amount_words: the amount if it is also written in WORDS, translated to plain English number words
  (e.g. "two thousand one"). null if no words are written. Do not invent words from the digits.
- message: any blessing or message, translated to English, or null.
- script: main script of the writing: "ml" (Malayalam), "hi" (Devanagari/Hindi) or "en" (English).
- confidence: your confidence from 0 to 1 for name, place and amount separately.
  Use low values (below 0.7) when the handwriting is unclear. Never guess silently.

If the image contains no gift envelope or gift entry, return {"envelopes": []}."""

INVITE_PROMPT = """You are reading an Indian wedding invitation card (may be Malayalam, Hindi or English).
Extract:
- couple: the bride and groom's first names as "Bride & Groom" in English letters.
- host_family: the family inviting guests (e.g. "Nair family"), in English letters. If the card
  names no family but lists parents ("D/O Sri. K. Vinayagam Naicker", "S/O Mr. Ramesh Nair",
  "son of ..."), use the bride's father's surname + " family" (e.g. "Naicker family"). If the
  bride's parents are not given, use the groom's father's surname. If no surname is clear, use
  the father's full name + " family". Only use null when no family or parent is named at all.
- date: the wedding (muhurtham) date as YYYY-MM-DD. If the year is missing, use the next
  occurrence after today. null if no date.
- venue: the venue name and town, in English letters.
- confidence: your confidence from 0 to 1 for each of couple, host_family, date and venue.
Use null for anything not on the card."""

_CONF3 = {
    "type": "object",
    "properties": {k: {"type": "number"} for k in ("name", "place", "amount")},
    "required": ["name", "place", "amount"],
}

ENVELOPE_SCHEMA = {
    "type": "object",
    "properties": {
        "envelopes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": ["string", "null"]},
                    "name_native": {"type": ["string", "null"]},
                    "place": {"type": ["string", "null"]},
                    "amount": {"type": ["integer", "null"]},
                    "amount_words": {"type": ["string", "null"]},
                    "message": {"type": ["string", "null"]},
                    "script": {"type": "string", "enum": ["ml", "hi", "en"]},
                    "confidence": _CONF3,
                },
                "required": ["name", "amount", "script", "confidence"],
            },
        }
    },
    "required": ["envelopes"],
}

INVITE_SCHEMA = {
    "type": "object",
    "properties": {
        "couple": {"type": ["string", "null"]},
        "host_family": {"type": ["string", "null"]},
        "date": {"type": ["string", "null"]},
        "venue": {"type": ["string", "null"]},
        "confidence": {
            "type": "object",
            "properties": {k: {"type": "number"} for k in ("couple", "host_family", "date", "venue")},
        },
    },
    "required": ["couple", "host_family", "date", "venue"],
}


class ExtractionError(Exception):
    """Gemini could not be reached or returned something unusable."""


# --------------------------------------------------------------------------- Gemini call

_client = None


def _get_client():
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ExtractionError("GEMINI_API_KEY is not set")
        from google import genai  # imported lazily so tests and cold starts stay light

        _client = genai.Client(api_key=api_key)
    return _client


def _models():
    env = os.environ.get("GEMINI_MODEL")
    return [env] + [m for m in DEFAULT_MODELS if m != env] if env else list(DEFAULT_MODELS)


def _err_code(err) -> int | None:
    code = getattr(err, "code", None) or getattr(err, "status_code", None)
    try:
        return int(code)
    except (TypeError, ValueError):
        return None


def _is_timeout(err) -> bool:
    return "timeout" in type(err).__name__.lower() or "timed out" in str(err).lower()


def _config(schema: dict, temperature: float):
    from google.genai import types

    kwargs = dict(
        temperature=temperature,
        response_mime_type="application/json",
        response_json_schema=schema,
        http_options=types.HttpOptions(timeout=int(CALL_TIMEOUT * 1000)),
    )
    if _use_thinking:
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=THINKING_LEVEL)
    return types.GenerateContentConfig(**kwargs)


def call_gemini(contents, schema: dict, temperature: float = 0) -> dict:
    """Run one generate_content request with model fallback, timeouts and backoff retries.

    Every request has a CALL_TIMEOUT limit and low "thinking". Each round tries every model
    once. A slow (timed-out) or busy (503 / 429 / 5xx) model counts as busy. A retired model
    (404) is dropped for the rest of the call. If every model was busy, the next round starts
    after a backoff of RETRY_BASE_DELAY, doubling each round, with a little jitter. A bad key
    fails at once. Shared by extract.py and thanks.py.
    """
    global _use_thinking
    client = _get_client()
    models = _models()
    last_err = None
    for rnd in range(max(1, RETRY_ROUNDS)):
        if rnd:
            delay = RETRY_BASE_DELAY * (2 ** (rnd - 1)) * (1 + random.random() * 0.25)
            logger.warning("All Gemini models busy, retrying in %.1fs (round %d)", delay, rnd + 1)
            time.sleep(delay)
        retryable = False
        i = 0
        while i < len(models):
            model = models[i]
            try:
                resp = client.models.generate_content(
                    model=model, contents=contents, config=_config(schema, temperature))
                return _parse_json(resp.text or "")
            except ExtractionError:
                raise
            except Exception as err:  # SDK raises several error classes
                code, msg = _err_code(err), str(err)
                if code in (401, 403) or "API_KEY_INVALID" in msg:
                    raise ExtractionError("Gemini rejected the API key (check GEMINI_API_KEY)") from err
                if code == 400 and "think" in msg.lower() and _use_thinking:
                    _use_thinking = False  # model doesn't take thinking_level: same model again
                    continue
                logger.warning("Gemini model %s failed: %s", model,
                               "timed out" if _is_timeout(err) else msg[:300])
                last_err = err
                if _is_timeout(err) or code in RETRY_CODES or code is None:
                    retryable = True
                    i += 1
                else:
                    models.pop(i)  # 404 / 400: no point asking this model again
        if not retryable or not models:
            break
    raise ExtractionError(f"All Gemini models failed: {last_err}")


def _generate(image_bytes: bytes, mime_type: str, prompt: str, schema: dict) -> dict:
    """Send one image + prompt to Gemini and return the parsed JSON."""
    from google.genai import types

    contents = [types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt]
    return call_gemini(contents, schema, temperature=0)


def _parse_json(text: str) -> dict:
    text = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fence:
        text = fence.group(1)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        raise ExtractionError(f"Gemini returned invalid JSON: {text[:200]}") from err
    if not isinstance(data, dict):
        raise ExtractionError("Gemini returned JSON that is not an object")
    return data


# --------------------------------------------------------------------------- helpers

def detect_mime(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1", b"ftyphevc"):
        return "image/heic"
    if data[:4] == b"%PDF":
        return "application/pdf"
    return "image/jpeg"


_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate("൦൧൨൩൪൫൬൭൮൯")}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")})


def parse_amount(value) -> int | None:
    """Turn 2001, "2,001", "₹ 2001/-", "൨൦൦൧" or "२००१" into an int."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value) if value >= 0 else None
    s = str(value).translate(_DIGIT_MAP)
    s = re.sub(r"/-\s*$", "", s.strip())
    s = re.sub(r"(?<=\d)[,\s](?=\d)", "", s)
    m = re.search(r"\d+(?:\.\d+)?", s)
    return int(float(m.group())) if m else None


_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "a": 1,
}
_SCALES = {"thousand": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
           "lacs": 100_000, "crore": 10_000_000, "crores": 10_000_000, "million": 1_000_000}
_FILLER = {"and", "rupees", "rupee", "rs", "only", "inr", "/-", "₹"}


def words_to_number(text: str | None) -> int | None:
    """English number words to int: "two thousand one" -> 2001, "eleven hundred one" -> 1101,
    "one lakh one" -> 100001. Returns None if the text is not a number."""
    if not text:
        return None
    tokens = re.findall(r"[a-z]+|\d+", text.lower().replace("-", " "))
    total, current, seen = 0, 0, False
    for tok in tokens:
        if tok in _FILLER:
            continue
        if tok.isdigit():
            current += int(tok)
        elif tok in _UNITS:
            current += _UNITS[tok]
        elif tok == "hundred":
            current = (current or 1) * 100
        elif tok in _SCALES:
            total += (current or 1) * _SCALES[tok]
            current = 0
        else:
            return None
        seen = True
    return total + current if seen else None


def _conf(value) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _clean_str(value):
    if value is None:
        return None
    s = str(value).strip()
    return s or None


# --------------------------------------------------------------------------- envelopes

def check_envelope(env: dict) -> dict:
    """Run the amount and confidence checks. Returns the "checks" block."""
    issues = []
    amount = env.get("amount")
    words_value = words_to_number(env.get("amount_words"))

    if env.get("amount_words") and words_value is None:
        words_match = None
        issues.append("amount_words could not be read as a number")
    elif amount is not None and words_value is not None:
        words_match = amount == words_value
        if not words_match:
            issues.append(f"digits say {amount} but words say {words_value}")
    else:
        words_match = None

    if amount is None:
        if words_value is not None:
            issues.append("amount taken from words; no digits found")
        else:
            issues.append("no amount found")
    elif amount == 0:
        issues.append("amount is zero")
    elif amount > 1_000_000:
        issues.append("amount is unusually large")

    low = sorted(k for k, v in env.get("confidence", {}).items() if v < LOW_CONFIDENCE)
    if low:
        issues.append("low confidence: " + ", ".join(low))
    if not env.get("name"):
        issues.append("no name found")

    return {
        "amount_words_match": words_match,
        "low_confidence": low,
        "needs_review": bool(issues),
        "issues": issues,
    }


def normalize_envelope(raw: dict) -> dict:
    conf = raw.get("confidence") or {}
    script = raw.get("script") if raw.get("script") in ("ml", "hi", "en") else "en"
    env = {
        "name": _clean_str(raw.get("name")),
        "name_native": _clean_str(raw.get("name_native")),
        "place": _clean_str(raw.get("place")),
        "amount": parse_amount(raw.get("amount")),
        "amount_words": _clean_str(raw.get("amount_words")),
        "message": _clean_str(raw.get("message")),
        "script": script,
        "confidence": {k: _conf(conf.get(k)) for k in ("name", "place", "amount")},
    }
    words_value = words_to_number(env["amount_words"])
    if env["amount"] is None and words_value is not None:
        # No digits on the envelope: use the words, but mark the amount as uncertain.
        env["confidence"]["amount"] = min(env["confidence"]["amount"], 0.6)
        env["checks"] = check_envelope(env)
        env["amount"] = words_value
    else:
        env["checks"] = check_envelope(env)
    return env


def extract_envelopes(image_bytes: bytes, mime_type: str | None = None) -> dict:
    """Read every gift envelope / ledger entry in one photo."""
    _check_image(image_bytes)
    raw = _generate(image_bytes, mime_type or detect_mime(image_bytes), ENVELOPE_PROMPT, ENVELOPE_SCHEMA)
    items = raw.get("envelopes")
    if items is None and "name" in raw:  # model returned a single envelope object
        items = [raw]
    if not isinstance(items, list):
        raise ExtractionError("Gemini response has no envelopes list")
    return {"envelopes": [normalize_envelope(e) for e in items if isinstance(e, dict)]}


# --------------------------------------------------------------------------- invites

_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d %B %Y", "%d %b %Y",
                 "%B %d, %Y", "%B %d %Y", "%b %d, %Y")


def normalize_date(value) -> str | None:
    s = _clean_str(value)
    if not s:
        return None
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s.translate(_DIGIT_MAP)).replace(",", ", ").strip()
    s = re.sub(r"\s+", " ", s)
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def extract_invite(image_bytes: bytes, mime_type: str | None = None) -> dict:
    """Read a wedding invitation card."""
    _check_image(image_bytes)
    raw = _generate(image_bytes, mime_type or detect_mime(image_bytes), INVITE_PROMPT, INVITE_SCHEMA)
    conf = raw.get("confidence") or {}
    invite = {
        "couple": _clean_str(raw.get("couple")),
        "host_family": _clean_str(raw.get("host_family")),
        "date": normalize_date(raw.get("date")),
        "venue": _clean_str(raw.get("venue")),
        "confidence": {k: _conf(conf.get(k, 1.0 if raw.get(k) else 0.0))
                       for k in ("couple", "host_family", "date", "venue")},
    }
    issues = [f"no {k} found" for k in ("couple", "host_family", "date", "venue") if not invite[k]]
    if raw.get("date") and not invite["date"]:
        issues.append(f"could not read date {raw.get('date')!r}")
    elif invite["date"] and date.fromisoformat(invite["date"]) < date.today():
        issues.append("date is in the past")
    low = sorted(k for k, v in invite["confidence"].items() if v < LOW_CONFIDENCE)
    if low:
        issues.append("low confidence: " + ", ".join(low))
    invite["checks"] = {"low_confidence": low, "needs_review": bool(issues), "issues": issues}
    return invite


def _check_image(image_bytes: bytes):
    if not image_bytes:
        raise ValueError("empty image")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ValueError(f"image is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB; resize it first")


# --------------------------------------------------------------------------- Lambda

_CORS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
}


def _response(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": _CORS, "body": json.dumps(body, ensure_ascii=False)}


def handler(event, context=None):
    """Lambda entry point.

    Accepts either an API Gateway proxy event whose JSON body is
        {"image": "<base64>", "kind": "envelope" | "invite", "mime_type": "image/jpeg"}
    or a direct invocation with the same keys at the top level.
    "image" may also be a data URL ("data:image/jpeg;base64,...").
    """
    event = event or {}
    if (event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method")) == "OPTIONS":
        return _response(200, {})
    try:
        if "body" in event:
            body = event.get("body") or "{}"
            if event.get("isBase64Encoded"):
                body = base64.b64decode(body).decode("utf-8")
            payload = json.loads(body) if isinstance(body, str) else body
        else:
            payload = event
        image_b64 = payload.get("image") or payload.get("image_base64")
        if not image_b64:
            return _response(400, {"error": "missing 'image' (base64)"})
        mime_type = payload.get("mime_type")
        if image_b64.startswith("data:"):
            header, _, image_b64 = image_b64.partition(",")
            mime_type = mime_type or header[5:].split(";")[0]
        image_bytes = base64.b64decode(image_b64, validate=False)
        kind = (payload.get("kind") or "envelope").lower()
        if kind == "invite":
            result = extract_invite(image_bytes, mime_type)
        elif kind == "envelope":
            result = extract_envelopes(image_bytes, mime_type)
        else:
            return _response(400, {"error": "kind must be 'envelope' or 'invite'"})
        return _response(200, result)
    except (ValueError, binascii.Error, json.JSONDecodeError) as err:
        return _response(400, {"error": f"bad request: {err}"})
    except ExtractionError as err:
        logger.error("extraction failed: %s", err)
        return _response(502, {"error": str(err)})


# --------------------------------------------------------------------------- CLI

def main(argv=None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Read a gift envelope or wedding invite photo.")
    parser.add_argument("image", help="path to a photo (jpg/png/webp/heic)")
    parser.add_argument("--invite", action="store_true", help="read a wedding invite instead")
    args = parser.parse_args(argv)

    with open(args.image, "rb") as fh:
        data = fh.read()
    try:
        result = extract_invite(data) if args.invite else extract_envelopes(data)
    except (ExtractionError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
