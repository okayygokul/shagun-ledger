"""GET /gifts  -> list a family's gifts (newest first)
POST /gifts -> save one gift (or a list of gifts) to the ledger
"""

import json

from boto3.dynamodb.conditions import Key

from common import TABLE, family_id, new_gift_id, now_iso, query_params, read_body, respond, to_dynamo

# Fields we keep for a gift. Anything else in the request is ignored.
GIFT_FIELDS = (
    "name", "name_native", "place", "amount", "amount_words", "message", "script",
    "confidence", "checks",            # from the AI reader
    "direction",                       # "received" (we got it) or "given" (we gave it)
    "occasion", "event", "date",       # e.g. "Anjali & Vishnu wedding", "2026-12-18"
    "photoKey", "notes",
    "personId",                        # which relative (see /households); set automatically if missing
)


def clean_gift(data):
    gift = {k: data[k] for k in GIFT_FIELDS if data.get(k) not in (None, "")}
    if not gift.get("name"):
        raise ValueError("'name' is required")
    try:
        gift["amount"] = int(gift.get("amount") or 0)
    except (TypeError, ValueError):
        raise ValueError("'amount' must be a number")
    if gift["amount"] < 0:
        raise ValueError("'amount' must not be negative")
    gift.setdefault("direction", "received")
    if gift["direction"] not in ("received", "given"):
        raise ValueError("'direction' must be 'received' or 'given'")
    gift["needsReview"] = bool((gift.get("checks") or {}).get("needs_review", False))
    return gift


def save_gift(fam, data, people=None):
    """Validate and store one gift. Returns the stored item. Also used by /scan.

    The gift is linked to a relative (personId) with match.py. The answer is returned under
    "match" (not stored): decision "ask" means "maybe the same as ...?" - the app can confirm
    with POST /households/merge.
    """
    from households import assign_people, find_person, new_person_id, summarise

    item = clean_gift(data)
    if people is None:
        people = assign_people(fam, list_gifts(fam))
    if item.get("personId"):
        result = {"decision": "given", "person_id": item["personId"]}
    else:
        pid, result = find_person(item, people)
        item["personId"] = pid or new_person_id()
    item["familyId"] = fam
    item["giftId"] = new_gift_id()
    item["createdAt"] = now_iso()
    TABLE.put_item(Item=to_dynamo(item))
    pid = item["personId"]
    people[pid] = summarise(pid, (people[pid]["gifts"] if pid in people else []) + [item])
    return {**item, "match": result}


def list_gifts(fam, limit=500):
    items, kwargs = [], {"KeyConditionExpression": Key("familyId").eq(fam), "ScanIndexForward": False}
    while True:
        page = TABLE.query(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page or len(items) >= limit:
            return items[:limit]
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def handler(event, context=None):
    method = event.get("httpMethod", "GET")
    try:
        if method == "GET":
            fam = family_id(event)
            gifts = list_gifts(fam)
            name = (query_params(event).get("name") or "").strip().lower()
            if name:  # simple search: ?name=ramesh
                gifts = [g for g in gifts if name in (g.get("name") or "").lower()]
            total = sum(int(g.get("amount", 0)) for g in gifts if g.get("direction") == "received")
            return respond(200, {"familyId": fam, "count": len(gifts), "totalReceived": total, "gifts": gifts})

        if method == "POST":
            body = read_body(event)
            fam = family_id(event, body)
            # Accept {"gift": {...}}, {"gifts": [...]} or the gift fields directly.
            batch = body.get("gifts")
            if batch is None:
                batch = [body.get("gift") or body]
            if not isinstance(batch, list) or not batch:
                raise ValueError("'gifts' must be a non-empty list")
            from households import assign_people
            people = assign_people(fam, list_gifts(fam))  # load the ledger once for the batch
            saved = [save_gift(fam, g, people) for g in batch]
            return respond(201, {"saved": saved} if len(saved) > 1 or "gifts" in body else saved[0])

        return respond(405, {"error": f"method {method} not allowed"})
    except (ValueError, json.JSONDecodeError) as err:
        return respond(400, {"error": str(err)})
    except Exception as err:  # unexpected: log it and return a clean 500
        print("ERROR", repr(err))
        return respond(500, {"error": "server error"})
