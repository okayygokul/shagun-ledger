"""POST /thanks -> thank-you messages for gifts, written by Gemini (Hari's thanks.py).

Body: everything thanks.py accepts, plus two shortcuts that look the giver up in the ledger:
    {"envelope": {...}, "couple": "Anjali & Vishnu", "host_family": "Nair family"}   one message
    {"envelopes": [...], "couple": ...}                                              {"messages": [...]}
    {"giftId": "2026-...#ab12cd34", "couple": ...}                                   one saved gift
    {"personId": "p_1a2b3c4d", "couple": ...}                                        their latest gift
Optional: "include_amount" (default false: the amount is never sent to Gemini), "language"
("ml"|"hi"|"en"), "sender", "fallback" (default true: if Gemini is busy a template message is
returned, with "source": "template", so the button always works).
"""

import json

import gemini_call
import thanks
from common import TABLE, family_id, read_body, respond

BUDGET = 22.0


def _gift_entry(gift):
    keys = ("name", "name_native", "place", "amount", "message", "script", "address_as")
    return {k: (int(gift[k]) if k == "amount" else gift[k]) for k in keys if gift.get(k) not in (None, "")}


def handler(event, context=None):
    budget = BUDGET
    if context is not None:
        budget = min(budget, context.get_remaining_time_in_millis() / 1000 - 4)
    gemini_call.install(budget)
    try:
        body = read_body(event)
        fam = family_id(event, body)
        if body.get("giftId") and not (body.get("envelope") or body.get("envelopes")):
            item = TABLE.get_item(Key={"familyId": fam, "giftId": str(body["giftId"])}).get("Item")
            if not item:
                return respond(404, {"error": "gift not found"})
            body["envelope"] = _gift_entry(item)
        elif body.get("personId") and not (body.get("envelope") or body.get("envelopes")):
            from households import _all
            person = _all(fam).get(body["personId"])
            if not person:
                return respond(404, {"error": f"no household {body['personId']}"})
            received = [g for g in person["gifts"] if g.get("direction", "received") == "received"] or person["gifts"]
            latest = max(received, key=lambda g: str(g.get("date") or g.get("createdAt") or ""))
            body["envelope"] = _gift_entry(latest)
        for key in ("giftId", "personId", "familyId"):
            body.pop(key, None)
    except (ValueError, json.JSONDecodeError) as err:
        return respond(400, {"error": str(err)})
    # thanks.py does the rest (validation, Gemini, template fallback, CORS headers).
    result = thanks.handler({"body": json.dumps(body, default=str)}, context)
    if result.get("statusCode") == 502:
        data = json.loads(result["body"])
        result = respond(502, {"error": "Could not write the message right now. Please try again.",
                               "code": "AI_FAILED", "retryable": True, "detail": data.get("error")})
    return result
