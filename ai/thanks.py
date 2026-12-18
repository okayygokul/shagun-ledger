"""Shagun Ledger: short, warm thank-you messages to relatives for their wedding gift.

Gemini writes each message in the giver's own language and script (Malayalam, Hindi or English),
addresses them the way the family does ("Rameshettan", "Sharma ji"), and keeps it WhatsApp-length.
Every message also comes with an English version so the whole family can read it.

Privacy: by default the gift AMOUNT IS NOT SENT TO GEMINI AT ALL, so it cannot appear in the text.
Pass include_amount=True to mention it.

Public API
    thank(entry, couple, host_family=None, ...)        -> {"text", "text_en", "language", "to", "source"}
    thank_all(entries, couple, host_family=None, ...)  -> [same, one per entry, same order]
    handler(event, context)                             -> AWS Lambda / API Gateway entry point

`entry` is one envelope from extract.py ({"name", "name_native", "script", "amount", "message", ...}),
optionally with "address_as" (what the family calls them, e.g. "Rameshettan").

If Gemini is unavailable (no key, quota), a built-in template message is returned instead and
"source" says "template", so the demo never breaks. Pass fallback=False to raise instead.

CLI
    python thanks.py envelopes.json "Anjali & Vishnu" "Nair family" [--amount] [--lang en]
"""

from __future__ import annotations

import base64
import json
import logging
import re
import sys

from extract import ExtractionError, _get_client, _models, _parse_json

logger = logging.getLogger(__name__)

LANGUAGES = ("ml", "hi", "en")
BATCH_SIZE = 10          # givers per Gemini call (free tier has low requests-per-minute)
MAX_CHARS = 600          # anything longer is not a WhatsApp message; use the template
_SCRIPT_RE = {"ml": re.compile(r"[\u0D00-\u0D7F]"), "hi": re.compile(r"[\u0900-\u097F]")}

PROMPT = """You write short, warm thank-you messages that a newly married Indian couple sends
on WhatsApp to relatives and friends who gave a wedding gift (moi / shagun / panapayattu).

Wedding couple (the senders): {couple}
Host family: {host_family}
Sign off as: {sign}

Rules for every message:
- Write "text" in the giver's language: "ml" = Malayalam in Malayalam script, "hi" = Hindi in
  Devanagari, "en" = English. Also write "text_en", a natural English version of the same message.
- Address the giver by "address_as" exactly the way it is given. If it contains a kinship word or
  honorific (Rameshettan, Chechi, Uncle, Sharma ji, Bhaiya) use it naturally. Never invent a
  relationship that is not given. In Malayalam/Hindi text, write the name in that script.
- 2 to 3 short sentences, under 50 words, then the sign-off. Warm, personal, respectful to elders.
  At most one emoji. No hashtags.
- Thank them for their blessings, for being part of the day, and for their gift.
- If "amount" is given, you may mention it once, gracefully. If it is not given, NEVER mention or
  guess any amount or number, and do not describe the gift as big or small.
- If "their_message" is given, you may warmly acknowledge their wishes.
- Vary the wording between givers so the messages do not look copy-pasted.

Return JSON {{"messages": [{{"id": <same id>, "text": "...", "text_en": "..."}}]}}, one per giver.

Givers:
{givers}"""

SCHEMA = {
    "type": "object",
    "properties": {
        "messages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "text": {"type": "string"},
                    "text_en": {"type": "string"},
                },
                "required": ["id", "text", "text_en"],
            },
        }
    },
    "required": ["messages"],
}

# Offline templates (used when Gemini is unavailable or returns something unusable).
_TEMPLATES = {
    "en": ("Dear {to}, thank you so much for your blessings and {gift} at our wedding. "
           "Having your love with us made the day special. With love, {sign}"),
    "ml": ("പ്രിയപ്പെട്ട {to}, ഞങ്ങളുടെ വിവാഹത്തിന് നൽകിയ അനുഗ്രഹത്തിനും {gift} "
           "ഹൃദയം നിറഞ്ഞ നന്ദി. സ്നേഹത്തോടെ, {sign}"),
    "hi": ("प्रिय {to}, हमारी शादी में आपके आशीर्वाद और {gift} के लिए दिल से धन्यवाद। "
           "आपके प्यार ने हमारा दिन खास बना दिया। सप्रेम, {sign}"),
}
_GIFT = {
    "en": ("the lovely gift", "your generous gift of ₹{amount}"),
    "ml": ("സ്നേഹസമ്മാനത്തിനും", "₹{amount} സ്നേഹസമ്മാനത്തിനും"),
    "hi": ("प्यार भरे उपहार", "₹{amount} के प्यार भरे उपहार"),
}


# --------------------------------------------------------------------------- helpers

def _clean(value) -> str | None:
    if value is None:
        return None
    s = re.sub(r"\s+", " ", str(value)).strip()
    return s or None


def _amount(entry: dict) -> int | None:
    value = entry.get("amount")
    if isinstance(value, bool) or value is None:
        return None
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def address_as(entry: dict, language: str) -> str:
    """The name to greet the giver with: "address_as" if the family set one, else the name as
    written on the envelope (which keeps kin words like "Rameshettan"). For Malayalam/Hindi the
    native-script spelling is preferred when it is there."""
    explicit = _clean(entry.get("address_as"))
    if explicit:
        return explicit
    native = _clean(entry.get("name_native"))
    if language in _SCRIPT_RE and native and _SCRIPT_RE[language].search(native):
        return native
    return _clean(entry.get("name")) or native or {"ml": "ബന്ധു", "hi": "आप", "en": "dear one"}[language]


def pick_language(entry: dict, language: str | None = None) -> str:
    lang = (language or entry.get("script") or "en").lower()
    return lang if lang in LANGUAGES else "en"


def _sign(couple: str, sender: str | None) -> str:
    return _clean(sender) or _clean(couple) or "the family"


def template_message(entry: dict, couple: str, include_amount: bool = False,
                     language: str | None = None, sender: str | None = None) -> dict:
    """Deterministic message without Gemini."""
    lang = pick_language(entry, language)
    amount = _amount(entry) if include_amount else None
    sign = _sign(couple, sender)

    def render(lg, to):
        plain, with_amount = _GIFT[lg]
        gift = with_amount.format(amount=f"{amount:,}") if amount else plain
        return _TEMPLATES[lg].format(to=to, gift=gift, sign=sign)

    to = address_as(entry, lang)
    text_en = render("en", address_as(entry, "en"))
    return {"text": render(lang, to) if lang != "en" else text_en, "text_en": text_en,
            "language": lang, "to": to, "source": "template"}


def _usable(msg: dict, lang: str, amount: int | None, include_amount: bool) -> bool:
    text, text_en = msg.get("text"), msg.get("text_en")
    if not isinstance(text, str) or not isinstance(text_en, str) or not text.strip() or not text_en.strip():
        return False
    if len(text) > MAX_CHARS or len(text_en) > MAX_CHARS:
        return False
    if lang in _SCRIPT_RE and not _SCRIPT_RE[lang].search(text):
        return False  # asked for Malayalam/Hindi, got something else
    if not include_amount and amount:
        # Privacy guard. Gemini never sees the amount, but check anyway.
        digits = str(amount)
        for t in (text, text_en):
            if digits in re.sub(r"[,\s]", "", t):
                return False
    return True


# --------------------------------------------------------------------------- Gemini

def _generate_text(prompt: str, schema: dict, temperature: float = 0.8) -> dict:
    """Text-only Gemini call returning JSON, with the same model fallback as extract.py."""
    from google.genai import types

    client = _get_client()
    config = types.GenerateContentConfig(
        temperature=temperature,
        response_mime_type="application/json",
        response_json_schema=schema,
    )
    last_err = None
    for model in _models():
        try:
            resp = client.models.generate_content(model=model, contents=[prompt], config=config)
            return _parse_json(resp.text or "")
        except ExtractionError:
            raise
        except Exception as err:  # SDK raises several error classes; try next model
            if getattr(err, "code", None) in (401, 403) or "API_KEY_INVALID" in str(err):
                raise ExtractionError("Gemini rejected the API key (check GEMINI_API_KEY)") from err
            logger.warning("Gemini model %s failed: %s", model, err)
            last_err = err
    raise ExtractionError(f"All Gemini models failed: {last_err}")


def _giver_payload(i: int, entry: dict, lang: str, include_amount: bool) -> dict:
    giver = {"id": i, "address_as": address_as(entry, lang), "language": lang}
    if lang != "en":
        giver["address_as_english"] = address_as(entry, "en")
    place = _clean(entry.get("place"))
    if place:
        giver["place"] = place
    note = _clean(entry.get("message"))
    if note:
        giver["their_message"] = note
    amount = _amount(entry)
    if include_amount and amount:
        giver["amount"] = f"₹{amount:,}"
    return giver


def thank_all(entries: list, couple: str, host_family: str | None = None, include_amount: bool = False,
              language: str | None = None, sender: str | None = None, fallback: bool = True) -> list:
    """One thank-you message per envelope entry, in the same order.

    language: force one language for all ("ml" / "hi" / "en"); default is each giver's script.
    sender:   sign-off name; default is the couple.
    fallback: on Gemini failure, return template messages (source "template") instead of raising.
    """
    if not isinstance(entries, list):
        raise ValueError("entries must be a list")
    if not _clean(couple):
        raise ValueError("couple is required (e.g. 'Anjali & Vishnu')")
    entries = [e if isinstance(e, dict) else {"name": str(e)} for e in entries]
    langs = [pick_language(e, language) for e in entries]
    results: list = [None] * len(entries)

    for start in range(0, len(entries), BATCH_SIZE):
        idx = list(range(start, min(start + BATCH_SIZE, len(entries))))
        givers = [_giver_payload(i, entries[i], langs[i], include_amount) for i in idx]
        prompt = PROMPT.format(couple=_clean(couple), host_family=_clean(host_family) or "not given",
                               sign=_sign(couple, sender),
                               givers=json.dumps(givers, ensure_ascii=False, indent=1))
        try:
            raw = _generate_text(prompt, SCHEMA)
            by_id = {m.get("id"): m for m in raw.get("messages", []) if isinstance(m, dict)}
        except ExtractionError:
            if not fallback:
                raise
            logger.warning("Gemini unavailable; using template thank-you messages")
            by_id = {}
        for i in idx:
            msg = by_id.get(i)
            if msg and _usable(msg, langs[i], _amount(entries[i]), include_amount):
                text_en = msg["text_en"].strip()
                text = text_en if langs[i] == "en" else msg["text"].strip()
                results[i] = {"text": text, "text_en": text_en, "language": langs[i],
                              "to": address_as(entries[i], langs[i]), "source": "gemini"}
            elif fallback:
                results[i] = template_message(entries[i], couple, include_amount, language, sender)
            else:
                raise ExtractionError(f"Gemini returned no usable message for entry {i}")
    return results


def thank(entry, couple: str, host_family: str | None = None, include_amount: bool = False,
          language: str | None = None, sender: str | None = None, fallback: bool = True) -> dict:
    """Thank-you message for one envelope entry (dict, or just a name string)."""
    return thank_all([entry], couple, host_family, include_amount, language, sender, fallback)[0]


# --------------------------------------------------------------------------- Lambda

_CORS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
}


def _response(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": _CORS, "body": json.dumps(body, ensure_ascii=False)}


def _bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def handler(event, context=None):
    """Lambda entry point.

    Body (API Gateway proxy) or direct-invoke event:
        {"envelope": {...}, "couple": "Anjali & Vishnu", "host_family": "Nair family",
         "include_amount": false, "language": null, "sender": null}          -> one message
     or {"envelopes": [...], "couple": ..., ...}                             -> {"messages": [...]}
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
        if not isinstance(payload, dict):
            return _response(400, {"error": "body must be a JSON object"})
        language = payload.get("language")
        if language is not None and language not in LANGUAGES:
            return _response(400, {"error": "language must be 'ml', 'hi' or 'en'"})
        opts = dict(couple=payload.get("couple"), host_family=payload.get("host_family"),
                    include_amount=_bool(payload.get("include_amount", False)), language=language,
                    sender=payload.get("sender"), fallback=_bool(payload.get("fallback", True)))
        if "envelopes" in payload:
            if not isinstance(payload["envelopes"], list):
                return _response(400, {"error": "'envelopes' must be a list"})
            return _response(200, {"messages": thank_all(payload["envelopes"], **opts)})
        entry = payload.get("envelope") or payload.get("entry") or payload.get("name")
        if not entry:
            return _response(400, {"error": "missing 'envelope' (or 'envelopes')"})
        return _response(200, thank(entry, **opts))
    except (ValueError, TypeError, json.JSONDecodeError) as err:
        return _response(400, {"error": f"bad request: {err}"})
    except ExtractionError as err:
        logger.error("thank-you generation failed: %s", err)
        return _response(502, {"error": str(err)})


# --------------------------------------------------------------------------- CLI

def main(argv=None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Write thank-you messages for wedding gifts.")
    parser.add_argument("envelopes", help="JSON file: extract.py output or a list of envelopes")
    parser.add_argument("couple", help='e.g. "Anjali & Vishnu"')
    parser.add_argument("host_family", nargs="?", default=None)
    parser.add_argument("--amount", action="store_true", help="mention the gift amount")
    parser.add_argument("--lang", choices=LANGUAGES, help="write all messages in this language")
    args = parser.parse_args(argv)

    with open(args.envelopes, encoding="utf-8") as fh:
        data = json.load(fh)
    entries = data.get("envelopes", []) if isinstance(data, dict) else data
    try:
        result = thank_all(entries, args.couple, args.host_family, args.amount, args.lang)
    except (ExtractionError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    print(json.dumps({"messages": result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
