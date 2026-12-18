"""RishtaResolve: recognise the same relative under different spellings.

"Rameshettan, Kollam" = "R. Kumar" = "Ramesh Uncle" = "Ramesh Kumar (Kollam)".

Pipeline (follows data/name_rules.md):
  1. Normalise: transliterate Malayalam / Devanagari / Tamil, lowercase, split off the place,
     drop "& family"-style group words, split couples ("Jayakumar & Sheela").
  2. Strip kinship / honorific words, as whole words, and as glued suffixes only when safe
     ("Rameshettan" -> "ramesh", "Pushpaji" -> "pushpa", but "Annamma", "Ammini", "Jijo" stay).
  3. Collapse spellings into a phonetic key (sh->s, th->t, ee->i, double letters, final a, ...).
  4. Compare token by token with rapidfuzz, expand initials only against a matching surname,
     and use the place: same place helps, a different place blocks an automatic match.

Decision: score >= 90 "match", 70-89 "ask" the user, < 70 "new" person.

Main API:
    match(new_entry, ledger_people) -> {"decision", "score", "person_id", "candidate", "reason",
                                        "question", "alternatives", "parsed"}
    handler(event, context)          -> AWS Lambda / API Gateway entry point

No network, no API key: pure Python + rapidfuzz, so it is cheap to run in Lambda.
"""

from __future__ import annotations

import json
import re
import unicodedata

from rapidfuzz import fuzz

MATCH_AT = 90
ASK_AT = 70
AMBIGUOUS_GAP = 5          # two different people this close together -> ask

# ----------------------------------------------------------------------------- word lists

HONORIFICS = {
    # English
    "uncle", "aunty", "auntie", "aunt", "bro", "brother", "sister", "sis", "grandpa", "grandma",
    "cousin", "mr", "mrs", "ms", "miss", "dr", "shri", "smt", "sri", "kum", "prof",
    # Malayalam
    "ettan", "chettan", "chetan", "ettai", "chechi", "chechy", "edathi", "ammachi", "amma", "achan",
    "appachan", "appooppan", "ammoomma", "valyachan", "valiyachan", "kunjachan", "elayachan",
    "ammavan", "ammayi", "maama", "mama", "ammai", "aliyan", "ikka", "itha", "umma", "uppa",
    "mol", "mon", "kutty", "kuttan",
    # Hindi ("babu" is left out on purpose: it is a real name, see group 6 in name_rules.md)
    "ji", "jee", "bhai", "bhaiya", "bhaiyya", "bhabhi", "didi", "behen", "behenji", "chacha",
    "chachi", "mami", "mausa", "mausi", "mausiji", "bua", "phupha", "phufa", "nana", "nani",
    "dada", "dadi", "tau", "tauji", "taiji", "jija", "jijaji", "saheb", "sahab",
    # Tamil
    "anna", "annan", "akka", "thambi", "thangai", "maami", "athai", "chithi", "chithappa",
    "periyappa", "periyamma", "paati", "thatha", "appa", "machan", "machaan", "athan", "anni",
    "mapillai",
}
# Kept when it is the only name left ("Bhai" can be a Gujarati surname).
KEEP_IF_ALONE = {"bhai"}

# Glued endings that are always safe to strip when >= 3 letters remain.
SAFE_SUFFIXES = [
    "chettan", "chetan", "ettan", "ettai", "chechi", "chechy", "edathi", "kuttan", "kutty",
    "bhaiyya", "bhaiya", "ikka", "akka", "didi", "jee", "ji",
]
# Endings that are also parts of real names (Annamma, Mamatha, Kunjumon): strip only when the
# remainder is a known first name or a name already in the ledger.
RISKY_SUFFIXES = ["ammachi", "amma", "achan", "mama", "annan", "anna", "uncle", "aunty", "mol", "mon"]

GROUP_PHRASES = [
    "and family", "with family", "& family", "& co", "and co", "sakudumbam", "kudumbam",
    "parivar", "sahit", "household", "family", "veedu", "house",
]
GENERATION = {"jr": "jr", "junior": "jr", "sr": "sr", "senior": "sr"}

# Short forms / pet names that share too few letters for fuzzy matching.
NICKNAMES = {
    "gopan": "gopalakrishnan", "gopu": "gopalakrishnan", "latha": "lathika", "jayan": "jayakumar",
    "sasi": "sasidharan", "unni": "unnikrishnan", "meena": "meenakshi", "mani": "manikandan",
    "kichu": "krishnan", "appu": "aravind", "balu": "balakrishnan", "radha": "radhakrishnan",
}
CANONICAL_SPELLINGS = {
    **dict.fromkeys(["mohammed", "mohammad", "muhammad", "muhammed", "mohamed", "mohamad",
                     "muhamed", "mohd", "md"], "muhammad"),
    **dict.fromkeys(["nayar", "naayar", "nayer"], "nair"),
}

# Family / caste surnames shared by many unrelated households. An entry that is only one of
# these ("Sharma ji", "Nair") can never be an automatic match. "Babu", "Kumar" etc. are left
# out on purpose: in Kerala they are given names (see group 6 in name_rules.md).
FAMILY_SURNAMES = {
    # Kerala / South
    "nair", "menon", "pillai", "kurup", "panicker", "nambiar", "warrier", "namboothiri", "iyer",
    "iyengar", "reddy", "rao", "naidu", "shetty", "hegde", "gowda", "kurian", "varghese",
    # North / West
    "sharma", "verma", "varma", "gupta", "singh", "agarwal", "aggarwal", "jain", "mehta", "shah",
    "patel", "mishra", "pandey", "tiwari", "yadav", "chauhan", "joshi", "chopra", "kapoor",
    "malhotra", "saxena", "srivastava", "trivedi", "dubey", "chaturvedi", "bhatt", "desai",
    "kulkarni", "deshpande", "patil", "iyer", "das", "bose", "ghosh", "mukherjee", "banerjee",
    "chatterjee",
}

KNOWN_FIRST_NAMES = {
    "ramesh", "suresh", "sreekumari", "sreekumar", "lathika", "latha", "gopalakrishnan", "anil",
    "sunil", "thomas", "meenakshi", "vijay", "unnikrishnan", "pushpa", "sasidharan", "ammini",
    "jayakumar", "rajesh", "mahesh", "priya", "lakshmi", "anjali", "vishnu", "krishnan", "radha",
    "geetha", "sheela", "usha", "beena", "rani", "mini", "bindu", "deepa", "joseph", "mary",
    "annamma", "raghavan", "kiran", "ashraf", "rahul", "arun", "manoj", "santhosh",
    "biju", "shaji", "saji", "rajan", "mohan", "sree", "sri",
}

PLACE_ALIASES = {
    "trichur": "thrissur", "quilon": "kollam", "alleppey": "alappuzha", "calicut": "kozhikode",
    "cochin": "kochi", "trivandrum": "thiruvananthapuram", "tvm": "thiruvananthapuram",
    "palghat": "palakkad", "cannanore": "kannur", "tellicherry": "thalassery",
    "bombay": "mumbai", "madras": "chennai", "calcutta": "kolkata", "bangalore": "bengaluru",
    "ernakulam": "kochi",
}
KNOWN_PLACES = set(PLACE_ALIASES.values()) | set(PLACE_ALIASES) | {
    "kollam", "kottayam", "thrissur", "palakkad", "alappuzha", "kozhikode", "kochi", "kannur",
    "kasaragod", "malappuram", "wayanad", "idukki", "pathanamthitta", "thiruvananthapuram",
    "thalassery", "guruvayur", "chengannur", "thiruvalla", "aluva", "kayamkulam", "changanassery",
    "delhi", "mumbai", "chennai", "bengaluru", "hyderabad", "kolkata", "pune", "jaipur", "lucknow",
    "dubai", "sharjah", "abu dhabi", "doha", "muscat",
}

# ----------------------------------------------------------------------------- transliteration

# Devanagari, Bengali, Gurmukhi, Gujarati, Oriya, Tamil, Telugu, Kannada and Malayalam share the
# same layout inside their 128-character Unicode blocks, so one table keyed by offset covers all.
_VOWELS = {0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "i", 0x09: "u", 0x0A: "u", 0x0B: "ri",
           0x0E: "e", 0x0F: "e", 0x10: "ai", 0x12: "o", 0x13: "o", 0x14: "au"}
_CONSONANTS = {
    0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "ng", 0x1A: "ch", 0x1B: "chh", 0x1C: "j",
    0x1D: "jh", 0x1E: "nj", 0x1F: "t", 0x20: "th", 0x21: "d", 0x22: "dh", 0x23: "n", 0x24: "th",
    0x25: "th", 0x26: "d", 0x27: "dh", 0x28: "n", 0x29: "n", 0x2A: "p", 0x2B: "ph", 0x2C: "b",
    0x2D: "bh", 0x2E: "m", 0x2F: "y", 0x30: "r", 0x31: "r", 0x32: "l", 0x33: "l", 0x34: "zh",
    0x35: "v", 0x36: "sh", 0x37: "sh", 0x38: "s", 0x39: "h",
}
_SIGNS = {0x3E: "aa", 0x3F: "i", 0x40: "i", 0x41: "u", 0x42: "u", 0x43: "ri", 0x46: "e",
          0x47: "e", 0x48: "ai", 0x4A: "o", 0x4B: "o", 0x4C: "au", 0x57: "au"}
_MALAYALAM_CHILLU = {0x0D7A: "n", 0x0D7B: "n", 0x0D7C: "r", 0x0D7D: "l", 0x0D7E: "l", 0x0D7F: "k"}
_VIRAMA, _ANUSVARA, _VISARGA = 0x4D, 0x02, 0x03


def transliterate(text: str) -> str:
    """Rough Indic-script -> Latin transliteration (good enough for matching, not for display)."""
    out: list[str] = []
    pending_a = False                    # a consonant waiting for its inherent "a"
    hindi = False                        # Devanagari drops the final "a" (सुरेश = suresh)
    for ch in unicodedata.normalize("NFC", text or ""):
        cp = ord(ch)
        if 0x0900 <= cp <= 0x0DFF:
            if cp in _MALAYALAM_CHILLU:
                if pending_a:
                    out.append("a")
                out.append(_MALAYALAM_CHILLU[cp])
                pending_a = False
                continue
            off = cp & 0x7F
            if off in _CONSONANTS:
                if pending_a:
                    out.append("a")
                out.append(_CONSONANTS[off])
                pending_a = True
                hindi = cp <= 0x097F
            elif off in _SIGNS:
                out.append(_SIGNS[off])
                pending_a = False
            elif off == _VIRAMA:
                pending_a = False
            elif off in _VOWELS:
                if pending_a:
                    out.append("a")
                out.append(_VOWELS[off])
                pending_a = False
            elif off in (_ANUSVARA, _VISARGA):
                if pending_a:
                    out.append("a")
                out.append("m" if off == _ANUSVARA else "h")
                pending_a = False
            # nukta, chandrabindu, digits etc.: ignored
            continue
        if ch in "\u200c\u200d":         # zero-width joiners
            continue
        if pending_a and not (hindi and not ch.isalpha()):
            out.append("a")
        pending_a = False
        out.append(ch)
    if pending_a and not hindi:
        out.append("a")
    return "".join(out)


def _is_latin(text: str) -> bool:
    return all(ord(c) < 0x0250 for c in text if c.isalpha())


# ----------------------------------------------------------------------------- normalising

def phonetic_key(token: str) -> str:
    """Collapse spelling variants of one name token: 'Sreekkuttan' -> 'srekutan'."""
    t = re.sub(r"[^a-z]", "", token.lower())
    t = CANONICAL_SPELLINGS.get(t, t)
    t = re.sub(r"^(shri|shree|sree|sri)", "sri", t)
    t = t.replace("sh", "s").replace("zh", "z").replace("w", "v").replace("ph", "f")
    t = re.sub(r"([tdbkgj])h", r"\1", t)                # th->t, dh->d, bh->b, kh->k ...
    t = t.replace("ee", "i").replace("oo", "u").replace("aa", "a")
    t = re.sub(r"(.)\1+", r"\1", t)                     # double letters -> single
    if len(t) > 3 and t.endswith("a"):                  # Suresha -> suresh
        t = t[:-1]
    return t


def normalise_place(place: str | None) -> str:
    if not place:
        return ""
    p = transliterate(place) if not _is_latin(place) else place
    p = re.sub(r"[^a-z ]", " ", p.lower())
    p = " ".join(p.split())
    return PLACE_ALIASES.get(p, p)


def _place_key(place: str) -> str:
    return "".join(phonetic_key(w) for w in place.split())


def _strip_suffix(token: str, known: set[str]) -> tuple[str, str | None]:
    """Remove one glued kinship suffix if it is safe to do so."""
    for suf in SAFE_SUFFIXES:
        if token.endswith(suf) and len(token) - len(suf) >= 3:
            return token[: -len(suf)], suf
    for suf in RISKY_SUFFIXES:
        if token.endswith(suf) and len(token) - len(suf) >= 3:
            rest = token[: -len(suf)]
            if rest in known or phonetic_key(rest) in known:
                return rest, suf
    return token, None


def _looks_like_initials(token: str) -> bool:
    return len(token) == 1 or (len(token) <= 3 and not re.search(r"[aeiou]", token))


def parse_name(name: str, place: str | None = None, known: set[str] | None = None) -> dict:
    """Turn a messy envelope name into structured, comparable parts.

    >>> parse_name("Rameshettan, Kollam")["tokens"], parse_name("Rameshettan, Kollam")["place"]
    (['ramesh'], 'kollam')
    """
    known = (known or set()) | KNOWN_FIRST_NAMES
    raw = name or ""
    text = transliterate(raw) if not _is_latin(raw) else raw
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower().strip()
    found_place = normalise_place(place)

    # Place in brackets or after the last comma: "Babu (Thrissur)", "Rameshettan, Kollam".
    for inner in re.findall(r"\(([^)]*)\)", text):
        p = normalise_place(inner)
        if p in KNOWN_PLACES or (not found_place and p and p not in GROUP_PHRASES):
            found_place = found_place or p
            text = text.replace(f"({inner})", " ")
    if "," in text:
        head, _, tail = text.rpartition(",")
        tail_clean = normalise_place(tail)
        if tail_clean and tail_clean not in GROUP_PHRASES and not any(
                w in HONORIFICS for w in tail_clean.split()):
            found_place = found_place or tail_clean
            text = head

    # Group words: "& Family", "and family", "Kudumbam".
    for phrase in sorted(GROUP_PHRASES, key=len, reverse=True):
        text = re.sub(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", " ", text)

    # Couples / households written together: "Jayakumar & Sheela".
    parts = [p for p in re.split(r"\s*(?:&|\+|\band\b)\s*", text) if p.strip()]
    text = parts[0] if parts else ""
    members = []
    for extra in parts[1:]:
        sub = parse_name(extra, known=known)
        if sub["tokens"]:
            members.append(" ".join(sub["tokens"]))

    text = re.sub(r"[.,\-'()/\"_:;]", " ", text)
    tokens = text.split()

    # Trailing known town without a comma: "Ramesh Kumar Kollam".
    if len(tokens) > 1 and normalise_place(tokens[-1]) in KNOWN_PLACES:
        found_place = found_place or normalise_place(tokens[-1])
        tokens = tokens[:-1]

    generation = None
    removed: list[str] = []
    kept: list[str] = []
    for tok in tokens:
        if tok in GENERATION:
            generation = GENERATION[tok]
        elif tok in HONORIFICS:
            removed.append(tok)
        else:
            kept.append(tok)
    if not kept and removed:                      # "Bhai", "Amma" alone: keep the word
        kept, removed = [removed[-1]], removed[:-1]

    full: list[str] = []
    initials: list[str] = []
    for tok in kept:
        canon = CANONICAL_SPELLINGS.get(tok)
        if canon:
            full.append(canon)
            continue
        if _looks_like_initials(tok):
            initials.extend(tok)
            continue
        for _ in range(2):                         # at most two glued suffixes
            tok, suf = _strip_suffix(tok, known)
            if not suf:
                break
            removed.append(suf)
        full.append(tok)

    return {
        "input": raw,
        "tokens": full,
        "keys": [phonetic_key(t) for t in full],
        "initials": initials,
        "place": found_place or None,
        "generation": generation,
        "removed": removed,
        "household_members": members,
        "display": " ".join([*(i.upper() + "." for i in initials), *(t.title() for t in full)]),
    }


# ----------------------------------------------------------------------------- comparing

def _token_similarity(a: str, b: str, ka: str, kb: str) -> tuple[float, str]:
    """Similarity of two full name tokens (0-100) and how they matched."""
    if ka == kb:
        return 100.0, "same"
    if NICKNAMES.get(a) == b or NICKNAMES.get(b) == a:
        return 88.0, "short form"
    shorter, longer = sorted((a, b), key=len)
    if len(shorter) >= 4 and longer.startswith(shorter):
        return 88.0, "short form"
    if ka[:1] != kb[:1]:
        return 0.0, ""
    score = fuzz.ratio(ka, kb)
    return (score, "spelling") if score >= 85 else (0.0, "")


def _initials_cover(letters: list[str], token: str) -> bool:
    """'g','k' cover 'gopalakrishnan' (compound name); 'r' covers 'ramesh'."""
    if not letters or not token.startswith(letters[0]):
        return False
    pos = 1
    for letter in letters[1:]:
        pos = token.find(letter, pos)
        if pos < 0:
            return False
        pos += 1
    return True


def _cover_with_initials(initials: list[str], tokens: list[str]) -> tuple[list[str], list[str], int]:
    """Use initials to explain unmatched full tokens on the other side.

    Returns (initials left, tokens left, number of tokens explained).
    """
    initials, tokens = list(initials), list(tokens)
    explained = 0
    for tok in list(tokens):
        # longest run of remaining initials that covers this token
        for n in range(len(initials), 0, -1):
            for start in range(0, len(initials) - n + 1):
                run = initials[start:start + n]
                if _initials_cover(run, tok):
                    del initials[start:start + n]
                    tokens.remove(tok)
                    explained += 1
                    break
            else:
                continue
            break
    return initials, tokens, explained


def compare(a: dict, b: dict) -> tuple[int, list[str]]:
    """Score how likely parsed name a (new entry) and parsed name b (ledger) are one person."""
    notes: list[str] = []
    if not a["tokens"] or not b["tokens"]:
        if a["initials"] and b["initials"] and a["initials"] == b["initials"] and not (a["tokens"] or b["tokens"]):
            return 60, ["only initials to go on"]
        return 0, ["no name to compare"]

    # 1. pair up full tokens (greedy, best first)
    pairs = []
    for i, (ta, ka) in enumerate(zip(a["tokens"], a["keys"])):
        for j, (tb, kb) in enumerate(zip(b["tokens"], b["keys"])):
            s, how = _token_similarity(ta, tb, ka, kb)
            if s:
                pairs.append((s, i, j, how))
    pairs.sort(reverse=True)
    used_a, used_b, matched = set(), set(), []
    for s, i, j, how in pairs:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        matched.append((s, a["tokens"][i], b["tokens"][j], how))
    if not matched:
        return 0, ["no name in common"]
    for s, ta, tb, how in matched:
        if how == "short form":
            notes.append(f"'{ta}' looks like a short form of '{tb}'")
        elif how == "spelling":
            notes.append(f"'{ta}' / '{tb}' look like spellings of one name")

    ua = [t for i, t in enumerate(a["tokens"]) if i not in used_a]
    ub = [t for j, t in enumerate(b["tokens"]) if j not in used_b]

    # 2. initials explain the other side's missing words ("R. Kumar" vs "Ramesh Kumar")
    ia, ub, exp_a = _cover_with_initials(a["initials"], ub)
    ib, ua, exp_b = _cover_with_initials(b["initials"], ua)
    expanded = exp_a + exp_b
    if expanded:
        notes.append("initials expanded against a matching name")
    common_initials = [x for x in ia if x in ib]
    for x in common_initials:
        ia.remove(x)
        ib.remove(x)

    score = sum(s for s, *_ in matched) / len(matched)

    # 3. disagreements vs. missing information
    full_conflicts = min(len(ua), len(ub))
    init_conflicts = min(len(ia), len(ib)) + min(len(ia), len(ub) - full_conflicts) + \
        min(len(ib), len(ua) - full_conflicts)
    if full_conflicts:
        score -= 40 * full_conflicts
        notes.append(f"different names: {', '.join(ua)} vs {', '.join(ub)}")
    if init_conflicts:
        score -= 25 * init_conflicts
        notes.append("initials disagree (in Kerala the initial is often the father's name)")
    extra_full = abs(len(ua) - len(ub))
    extra_init = max(0, len(ia) + len(ib) - 2 * init_conflicts)
    if extra_full:
        score -= 10 * min(extra_full, 2)
        notes.append("one side has extra name words")
    if extra_init:
        score -= 5 * min(extra_init, 2)

    if a["generation"] != b["generation"]:
        score -= 30
        notes.append("Jr./Sr. differs (father and son?)")

    # 4. single-word entries ("Ramesh Uncle") are weak evidence on their own
    exact = score >= 100 and not (extra_full or extra_init or expanded)
    weak = len(a["tokens"]) == 1 and not a["initials"] and not exact
    # "Sharma ji" vs "Anil Sharma": the one word only matches the ledger surname. Many
    # families share a surname, so this can never be an automatic match.
    surname_only = (weak and len(b["tokens"]) >= 2 and a["tokens"][0] in FAMILY_SURNAMES
                    and 0 not in used_b)
    return round(max(0.0, min(100.0, score))), notes + (["entry has only one name word"] if weak else []) \
        + (["only the surname matches (many families share it)"] if surname_only else []) \
        + (["__expanded__"] if expanded else []) + (["__weak__"] if weak else []) + \
        (["__exact__"] if exact else []) + (["__surname_only__"] if surname_only else [])


def _place_relation(pa: str | None, pb: str | None) -> str:
    if not pa or not pb:
        return "unknown"
    if pa == pb or fuzz.ratio(_place_key(pa), _place_key(pb)) >= 85:
        return "same"
    return "different"


def score_pair(a: dict, b: dict) -> tuple[int, list[str]]:
    """Name score adjusted for place, initials rule and weak entries."""
    score, notes = compare(a, b)
    flags = {n for n in notes if n.startswith("__")}
    notes = [n for n in notes if not n.startswith("__")]
    if score == 0:
        return 0, notes
    place = _place_relation(a["place"], b["place"])
    if place == "same":
        score = min(100, score + 6)
        notes.append(f"same place ({a['place'].title()})")
    elif place == "different":
        score = min(score - 25, MATCH_AT - 1)
        notes.append(f"different place ({a['place'].title()} vs {b['place'].title()})")
    if "__expanded__" in flags and place != "same":
        score = min(score, 85)
        notes.append("initials are only trusted when surname and place both match")
    if "__weak__" in flags and place != "same":
        score = min(score, MATCH_AT - 1)
    if "__surname_only__" in flags:
        score = min(score, MATCH_AT - 1)  # ask, even when the place agrees
    return max(0, score), notes


# ----------------------------------------------------------------------------- public API

def _entry_name_place(entry) -> tuple[str, str | None]:
    if isinstance(entry, str):
        return entry, None
    name = entry.get("name") or ""
    native = entry.get("name_native") or ""
    if (not name or not _is_latin(name)) and native:
        name = native
    return name, entry.get("place")


def _person_names(person: dict) -> list[tuple[str, str | None]]:
    """Canonical name plus every alias the family has confirmed before."""
    place = person.get("place")
    names = [(person.get("name") or "", place)]
    if person.get("name_native"):
        names.append((person["name_native"], place))
    for alias in person.get("aliases") or []:
        if isinstance(alias, str):
            names.append((alias, place))
        elif isinstance(alias, dict) and alias.get("name"):
            names.append((alias["name"], alias.get("place") or place))
    return names


def _known_tokens(ledger_people) -> set[str]:
    known = set()
    for person in ledger_people:
        for name, _ in _person_names(person):
            text = transliterate(name).lower() if not _is_latin(name) else name.lower()
            for w in re.findall(r"[a-z]{3,}", text):
                known.add(w)
                known.add(phonetic_key(w))
    return known


def _decide(score: int) -> str:
    return "match" if score >= MATCH_AT else "ask" if score >= ASK_AT else "new"


def _pid(person: dict, index: int):
    return person.get("person_id", person.get("id", index))


def match(new_entry, ledger_people: list[dict]) -> dict:
    """Find the ledger person a new envelope name belongs to.

    new_entry:     an envelope dict from extract.py ({"name", "name_native", "place", ...}) or a string.
    ledger_people: [{"person_id", "name", "place"?, "aliases"?: [str | {"name","place"}]}, ...]

    Returns {"decision": "match"|"ask"|"new", "score", "person_id", "candidate", "reason",
             "question", "alternatives", "parsed"}.
    """
    ledger_people = list(ledger_people or [])
    known = _known_tokens(ledger_people)
    name, place = _entry_name_place(new_entry)
    parsed = parse_name(name, place, known)

    scored = []
    for idx, person in enumerate(ledger_people):
        best = (0, [], "")
        for alias_name, alias_place in _person_names(person):
            if not alias_name:
                continue
            other = parse_name(alias_name, alias_place, known)
            s, notes = score_pair(parsed, other)
            if s > best[0]:
                best = (s, notes, alias_name)
        if best[0] > 0:
            scored.append((best[0], idx, best[1], best[2]))
    scored.sort(key=lambda x: (-x[0], x[1]))

    alternatives = [{"person_id": _pid(ledger_people[i], i), "name": ledger_people[i].get("name"),
                     "place": ledger_people[i].get("place"), "score": s} for s, i, _, _ in scored[:3]]
    who = parsed["display"] or name
    if parsed["place"]:
        who += f", {parsed['place'].title()}"

    if not scored or scored[0][0] < ASK_AT:
        best_score = scored[0][0] if scored else 0
        return {
            "decision": "new", "score": best_score, "person_id": None, "candidate": None,
            "reason": "no one in the ledger is close enough" + (
                f" (closest: {alternatives[0]['name']}, {best_score})" if scored else ""),
            "question": None, "alternatives": alternatives, "parsed": parsed,
        }

    score, idx, notes, via = scored[0]
    person = ledger_people[idx]
    decision = _decide(score)
    if via and via != person.get("name"):
        notes = [f"matched a known alias '{via}'"] + notes
    if len(scored) > 1 and scored[1][0] >= ASK_AT and score - scored[1][0] < AMBIGUOUS_GAP:
        other = ledger_people[scored[1][1]]
        decision = "ask"
        notes.append(f"also close to {other.get('name')} ({scored[1][0]})")

    if decision == "match" and not notes:
        notes = ["same name"]
    if parsed["removed"]:
        notes.append("ignored " + ", ".join(f"'{w}'" for w in parsed["removed"]))
    target = person.get("name") or ""
    if person.get("place"):
        target += f", {person['place']}"
    question = f"Is {who} the same person as {target}?" if decision == "ask" else None
    return {
        "decision": decision, "score": score, "person_id": _pid(person, idx), "candidate": person,
        "reason": "; ".join(notes), "question": question, "alternatives": alternatives,
        "parsed": parsed,
    }


def match_many(entries: list, ledger_people: list[dict]) -> list[dict]:
    """Match a batch of envelopes (e.g. one notebook page) against the ledger."""
    return [match(e, ledger_people) for e in entries]


# ----------------------------------------------------------------------------- Lambda

_CORS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "OPTIONS,POST",
}


def _response(status: int, body) -> dict:
    return {"statusCode": status, "headers": _CORS, "body": json.dumps(body, ensure_ascii=False)}


def handler(event, context=None):
    """Lambda entry point.

    Body (API Gateway proxy) or direct-invoke event:
        {"entry": {...envelope...} | "name string", "ledger_people": [...]}
     or {"entries": [...], "ledger_people": [...]}       -> {"results": [...]}
    """
    event = event or {}
    if (event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method")) == "OPTIONS":
        return _response(200, {})
    try:
        if "body" in event:
            body = event.get("body") or "{}"
            if event.get("isBase64Encoded"):
                import base64
                body = base64.b64decode(body).decode("utf-8")
            payload = json.loads(body) if isinstance(body, str) else body
        else:
            payload = event
        people = payload.get("ledger_people")
        if people is None:
            people = payload.get("people", [])
        if not isinstance(people, list):
            return _response(400, {"error": "'ledger_people' must be a list"})
        if "entries" in payload:
            if not isinstance(payload["entries"], list):
                return _response(400, {"error": "'entries' must be a list"})
            return _response(200, {"results": match_many(payload["entries"], people)})
        entry = payload.get("entry") or payload.get("name")
        if not entry:
            return _response(400, {"error": "missing 'entry' (envelope dict or name)"})
        return _response(200, match(entry, people))
    except (ValueError, TypeError, AttributeError, json.JSONDecodeError) as err:
        return _response(400, {"error": f"bad request: {err}"})


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print('usage: python match.py "Rameshettan, Kollam" [ledger.json]')
        sys.exit(1)
    ledger = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 else []
    print(json.dumps(match(sys.argv[1], ledger), ensure_ascii=False, indent=2))
