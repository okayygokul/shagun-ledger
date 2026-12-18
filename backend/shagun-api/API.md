# Shagun Ledger API (for the frontend)

Base URL: `https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod`

All responses are JSON. CORS is open, so you can call it from any website.
**Login:** the backend has a switch. While it is `NoLogin`, no login is needed and everything goes
into the shared `"demo"` family (add `familyId` in the query or body to keep test data apart).
When Gokul deploys with `Login=CognitoLogin`, **every call needs the header
`Authorization: <Cognito ID token>`** and each user only sees their own ledger. See "Login" at the end.

## Flow for one envelope photo
1. `GET /upload-url` → get `uploadUrl` + `key`
2. `PUT` the photo file to `uploadUrl`
3. `POST /scan` with the `key` → AI reads it (add `"save": true` to store it straight away)
4. `GET /gifts` → show the ledger

Resize photos to ~1600 px wide before uploading (faster, cheaper).

```js
const API = "https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod";

async function scanEnvelope(file) {
  // 1. ask for an upload link
  const up = await fetch(`${API}/upload-url?contentType=${encodeURIComponent(file.type || "image/jpeg")}`).then(r => r.json());
  // 2. upload the photo straight to S3 (Content-Type must match)
  await fetch(up.uploadUrl, { method: "PUT", headers: { "Content-Type": up.contentType }, body: file });
  // 3. read it with the AI (save:false = just show it on a Review screen first)
  const res = await fetch(`${API}/scan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key: up.key, kind: "envelope", save: false }),
  });
  if (!res.ok) throw new Error((await res.json()).error);
  return res.json(); // { envelopes: [...] }
}
```

---

## GET /upload-url
Query: `contentType` = `image/jpeg` (default), `image/png`, `image/webp` or `image/heic`.
```json
{"uploadUrl": "https://...s3.amazonaws.com/uploads/demo/2026-12-18/ab12.jpg?X-Amz-...",
 "key": "uploads/demo/2026-12-18/ab12.jpg", "contentType": "image/jpeg", "expiresIn": 300}
```
The link works for 5 minutes. Upload with `PUT` and the same `Content-Type` header.

## POST /scan
Body, photo already uploaded:
```json
{"key": "uploads/demo/2026-12-18/ab12.jpg", "kind": "envelope", "save": false}
```
or send the photo directly (small photos only, under ~5 MB):
```json
{"image": "data:image/jpeg;base64,/9j/4AAQ...", "kind": "envelope"}
```
Optional: `"save": true` stores every envelope as a gift. `"occasion"`, `"date"`, `"direction"` are copied onto saved gifts.

Response for `kind: "envelope"` (one entry per gift on the photo):
```json
{"envelopes": [{
  "name": "Ramesh Nair", "name_native": "രമേശ് നായർ", "place": "Kollam",
  "amount": 2001, "amount_words": "two thousand one", "message": "Best wishes", "script": "ml",
  "confidence": {"name": 0.92, "place": 0.8, "amount": 0.97},
  "checks": {"amount_words_match": true, "low_confidence": [], "needs_review": false, "issues": []}
}],
 "saved": [ ...only when save is true... ]}
```
Highlight entries where `checks.needs_review` is `true` and show `checks.issues`.

Response for `kind: "invite"`:
```json
{"couple": "Anjali & Vishnu", "host_family": "Nair family", "date": "2027-01-15", "venue": "Kollam",
 "confidence": {...}, "checks": {"low_confidence": [], "needs_review": false, "issues": []}}
```
Takes 3–10 seconds (up to ~25 s when Gemini is busy); show a spinner.

Errors always come back as JSON within 25 seconds:
```json
{"error": "The AI reader is busy right now. Please try again in a few seconds.",
 "code": "AI_BUSY", "retryable": true, "detail": "..."}
```
| Status | code | What to do |
|---|---|---|
| 400 | – | bad request (show `error`) |
| 503 | `AI_BUSY` | Gemini is overloaded. Show `error` and a **Try again** button (or retry once automatically after ~5 s). The photo is already in S3, so just call `/scan` again with the same `key`. |
| 502 | `AI_FAILED` | the AI couldn't read it. Show `error`; retry if `retryable` is true. |

```js
async function scanWithRetry(key) {
  for (let i = 0; i < 2; i++) {
    const res = await fetch(`${API}/scan`, { method: "POST", headers: { "Content-Type": "application/json" },
                                             body: JSON.stringify({ key, kind: "envelope" }) });
    const data = await res.json();
    if (res.ok) return data;
    if (!data.retryable || i === 1) throw new Error(data.error);
    await new Promise(r => setTimeout(r, 5000));
  }
}
```

## POST /gifts  (save after the Review screen)
One gift:
```json
{"name": "Ramesh Nair", "place": "Kollam", "amount": 2001, "direction": "received",
 "occasion": "Anjali & Vishnu wedding", "date": "2026-12-18", "photoKey": "uploads/demo/..."}
```
or several: `{"gifts": [ {...}, {...} ]}`. You can send a scanned envelope object as it is (extra fields are kept: `name_native`, `amount_words`, `message`, `script`, `confidence`, `checks`, `notes`).

Required: `name`. `amount` is a number. `direction` is `"received"` (default) or `"given"`.

Returns `201` with the saved gift (or `{"saved": [...]}` for a list), including `giftId`, `createdAt`,
`personId` (which relative, see `/households`) and `match`:
```json
"match": {"decision": "ask", "score": 84, "person_id": "p_1a2b3c4d",
          "question": "Is R. Kumar, Kollam the same person as Ramesh Kumar, Kollam?", "reason": "..."}
```
- `match` = joined that relative automatically. `new` = a new relative. `ask` = saved as a new relative
  (e.g. "Sharma ji" when the ledger has "Anil Sharma": a surname alone is never merged automatically),
  but maybe the same as `person_id`: show `question`, and if the user says yes call
  `POST /households/merge {"keep": person_id, "merge": <the new gift's personId>}`.
- You can send `personId` with a gift to put it under a relative yourself.
- `/scan` with `"save": true` does the same for every envelope.

## GET /gifts
Query (optional): `name=ramesh` (search), `familyId=...`.
```json
{"familyId": "demo", "count": 2, "totalReceived": 3002,
 "gifts": [{"giftId": "2026-12-18T15:30:00Z#a1b2c3d4", "name": "Ramesh Nair", "amount": 2001,
            "direction": "received", "place": "Kollam", "needsReview": false, "createdAt": "..."}]}
```
Newest first.

---

## Households (one relative's gift history)

Gifts are grouped by relative with Hari's name matcher, so "Rameshettan, Kollam", "R. Kumar" and
"Ramesh Kumar" end up together. Each relative has a `personId` like `p_1a2b3c4d`.

### GET /households
```json
{"familyId": "demo", "count": 2, "households": [
  {"personId": "p_1a2b3c4d", "name": "Ramesh Kumar", "name_native": null, "place": "Kollam",
   "aliases": ["R. Kumar", "Rameshettan"], "giftCount": 3, "totalReceived": 3002, "totalGiven": 501,
   "lastGift": {...a gift...},
   "suggestion": {"amount": 2501, "explain": "They gave 2001 in 2022. ...", ...}}]}
```
Sorted by most received first.

### GET /households/{personId}
Same fields plus `"gifts": [...]`: every gift both ways (`direction` `received` = they gave us,
`given` = we gave them), newest first. This is the Family / timeline screen. `404` if unknown.

### POST /households/merge  ("Same person" button)
```json
{"keep": "p_1a2b3c4d", "merge": "p_9f8e7d6c"}
```
Moves all gifts of `merge` under `keep`. Returns `{"merged": 2, "household": {...with gifts...}}`.

### POST /households/split  ("Not the same person")
```json
{"giftId": "2026-12-18T15:30:00Z#a1b2c3d4"}
```
Moves that one gift out into a new relative. Returns `{"giftId", "personId"}`.

## Suggested return gift (Reverse Shagun calculator)
Every household has `suggestion` (or `null` if there is no history):
```json
{"amount": 2501, "inflationAdjusted": 2479,
 "basedOn": {"giftId": "...", "amount": 2001, "year": 2022, "direction": "received", "occasion": "..."},
 "cpiThen": 119.3, "cpiNow": 147.8, "cpiYears": [2022, 2026],
 "explain": "They gave 2001 in 2022. Prices have changed by x1.24 since then (CPI 119.3 -> 147.8), so that is about 2479 today; rounded up to 2501.",
 "placeholderCpi": true}
```
Rule: last gift they gave us x (CPI now / CPI that year), rounded **up** to an amount ending in 1
(steps of 100 below 1,000, 500 up to 10,000, then 1,000). If they never gave us anything, it uses
the last gift we gave them. While `placeholderCpi` is `true` the CPI numbers are dummy values:
show a small "sample CPI data" note.

## POST /invite  (scan a wedding card → what should we give?)
Body (same photo options as `/scan`):
```json
{"key": "uploads/demo/2026-12-18/ab12.jpg"}
```
or `{"image": "data:image/jpeg;base64,..."}`. If the user picked the relative themselves, add
`"personId": "p_..."`. If the card is already read, send `{"invite": {...}}` to skip the AI.

```json
{"invite": {"couple": "Meera & Arjun", "host_family": "Nair family", "date": "2027-01-24", "venue": "Kollam",
            "confidence": {...}, "checks": {...}},
 "match": {"decision": "ask", "score": 84, "question": "Is Nair, Kollam the same person as Ramesh Nair, Kollam?",
           "personId": "p_1a2b3c4d", "reason": "..."},
 "household": {...same as GET /households/{id}, without gifts...},
 "suggestion": {"amount": 2501, "explain": "...", ...},
 "candidates": [{"personId": "p_1a2b3c4d", "name": "Ramesh Nair", "place": "Kollam", "score": 84,
                 "suggestion": {...}}]}
```
- `match`: show the household and suggestion straight away.
- `ask`: show `question` and the `candidates` list ("Which family is this?"). A surname alone
  ("Nair family", "Sharma family") is always `ask`, because many families share it. When the user
  picks one, call `/invite` again with `{"invite": <the invite object>, "personId": "<their pick>"}`
  (no AI call, instant).
- `new`: nobody found; `household` and `suggestion` are `null`.
Errors are the same as `/scan` (`503 AI_BUSY` → try again).

## POST /thanks  (thank-you message for a gift)
Hari's `thanks.py`: a short, warm WhatsApp-style message in the giver's own language (Malayalam,
Hindi or English) plus an English version. **The amount is never sent to the AI** unless you set
`"include_amount": true`.

Body, one of:
```json
{"giftId": "2026-12-18T15:30:00Z#a1b2c3d4", "couple": "Anu & Vishnu"}
{"personId": "p_1a2b3c4d", "couple": "Anu & Vishnu"}
{"envelope": {"name": "Rameshettan", "name_native": "രമേശേട്ടൻ", "script": "ml"}, "couple": "Anu & Vishnu", "host_family": "Nair family"}
{"envelopes": [{...}, {...}], "couple": "Anu & Vishnu"}
```
`giftId` = a saved gift; `personId` = that relative's latest gift to us. Optional: `"language"`
(`"ml"`, `"hi"`, `"en"`), `"sender"` (sign-off name, default the couple), `"address_as"` inside the
envelope (e.g. `"Rameshettan"`).

Response (one message; `envelopes` gives `{"messages": [...]}` in the same order):
```json
{"text": "പ്രിയ രമേശേട്ടാ, ...", "text_en": "Dear Rameshettan, thank you so much ...",
 "language": "ml", "to": "Rameshettan", "source": "gemini"}
```
If Gemini is busy you still get a message, with `"source": "template"`, within ~22 s.
Show `text` with a Copy / WhatsApp button: `https://wa.me/?text=` + `encodeURIComponent(text)`.

## Login (when the backend is switched to `CognitoLogin`)
Gokul's deploy prints `UserPoolId` and `UserPoolClientId`. Put them in `frontend/.env.local`:
```
VITE_COGNITO_USER_POOL_ID=us-east-1_xxxxxxx
VITE_COGNITO_CLIENT_ID=xxxxxxxxxxxxxxxxxxxxxxxxxx
```
Your `LoginGate` (Amplify Authenticator, email + code) works with this pool as it is. Then send the
ID token on **every API call** (not on the S3 `PUT` to `uploadUrl`):
```js
import { fetchAuthSession } from 'aws-amplify/auth'
import { authEnabled } from './auth'

async function authHeaders() {
  if (!authEnabled) return {}
  const { tokens } = await fetchAuthSession()        // refreshes the token when needed
  return { Authorization: tokens?.idToken?.toString() ?? '' }
}

// e.g. in postJson():
fetch(`${API_URL}/${path}`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', ...(await authHeaders()) },
  body: JSON.stringify(body),
})
```
Without the header the API answers `401 {"message": "Unauthorized"}`. Each account is one family's
ledger (the backend uses the user's Cognito id as `familyId`; `familyId` in requests is ignored).
Test data saved while login was off stays in the `"demo"` family.
