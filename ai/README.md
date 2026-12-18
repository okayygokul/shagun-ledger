# Shagun Ledger: AI reader (`ai/`)

Reads photos of handwritten wedding gift envelopes (moi / shagun / panapayattu) in Malayalam,
Hindi or English, and wedding invitation cards, using the **Google Gemini API** (free tier).
Bedrock and Textract are blocked on our AWS Free-plan account, so Gemini does the reading and
AWS Lambda + API Gateway serve it.

| File | What it is |
|---|---|
| `extract.py` | The reader: `extract_envelopes()`, `extract_invite()`, Lambda `handler()`, CLI |
| `agent.py` | Optional Strands Agents wrapper (Gemini model + the two readers as tools) |
| `tests/test_extract.py` | 52 unit tests, Gemini mocked, no key needed |
| `requirements.txt` | Lambda runtime deps (`google-genai` only) |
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

`GEMINI_MODEL` overrides the model (default `gemini-3.8-flash`). If a model fails with a
quota or not-found error, the next one in `DEFAULT_MODELS` is tried automatically. A bad API key
stops straight away.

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
