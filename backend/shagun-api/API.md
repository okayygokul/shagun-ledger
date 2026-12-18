# Shagun Ledger API (for the frontend)

Base URL: `https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod`

All responses are JSON. CORS is open, so you can call it from any website.
Until login (Cognito) is added on Saturday, everything goes into the shared `"demo"` family.
You can add `familyId` (query or body) to keep test data apart.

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

Returns `201` with the saved gift (or `{"saved": [...]}` for a list), including `giftId` and `createdAt`.

## GET /gifts
Query (optional): `name=ramesh` (search), `familyId=...`.
```json
{"familyId": "demo", "count": 2, "totalReceived": 3002,
 "gifts": [{"giftId": "2026-12-18T15:30:00Z#a1b2c3d4", "name": "Ramesh Nair", "amount": 2001,
            "direction": "received", "place": "Kollam", "needsReview": false, "createdAt": "..."}]}
```
Newest first.
