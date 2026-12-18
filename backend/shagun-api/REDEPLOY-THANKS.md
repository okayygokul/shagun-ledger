# Deploy Hari's latest AI code + the new /thanks endpoint

What changed:
- `src\extract.py`, `src\match.py`, `src\thanks.py` = Hari's latest `ai\` files (better invite
  host family, "Sharma ji" no longer auto-merges).
- New `POST /thanks` (thank-you messages), new `src\thanks_api.py`, `template.yaml` updated.
- `src\gemini_call.py` now also controls `thanks.py`'s Gemini calls, so every route still answers
  within ~25 s (Hari's own 30 s per try is too long for API Gateway's 29 s limit).
- `/invite`: a surname-only card ("Sharma family") always shows candidates instead of picking one.
- `deploy.ps1` now copies `ai\*.py` (except `agent.py`) and `ai\requirements.txt` into `src\` by
  itself, so the copies can't fall behind Hari's.

## 1. Get the code
```powershell
cd C:\Users\Lenovo\Documents\shagun-ledger
git pull
cd backend\shagun-api
```
Unzip `thanks-update.zip` and copy everything into `backend\shagun-api` (say **Replace**).

## 2. Deploy
Easiest (copies ai\ files, builds, deploys, refreshes Prod, checks /gifts):
```powershell
powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -Login NoLogin
```
Or by hand, the same steps:
```powershell
Copy-Item ..\..\ai\extract.py, ..\..\ai\match.py, ..\..\ai\thanks.py src\ -Force
sam build
$env:GEMINI_API_KEY = Read-Host "Paste the Gemini key"
sam deploy --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY" "Login=NoLogin"
aws apigateway create-deployment --rest-api-id 6r2xclbth8 --stage-name Prod
```

## 3. Test /thanks
```powershell
$api = "https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod"
$body = @{ envelope = @{ name = "Rameshettan"; script = "ml" }; couple = "Anu & Vishnu"; host_family = "Nair family" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$api/thanks" -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body)) | ConvertTo-Json
```
You should get `text` (Malayalam), `text_en` and `"source": "gemini"` (or `"template"` if Gemini is
busy, which is fine). PowerShell may show Malayalam letters as boxes; the website will show them right.

For a saved gift (copy a `giftId` from `Invoke-RestMethod "$api/gifts"`):
```powershell
Invoke-RestMethod -Method Post -Uri "$api/thanks" -ContentType "application/json" -Body (@{ giftId = "PASTE-GIFT-ID"; couple = "Anu & Vishnu" } | ConvertTo-Json) | ConvertTo-Json
```

## 4. Push
```powershell
git status       # no .aws-sam, no key
git add .
git commit -m "backend: /thanks, Hari's latest ai code, deploy.ps1 syncs ai/"
git pull --rebase
git push
```
