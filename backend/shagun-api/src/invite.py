"""POST /invite -> read a wedding card and suggest what to give.

Body (one of):
    {"key": "uploads/..."}                       photo uploaded with /upload-url
    {"image": "data:image/jpeg;base64,..."}      photo as base64
    {"invite": {"host_family": "...", ...}}      card already read (skips the AI)
Optional:
    {"personId": "p_..."}                        the user picked the household themselves

Returns:
    {"invite": {couple, host_family, date, venue, confidence, checks},
     "match": {"decision": "match"|"ask"|"new", "score", "question", "personId"},
     "household": {... same as GET /households/{id} without gifts ...} or null,
     "suggestion": {"amount": 1501, "explain": "...", ...} or null,
     "candidates": [{"personId", "name", "place", "score", "suggestion"}]   up to 3, for "ask"}
"""

import binascii
import json

import extract
import gemini_call
import match as rishta
from common import family_id, read_body, respond
from households import _all, ledger_people, public
from scan import GEMINI_BUDGET, load_image


def read_invite(body, fam=None):
    if isinstance(body.get("invite"), dict):
        return body["invite"]
    image, mime = load_image(body, fam)
    if mime and not mime.startswith(("image/", "application/pdf")):
        mime = None
    return extract.extract_invite(image, mime)


def handler(event, context=None):
    budget = GEMINI_BUDGET
    if context is not None:
        budget = min(budget, context.get_remaining_time_in_millis() / 1000 - 4)
    gemini_call.install(budget)
    try:
        body = read_body(event)
        fam = family_id(event, body)
        invite = read_invite(body, fam)
        people = _all(fam)

        chosen, result = body.get("personId"), None
        if chosen:
            if chosen not in people:
                return respond(404, {"error": f"no household {chosen}"})
            result = {"decision": "given", "score": 100, "person_id": chosen, "question": None}
        elif people and (invite.get("host_family") or invite.get("couple")):
            entry = {"name": invite.get("host_family") or invite.get("couple"), "place": invite.get("venue")}
            result = rishta.match(entry, ledger_people(people))
            # "Sharma family" / "Nair family": a surname alone fits many households, so never
            # pick one automatically; show the candidates instead.
            parsed = result.get("parsed") or {}
            if (result["decision"] == "match" and len(parsed.get("tokens", [])) == 1
                    and not parsed.get("initials") and parsed["tokens"][0] in rishta.FAMILY_SURNAMES):
                result["decision"] = "ask"
                who = parsed["tokens"][0].title()
                result["question"] = f"Which {who} family is this?"
                result["reason"] = (result.get("reason") or "") + "; only a family surname on the card"
        else:
            result = {"decision": "new", "score": 0, "person_id": None, "question": None, "alternatives": []}

        pid = result.get("person_id") if result["decision"] in ("match", "given", "ask") else None
        household = public(people[pid]) if pid in people else None
        candidates = []
        for alt in result.get("alternatives", [])[:3]:
            p = people.get(alt["person_id"])
            if p:
                candidates.append({"personId": p["personId"], "name": p["name"], "place": p["place"],
                                   "score": alt["score"], "suggestion": public(p)["suggestion"]})
        return respond(200, {
            "invite": invite,
            "match": {"decision": result["decision"], "score": result.get("score"),
                      "question": result.get("question"), "personId": pid,
                      "reason": result.get("reason")},
            "household": household,
            "suggestion": household["suggestion"] if household else None,
            "candidates": candidates,
        })
    except (ValueError, binascii.Error, json.JSONDecodeError) as err:
        return respond(400, {"error": str(err)})
    except gemini_call.GeminiBusy as err:
        print("GEMINI BUSY", err)
        return respond(503, {"error": "The AI reader is busy right now. Please try again in a few seconds.",
                             "code": "AI_BUSY", "retryable": True, "detail": str(err)})
    except extract.ExtractionError as err:
        print("GEMINI ERROR", err)
        return respond(502, {"error": "The AI could not read this card. Please try again.",
                             "code": "AI_FAILED", "retryable": "API key" not in str(err), "detail": str(err)})
    except Exception as err:
        print("ERROR", repr(err))
        return respond(500, {"error": "server error"})
