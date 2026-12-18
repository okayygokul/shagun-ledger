# Shagun Ledger: AI reader (`ai/`)

Reads photos of handwritten wedding gift envelopes (moi / shagun / panapayattu) in Malayalam,
Hindi or English, and wedding invitation cards, using the **Google Gemini API** (free tier).
Bedrock and Textract are blocked on our AWS Free-plan account, so Gemini does the reading and
AWS Lambda + API Gateway serve it.

| File | What it is |
|---|---|
| `extract.py` | The reader: `extract_envelopes()`, `extract_invite()`, Lambda `handler()`, CLI |
| `match.py` | RishtaResolve: `match(new_entry, ledger_people)`, Lambda `handler()`, CLI |
| `thanks.py` | Thank-you messages: `thank()`, `thank_all()`, Lambda `handler()`, CLI |
| `agent.py` | Optional Strands Agents wrapper (Gemini model + the two readers as tools) |
| `tests/test_extract.py` | 52 unit tests, Gemini mocked, no key needed |
| `tests/test_match.py` | Name-matching tests: all 15 same-person groups + look-alikes from `data/name_rules.md` |
| `tests/test_thanks.py` | Thank-you tests: privacy, kin terms, batching, fallback, Lambda (Gemini mocked) |
| `requirements.txt` | Lambda runtime deps (`google-genai`, `rapidfuzz`) |
| `requirements-dev.txt` | Tests + Strands |

## Setup

```bash
cd ai
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export GEMINI_API_KEY=...        # from aistudio.google.com — never commit it
python -m pytest -q              # tests, no key needed
python extract.py envelope.jpg   # read a real photo
python extract.py invite.jpg --invite
```

`GEMINI_MODEL` overrides the model (default `gemini-3.8-flash`, then `gemini-3.5-flash-lite`,
then `gemini-3.6-flash`). If a model fails, the next one in `DEFAULT_MODELS` is tried. If every
model is busy (503 / 429 / 5xx), the whole list is retried after a backoff of 2 s, then 4 s
(`GEMINI_RETRY_ROUNDS`, default 3; `GEMINI_RETRY_DELAY`, default 2). A model that answers 404 is
not asked again. A bad API key stops straight away. `thanks.py` shares the same logic.

## Output

### Envelopes

One photo can hold one envelope, several, or a whole notebook page; you get one entry per gift.

```json
{"envelopes": [{
  "name": "Ramesh Nair", "name_native": "രമേശ് നായർ", "place": "Kollam",
  "amount": 2001, "amount_words": "two thousand one", "message": "Best wishes", "script": "ml",
  "confidence": {"name": 0.92, "place": 0.8, "amount": 0.97},
  "checks": {"amount_words_match": true, "low_confidence": [], "needs_review": false, "issues": []}
}]}
```

This is the shared team format plus one extra field, `checks`:

- `amount_words_match`: `true`/`false` when both digits and words are written, else `null`.
- `low_confidence`: fields with confidence below 0.7.
- `needs_review`: `true` if anything looks off. **The Review screen should highlight these.**
- `issues`: human-readable reasons, e.g. `"digits say 2501 but words say 2001"`.

Other rules: `amount` is always an int (Malayalam ൨൦൦൧ and Devanagari २००१ digits, `₹`, commas
and `/-` are handled). If only words are written, `amount` comes from the words and is flagged.
`amount_words` is in English words (Gemini translates), parsed with Indian scales (lakh, crore,
"eleven hundred one" = 1101).

### Invite

```json
{"couple": "Anjali & Vishnu", "host_family": "Nair family", "date": "2027-01-15", "venue": "Kollam",
 "confidence": {"couple": 0.95, "host_family": 0.9, "date": 0.9, "venue": 0.85},
 "checks": {"low_confidence": [], "needs_review": false, "issues": []}}
```

`date` is always `YYYY-MM-DD` or `null` (with an issue if the card's date couldn't be read).

## Lambda / API Gateway (for Gokul)

- Handler: `extract.handler`, Python 3.12+, memory 512 MB, **timeout 30 s** (Gemini takes a few seconds).
- Env var: `GEMINI_API_KEY` (put it in SSM Parameter Store / a SAM parameter with `NoEcho`, not in the template).
- Package: `extract.py` + `pip install -r requirements.txt -t .`. `agent.py` is not needed in Lambda.

Request (`POST`, JSON body; API Gateway proxy or direct invoke):

```json
{"image": "<base64 or data:image/jpeg;base64,...>", "kind": "envelope", "mime_type": "image/jpeg"}
```

`kind` is `"envelope"` (default) or `"invite"`; `mime_type` is optional (detected from the bytes).
Responses: `200` result JSON, `400` bad input, `502` Gemini failed. CORS headers are included and
`OPTIONS` returns 200. Keep photos under ~5 MB: API Gateway caps payloads at 10 MB and base64 adds a third,
so the frontend should resize to ~1600 px before upload (also faster and cheaper).

Alternative if photos go to S3 first: call `extract_envelopes(s3_object_bytes)` from Gokul's own handler.

## RishtaResolve: `match.py` (for Gokul)

Recognises the same relative under different spellings: "Rameshettan, Kollam" = "R. Kumar" =
"Ramesh Uncle" = "Ramesh Kumar (Kollam)". Follows `data/name_rules.md`. No API key, no network:
pure Python + `rapidfuzz`, so the match Lambda only needs `match.py` + `rapidfuzz`.

```python
from match import match
match(envelope, ledger_people)   # envelope = one item of extract.py's "envelopes", or a name string
```

`ledger_people` is a list of `{"person_id", "name", "place"?, "aliases"?: ["Rameshettan", ...]}`.
When the user answers "yes, same person" on the Review screen, **add the envelope's name to that
person's `aliases`**: next time it matches automatically (this is how pet names like "Kunjumon"
for Thomas Kurian get learned).

```json
{"decision": "ask", "score": 85, "person_id": 1,
 "candidate": {"person_id": 1, "name": "Ramesh Kumar", "place": "Kollam"},
 "reason": "initials expanded against a matching name; initials are only trusted when surname and place both match",
 "question": "Is R. Kumar the same person as Ramesh Kumar, Kollam?",
 "alternatives": [{"person_id": 1, "name": "Ramesh Kumar", "place": "Kollam", "score": 85}],
 "parsed": {"tokens": ["kumar"], "initials": ["r"], "place": null, "removed": [], "household_members": []}}
```

- `decision`: `match` (score ≥ 90, merge automatically), `ask` (70–89, show `question`), `new` (< 70).
- A different place caps the score at 89 (never auto-merged). Initials ("R. Kumar", "VK Gupta") count
  fully only when surname **and** place match. A single word ("Ramesh Uncle") matches automatically only
  with the same place. A family surname on its own ("Sharma ji", "Nair") is always `ask`, even with
  the same place. Two people close together (two "Babu"s) → `ask`.
- Kin/honorific words are stripped as words and safe endings ("Rameshettan", "Pushpaji"), never inside
  real names ("Annamma", "Ammini", "Jijo"). `parsed.removed` lists what was dropped.
- "Jayakumar & Sheela" is credited to Jayakumar; Sheela is in `parsed.household_members`.
- Malayalam / Hindi script in `name_native` is transliterated when `name` is empty or not in English letters.

Lambda: handler `match.handler`, 128 MB, timeout 5 s. Body (or direct-invoke event):

```json
{"entry": {"name": "R. Kumar", "place": "Kollam"}, "ledger_people": [...]}
{"entries": [...all envelopes from one photo...], "ledger_people": [...]}   -> {"results": [...]}
```

`400` on bad input; CORS + `OPTIONS` like `extract.handler`. CLI: `python match.py "Rameshettan, Kollam" ledger.json`.

## Thank-you messages: `thanks.py` (for Gokul and Lakshmi Nandana)

Writes a short, warm WhatsApp-length thank-you to each giver, in **their** language and script
(from the envelope's `script`: Malayalam, Hindi or English), plus an English version. Givers are
greeted the way the family calls them: the name as written keeps its kin word ("Rameshettan",
"Sharma ji"), or set `address_as` on the entry to override ("Ramesh Nair" -> "Rameshettan").
Gemini is told never to invent a relationship.

**Privacy: the amount is not mentioned by default.** It is not even sent to Gemini unless
`include_amount` is true, and replies are checked so a number matching the amount can't slip through.

```python
from thanks import thank, thank_all
thank(envelope, "Anjali & Vishnu", "Nair family")                 # one message
thank_all(envelopes, "Anjali & Vishnu", "Nair family")            # list, same order, 10 per Gemini call
thank(envelope, "Anjali & Vishnu", include_amount=True, language="en", sender="Anjali & family")
```

```json
{"text": "പ്രിയപ്പെട്ട രമേശേട്ടൻ, ...  സ്നേഹത്തോടെ, Anjali & Vishnu",
 "text_en": "Dear Rameshettan, thank you so much for your blessings ... With love, Anjali & Vishnu",
 "language": "ml", "to": "രമേശേട്ടൻ", "source": "gemini"}
```

- `language`: `ml` / `hi` / `en`. For `en`, `text` equals `text_en`. Pass `language` to force one for everyone.
- `source`: `"gemini"`, or `"template"` when Gemini is down / out of quota / returned something unusable
  (empty, wrong script, too long). Templates are built in, so the demo never breaks. `fallback=False` raises instead.
- The Invite / Ledger screen can show `text` with a "Copy" or WhatsApp share button (`https://wa.me/?text=...`).

Lambda: handler `thanks.handler`, 256 MB, timeout 30 s, env `GEMINI_API_KEY`. Package `thanks.py` **and**
`extract.py` (it reuses the Gemini client). Body (or direct-invoke event):

```json
{"envelope": {...}, "couple": "Anjali & Vishnu", "host_family": "Nair family", "include_amount": false}
{"envelopes": [...], "couple": "Anjali & Vishnu"}          -> {"messages": [...]}
```

Optional keys: `language`, `sender`, `fallback`. `400` bad input (e.g. no `couple`), `502` only with
`fallback: false`. CLI: `python thanks.py envelopes.json "Anjali & Vishnu" "Nair family" [--amount] [--lang en]`.

## Strands Agents (optional)

```bash
python agent.py envelope.jpg "Who gave the most, and which entries need checking?"
```

Strands drives Gemini and calls `read_envelope_photo` / `read_invite_photo` as tools.

## Privacy

Photos go only to the Gemini API for reading; nothing is stored by this module. Amounts stay
private to the family's ledger. Any return-gift suggestion is a reference, not an obligation.
Note: Gemini's free tier may use inputs to improve Google's products, so use test photos for the demo
where possible.
