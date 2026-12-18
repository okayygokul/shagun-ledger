"""Tests for match.py (RishtaResolve). Names are the made-up examples from data/name_rules.md.

Run from the ai/ folder:  python -m pytest -q
"""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from match import handler, match, match_many, parse_name, phonetic_key, transliterate  # noqa: E402

# The canonical person for each of the 15 "same person" groups.
LEDGER = [
    {"person_id": 1, "name": "Ramesh Kumar", "place": "Kollam"},
    {"person_id": 2, "name": "Sreekumari P."},
    {"person_id": 3, "name": "Gopalakrishnan Nair"},
    {"person_id": 4, "name": "Anil Kumar Sharma"},
    {"person_id": 5, "name": "Lathika Menon"},
    {"person_id": 6, "name": "Suresh Babu", "place": "Thrissur"},
    {"person_id": 7, "name": "Thomas Kurian"},
    {"person_id": 8, "name": "Meenakshi Sundaram"},
    {"person_id": 9, "name": "Vijay Kumar Gupta"},
    {"person_id": 10, "name": "Unnikrishnan", "place": "Palakkad"},
    {"person_id": 11, "name": "Pushpa Devi"},
    {"person_id": 12, "name": "Sasidharan Pillai"},
    {"person_id": 13, "name": "Ammini Varghese"},
    {"person_id": 14, "name": "Muhammed Ashraf"},
    {"person_id": 15, "name": "Jayakumar"},
]

GROUPS = {
    1: ["Ramesh Uncle", "R. Kumar", "Rameshettan, Kollam"],
    2: ["Sreekumari Chechi", "Sreekumari Amma", "Sreekumari P."],
    3: ["Gopalakrishnan Nair", "Gopan Mama", "G.K. Nair"],
    4: ["Sharma ji", "Anil Sharma", "A.K. Sharma & Family"],
    5: ["Lathika Aunty", "Latha Menon", "Lathika M."],
    6: ["Babu Chettan", "Suresh Babu", "Babu, Thrissur"],
    7: ["Thomas Kurian", "T. Kurian & family"],          # "Kunjumon" is tested with an alias below
    8: ["Meenakshi Akka", "Meena", "Meenakshi Sundaram"],
    9: ["Vijay Bhaiya", "Vijay Kumar Gupta", "VK Gupta"],
    10: ["Unni", "Unnikrishnan", "Unnikuttan, Palakkad"],
    11: ["Pushpa Didi", "Pushpa Devi", "Pushpaji"],
    12: ["Sasi Ettan", "Sasidharan", "Sasidharan Pillai & Kudumbam"],
    13: ["Ammini Ammachi", "Ammini", "Ammini Varghese"],
    14: ["Mohammed Ikka", "Muhammad Ashraf", "M. Ashraf"],
    15: ["Jayan Mama", "Jayakumar", "Jayakumar & Sheela"],
}
CASES = [(pid, v) for pid, vs in GROUPS.items() for v in vs]

# Variants that are strong enough to merge automatically.
AUTO_MATCH = {
    "Rameshettan, Kollam", "Sreekumari P.", "Gopalakrishnan Nair", "Anil Sharma", "Latha Menon",
    "Suresh Babu", "Babu, Thrissur", "Thomas Kurian", "Meenakshi Sundaram", "Vijay Kumar Gupta",
    "Unnikrishnan", "Unnikuttan, Palakkad", "Pushpa Devi", "Sasidharan Pillai & Kudumbam",
    "Ammini Varghese", "Muhammad Ashraf", "Jayakumar", "Jayakumar & Sheela",
}


# ---------------------------------------------------------------- the 15 same-person groups

@pytest.mark.parametrize("pid,variant", CASES)
def test_same_person_groups_find_the_right_person(pid, variant):
    r = match(variant, LEDGER)
    assert r["person_id"] == pid, r
    assert r["decision"] in ("match", "ask"), r


@pytest.mark.parametrize("pid,variant", CASES)
def test_auto_match_only_when_evidence_is_strong(pid, variant):
    r = match(variant, LEDGER)
    expected = "match" if variant in AUTO_MATCH else "ask"
    assert r["decision"] == expected, r
    if expected == "ask":
        assert r["question"] and "same person" in r["question"]
        assert ASK_RANGE(r["score"])


def ASK_RANGE(score):
    return 70 <= score <= 89


def test_pet_name_without_letters_in_common_needs_an_alias():
    # Group 7: "Kunjumon" shares nothing with "Thomas Kurian". Unknown at first...
    assert match("Kunjumon", LEDGER)["decision"] == "new"
    # ...but once the family confirms it, it is stored as an alias and matches next time.
    ledger = [dict(p, aliases=["Kunjumon"]) if p["person_id"] == 7 else p for p in LEDGER]
    r = match("Kunjumon", ledger)
    assert (r["decision"], r["person_id"]) == ("match", 7)
    assert "alias" in r["reason"]


def test_confirmed_alias_turns_ask_into_match():
    ledger = [{"person_id": 1, "name": "Ramesh Kumar", "place": "Kollam", "aliases": ["Ramesh Uncle"]}]
    assert match("Ramesh Uncle", ledger)["decision"] == "match"


def test_initial_expands_when_surname_and_place_match():
    r = match({"name": "R. Kumar", "place": "Kollam"}, LEDGER)
    assert (r["decision"], r["person_id"]) == ("match", 1)


# ---------------------------------------------------------------- look-alikes that are different

def test_same_name_different_place_is_never_auto_merged():
    r = match("Ramesh Kumar, Kottayam", LEDGER)
    assert r["decision"] != "match"
    assert "different place" in r["reason"]


def test_same_name_two_places_picks_the_right_one():
    ledger = [{"person_id": "a", "name": "Ramesh Kumar", "place": "Kollam"},
              {"person_id": "b", "name": "Ramesh Kumar", "place": "Kottayam"}]
    r = match({"name": "Ramesh Kumar", "place": "Kottayam"}, ledger)
    assert (r["decision"], r["person_id"]) == ("match", "b")


def test_same_first_name_different_family_name():
    r = match("Latha Nair", [{"person_id": 5, "name": "Latha Menon"}])
    assert r["decision"] == "new"


def test_same_nickname_two_people_asks():
    ledger = [{"person_id": 6, "name": "Suresh Babu", "place": "Thrissur"},
              {"person_id": 16, "name": "Babu Joseph", "place": "Thrissur"}]
    r = match("Babu, Thrissur", ledger)
    assert r["decision"] == "ask"
    assert "also close to" in r["reason"]
    assert match("Babu Joseph", ledger)["person_id"] == 16
    assert match("Babu Joseph", ledger[:1])["decision"] == "new"


@pytest.mark.parametrize("entry", ["Raghavan Jr.", "R. Kiran"])
def test_father_and_son_are_not_merged(entry):
    r = match(entry, [{"person_id": 1, "name": "K. Raghavan"}])
    assert r["decision"] == "new", r


@pytest.mark.parametrize("entry,ledger_name", [
    ("Sunil Sharma", "Anil Sharma"),
    ("Rajesh Kumar", "Ramesh Kumar"),
    ("Lathika Menon", "Latha Nair"),
])
def test_similar_but_different_names(entry, ledger_name):
    assert match(entry, [{"person_id": 1, "name": ledger_name}])["decision"] != "match"


def test_empty_ledger_is_new():
    r = match("Rameshettan", [])
    assert r["decision"] == "new" and r["person_id"] is None


# ---------------------------------------------------------------- parsing rules

@pytest.mark.parametrize("raw,tokens", [
    ("Rameshettan", ["ramesh"]),
    ("Sharmaji", ["sharma"]),
    ("Pushpaji", ["pushpa"]),
    ("Unnikuttan", ["unni"]),
    ("Babu Chettan", ["babu"]),
    ("Sreekumari Amma", ["sreekumari"]),
    ("Ammini Ammachi", ["ammini"]),
    ("Annamma", ["annamma"]),          # "amma" inside a real name stays
    ("Ammini", ["ammini"]),
    ("Mamatha", ["mamatha"]),
    ("Annapoorna", ["annapoorna"]),
    ("Jijo", ["jijo"]),                # "ji" only at the end
    ("Vijayan", ["vijayan"]),
    ("Kunjumon", ["kunjumon"]),
    ("Bhai", ["bhai"]),                # kept if it is the only word left
    ("Dr. Mrs. Lakshmi", ["lakshmi"]),
    ("Suresh Babu", ["suresh", "babu"]),
])
def test_kin_words_stripped_safely(raw, tokens):
    assert parse_name(raw)["tokens"] == tokens


def test_risky_suffix_stripped_only_for_known_names():
    assert parse_name("Sreekumariamma")["tokens"] == ["sreekumari"]
    assert parse_name("Annamma")["tokens"] == ["annamma"]


def test_place_is_kept_separately():
    p = parse_name("Rameshettan, Kollam")
    assert p["tokens"] == ["ramesh"] and p["place"] == "kollam"
    assert parse_name("Suresh Babu (Thrissur)")["place"] == "thrissur"
    assert parse_name("Ramesh Kumar Quilon")["place"] == "kollam"     # old name -> new name
    assert parse_name("Ramesh", place="Trichur")["place"] == "thrissur"


def test_initials_and_group_words():
    p = parse_name("A.K. Sharma & Family")
    assert p["tokens"] == ["sharma"] and p["initials"] == ["a", "k"] and p["household_members"] == []
    assert parse_name("VK Gupta")["initials"] == ["v", "k"]
    assert parse_name("R.Kumar")["initials"] == ["r"]
    assert parse_name("Sasidharan Pillai & Kudumbam")["tokens"] == ["sasidharan", "pillai"]


def test_couple_credited_to_household():
    p = parse_name("Jayakumar & Sheela")
    assert p["tokens"] == ["jayakumar"] and p["household_members"] == ["sheela"]


def test_generation_marker():
    assert parse_name("Raghavan Jr.")["generation"] == "jr"


@pytest.mark.parametrize("a,b", [
    ("Sreekkuttan", "Sreekuttan"), ("Sree", "Sri"), ("Shri", "Sri"), ("Gopoo", "Gopu"), ("Sooraj", "Suraj"),
    ("Suneeth", "Suneet"), ("Shyam", "Syam"), ("Vinod", "Winod"), ("Suresha", "Suresh"),
    ("Mohammed", "Muhammad"),
])
def test_spelling_collapse(a, b):
    assert phonetic_key(a) == phonetic_key(b)


def test_malayalam_and_hindi_script():
    assert transliterate("രമേശ്") == "ramesh"
    assert parse_name("രമേശ് നായർ")["keys"] == ["rames", "nair"]
    r = match({"name": "", "name_native": "രമേശ് നായർ", "place": "Kollam"},
              [{"person_id": 1, "name": "Ramesh Nair", "place": "Kollam"}])
    assert r["decision"] == "match"
    p = parse_name("सुरेश शर्मा जी")
    assert p["tokens"] == ["suresh", "sharmaa"] and p["removed"] == ["ji"]
    assert match("सुरेश शर्मा", [{"person_id": 1, "name": "Suresh Sharma"}])["decision"] == "match"


def test_accepts_extract_py_envelope_dict():
    envelope = {"name": "Rameshettan", "name_native": "രമേശേട്ടൻ", "place": "Kollam", "amount": 2001,
                "confidence": {"name": 0.9}}
    r = match(envelope, LEDGER)
    assert (r["decision"], r["person_id"]) == ("match", 1)
    assert set(r) >= {"decision", "score", "person_id", "candidate", "reason", "question",
                      "alternatives", "parsed"}
    json.dumps(r, ensure_ascii=False)                 # must be JSON-serialisable for Lambda


def test_match_many():
    results = match_many(["Thomas Kurian", "Someone New"], LEDGER)
    assert [r["decision"] for r in results] == ["match", "new"]


# ---------------------------------------------------------------- Lambda handler

def test_handler_api_gateway_single():
    event = {"httpMethod": "POST", "body": json.dumps({"entry": {"name": "Rameshettan", "place": "Kollam"},
                                                       "ledger_people": LEDGER})}
    resp = handler(event)
    assert resp["statusCode"] == 200
    body = json.loads(resp["body"])
    assert body["decision"] == "match" and body["person_id"] == 1
    assert resp["headers"]["Access-Control-Allow-Origin"] == "*"


def test_handler_batch_direct_invoke():
    resp = handler({"entries": ["Thomas Kurian", {"name": "Latha Nair"}], "ledger_people": LEDGER})
    body = json.loads(resp["body"])
    assert [r["decision"] for r in body["results"]] == ["match", "new"]


@pytest.mark.parametrize("event", [
    {"body": "not json"},
    {"body": json.dumps({"ledger_people": []})},
    {"body": json.dumps({"entry": "x", "ledger_people": "nope"})},
])
def test_handler_bad_requests(event):
    assert handler(event)["statusCode"] == 400


def test_handler_options():
    assert handler({"httpMethod": "OPTIONS"})["statusCode"] == 200


# --- surname-only entries ("Sharma ji") must ask, never auto-match -------------------

SURNAME_LEDGER = [{"person_id": "p1", "name": "Ramesh Nair", "place": "Kollam"},
                  {"person_id": "p2", "name": "Anil Sharma", "place": "Delhi"}]


@pytest.mark.parametrize("entry", [
    {"name": "Sharma Ji", "name_native": "शर्मा जी", "place": "Delhi"},
    {"name": "Sharmaji", "place": "Delhi"},
    {"name": "Nair", "place": "Kollam"},
])
def test_surname_only_asks_even_with_same_place(entry):
    r = match(entry, SURNAME_LEDGER)
    assert r["decision"] == "ask"
    assert r["question"]
    assert "surname" in r["reason"]


def test_given_name_with_kin_word_still_matches():
    r = match({"name": "Rameshettan", "name_native": "രമേശേട്ടൻ", "place": "Kollam"}, SURNAME_LEDGER)
    assert r["decision"] == "match" and r["person_id"] == "p1"


def test_full_name_still_matches():
    r = match({"name": "Anil Sharma", "place": "Delhi"}, SURNAME_LEDGER)
    assert r["decision"] == "match" and r["person_id"] == "p2"
