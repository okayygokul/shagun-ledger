"""Households: group a family's gifts by relative, even when the name is spelt differently.

Every gift gets a "personId". Gifts with the same personId are one relative ("household").
New gifts are matched with Hari's match.py (RishtaResolve): "Rameshettan, Kollam",
"R. Kumar" and "Ramesh Kumar (Kollam)" end up under one personId.

GET  /households               -> every relative, with totals and a suggested return gift
GET  /households/{id}          -> one relative's full gift history (both directions) + suggestion
POST /households/merge         -> {"keep": "p_...", "merge": "p_..."}: "these are the same person"
POST /households/split         -> {"giftId": "..."}: move one gift out into a new person
"""

import json
import uuid
from collections import Counter

import match as rishta
from common import TABLE, family_id, read_body, respond
from suggest import suggest


def new_person_id():
    return "p_" + uuid.uuid4().hex[:8]


# ---------------------------------------------------------------- building people from gifts

def people_from_gifts(gifts):
    """{personId: person} from gifts that already have a personId."""
    groups = {}
    for g in gifts:
        if g.get("personId"):
            groups.setdefault(g["personId"], []).append(g)
    return {pid: summarise(pid, gs) for pid, gs in groups.items()}


def summarise(pid, gifts):
    names = Counter(g.get("name") for g in gifts if g.get("name"))
    places = Counter(g.get("place") for g in gifts if g.get("place"))
    # Most used spelling is the display name; ties go to the longer (fuller) name.
    name = max(names, key=lambda n: (names[n], len(n))) if names else "Unknown"
    received = [g for g in gifts if g.get("direction", "received") == "received"]
    given = [g for g in gifts if g.get("direction") == "given"]
    natives = [g.get("name_native") for g in gifts if g.get("name_native")]
    return {
        "person_id": pid,
        "personId": pid,
        "name": name,
        "name_native": natives[0] if natives else None,
        "place": places.most_common(1)[0][0] if places else None,
        "aliases": sorted(n for n in names if n != name),
        "giftCount": len(gifts),
        "totalReceived": sum(int(g.get("amount") or 0) for g in received),
        "totalGiven": sum(int(g.get("amount") or 0) for g in given),
        "gifts": gifts,
    }


def ledger_people(people):
    """The shape match.py wants: [{"person_id", "name", "place", "aliases"}]."""
    return [{"person_id": p["person_id"], "name": p["name"], "name_native": p.get("name_native"),
             "place": p["place"], "aliases": p["aliases"]} for p in people.values()]


def find_person(entry, people):
    """Match a new gift/name against known people.

    Returns (personId or None, result) where result is match.py's answer, trimmed for the API.
    Only a confident "match" is joined automatically; "ask" is returned so the app can confirm
    (then call /households/merge).
    """
    if not people:
        return None, {"decision": "new", "score": 0, "person_id": None, "question": None, "reason": "ledger is empty"}
    res = rishta.match(entry, ledger_people(people))
    short = {k: res.get(k) for k in ("decision", "score", "person_id", "question", "reason")}
    short["alternatives"] = res.get("alternatives", [])
    if res.get("decision") == "match":
        return res["person_id"], short
    return None, short


def assign_people(fam, gifts):
    """Give every gift without a personId one (oldest first) and save it. Returns all people."""
    people = people_from_gifts(gifts)
    missing = sorted((g for g in gifts if not g.get("personId")), key=lambda g: g.get("giftId", ""))
    for g in missing:
        pid, _ = find_person(g, people)
        pid = pid or new_person_id()
        g["personId"] = pid
        TABLE.update_item(Key={"familyId": fam, "giftId": g["giftId"]},
                          UpdateExpression="SET personId = :p", ExpressionAttributeValues={":p": pid})
        group = people[pid]["gifts"] + [g] if pid in people else [g]
        people[pid] = summarise(pid, group)
    return people


def public(person, with_gifts=False):
    out = {k: v for k, v in person.items() if k not in ("gifts", "person_id")}
    gifts = sorted(person["gifts"], key=lambda g: str(g.get("date") or g.get("createdAt") or ""), reverse=True)
    out["lastGift"] = gifts[0] if gifts else None
    out["suggestion"] = suggest(person["gifts"])
    if with_gifts:
        out["gifts"] = gifts
    return out


# ---------------------------------------------------------------- API

def _all(fam):
    from gifts import list_gifts
    return assign_people(fam, list_gifts(fam))


def _set_person(fam, gift_ids, pid):
    for gid in gift_ids:
        TABLE.update_item(Key={"familyId": fam, "giftId": gid},
                          UpdateExpression="SET personId = :p", ExpressionAttributeValues={":p": pid})


def handler(event, context=None):
    method = event.get("httpMethod", "GET")
    path = event.get("resource") or event.get("path") or ""
    pid = (event.get("pathParameters") or {}).get("id")
    try:
        if method == "GET" and pid:
            fam = family_id(event)
            people = _all(fam)
            if pid not in people:
                return respond(404, {"error": f"no household {pid}"})
            return respond(200, public(people[pid], with_gifts=True))

        if method == "GET":
            fam = family_id(event)
            people = _all(fam)
            items = sorted((public(p) for p in people.values()),
                           key=lambda p: (-p["totalReceived"], p["name"]))
            return respond(200, {"familyId": fam, "count": len(items), "households": items})

        if method == "POST" and path.endswith("/merge"):
            body = read_body(event)
            fam = family_id(event, body)
            keep, merge = body.get("keep"), body.get("merge")
            if not keep or not merge or keep == merge:
                raise ValueError("send two different ids: {'keep': 'p_...', 'merge': 'p_...'}")
            people = _all(fam)
            if keep not in people or merge not in people:
                return respond(404, {"error": "household not found"})
            moved = [g["giftId"] for g in people[merge]["gifts"]]
            _set_person(fam, moved, keep)
            for g in people[merge]["gifts"]:
                g["personId"] = keep
            merged = summarise(keep, people[keep]["gifts"] + people[merge]["gifts"])
            return respond(200, {"merged": len(moved), "household": public(merged, with_gifts=True)})

        if method == "POST" and path.endswith("/split"):
            body = read_body(event)
            fam = family_id(event, body)
            gid = body.get("giftId")
            if not gid:
                raise ValueError("send {'giftId': '...'}")
            new_pid = new_person_id()
            TABLE.update_item(Key={"familyId": fam, "giftId": gid}, UpdateExpression="SET personId = :p",
                              ConditionExpression="attribute_exists(giftId)", ExpressionAttributeValues={":p": new_pid})
            return respond(200, {"giftId": gid, "personId": new_pid})

        return respond(405, {"error": f"method {method} not allowed"})
    except (ValueError, json.JSONDecodeError) as err:
        return respond(400, {"error": str(err)})
    except TABLE.meta.client.exceptions.ConditionalCheckFailedException:
        return respond(404, {"error": "gift not found"})
    except Exception as err:
        print("ERROR", repr(err))
        return respond(500, {"error": "server error"})
