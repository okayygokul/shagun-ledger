# Redeploy the /scan fix (Windows PowerShell)

What changed: `/scan` now tries 4 Gemini models with short waits in between, gives each try its own
time limit (at least 10 s, Gemini's minimum), and always answers within ~25 s. If Gemini is still busy it returns a clear
`503 {"code": "AI_BUSY", "retryable": true}` instead of "Endpoint request timed out".
Hari's `extract.py` is NOT changed.

## 1. Copy the files
From `scan-fix.zip`, copy into `C:\Users\Lenovo\Documents\shagun-ledger\backend\shagun-api`
(say **Replace**):
- `src\gemini_call.py`  (new)
- `src\scan.py`         (updated)
- `API.md`              (updated error section; send it to Lakshmi Nandana again)

## 2. Build and deploy
```powershell
cd C:\Users\Lenovo\Documents\shagun-ledger\backend\shagun-api
sam build
$env:GEMINI_API_KEY = Read-Host "Paste the Gemini key"
sam deploy --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY"
```
Type `y` at "Deploy this changeset?".

## 3. Test again
```powershell
$api = "https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod"
$u = Invoke-RestMethod "$api/upload-url?contentType=image/jpeg"
Invoke-RestMethod -Method Put -Uri $u.uploadUrl -ContentType "image/jpeg" -InFile "C:\Users\Lenovo\Downloads\envelope.jpeg"
Measure-Command { $r = Invoke-RestMethod -Method Post -Uri "$api/scan" -ContentType "application/json" -Body (@{key=$u.key; kind="envelope"; save=$true} | ConvertTo-Json) }
$r | ConvertTo-Json -Depth 6
```
`Measure-Command` shows how long it took. If you get `AI_BUSY`, wait a few seconds and run the last two lines again.

See which model answered, and how long each try took:
```powershell
sam logs -n ScanFunction --stack-name shagun-api --tail
```
Lines look like `gemini ok model=gemini-3.5-flash-lite attempt=2 4.1s` or `gemini fail model=... code=503`.

## 4. Push
```powershell
git status       # no .aws-sam, no key
git add src\gemini_call.py src\scan.py API.md
git commit -m "scan: retries, model fallback, 25s time limit"
git pull --rebase
git push
```
