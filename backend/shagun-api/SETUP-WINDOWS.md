# Deploy the Shagun Ledger backend (Windows PowerShell)

Your folder: `C:\Users\Lenovo\Documents\shagun-ledger\backend\shagun-api`

## 1. Get the latest code
```powershell
cd C:\Users\Lenovo\Documents\shagun-ledger
git pull
cd backend\shagun-api
```

## 2. Copy in the new files
Unzip `shagun-api-files.zip` and copy these into `backend\shagun-api` (say **Replace** when asked):
- `template.yaml` (replaces the Hello World one)
- `.gitignore` (fixes `.aws-sam/`, which was stuck on the end of the last line, so it was NOT being ignored)
- the whole `src\` folder (`common.py`, `upload_url.py`, `gifts.py`, `scan.py`, `extract.py`, `requirements.txt`)

`src\extract.py` is an exact copy of Hari's `ai\extract.py`. If Hari changes it, copy it again:
```powershell
Copy-Item ..\..\ai\extract.py src\extract.py
```
You can delete the old `hello_world` folder (the `/hello` URL goes away; that's fine).

## 3. Build
```powershell
sam build
```
This downloads Gemini's library for Lambda. It should end with `Build Succeeded`.

## 4. Deploy with the Gemini key (the key is never saved in any file)
```powershell
$env:GEMINI_API_KEY = Read-Host "Paste the Gemini key"
sam deploy --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY"
```
- Type `y` when it asks "Deploy this changeset?"
- Use plain `sam deploy`, **not** `sam deploy --guided` (guided can save the key into `samconfig.toml`).
- Every later deploy needs the same `--parameter-overrides` part. In a new PowerShell window, do the `Read-Host` line again first.

At the end, **Outputs** shows `ApiUrl`. It should still be
`https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod/`

## 5. Quick test (PowerShell)
```powershell
$api = "https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod"

# save a gift, then list
Invoke-RestMethod -Method Post -Uri "$api/gifts" -ContentType "application/json" -Body '{"name":"Test Uncle","place":"Kollam","amount":1001}'
Invoke-RestMethod "$api/gifts" | ConvertTo-Json -Depth 5

# upload a real envelope photo, then scan it
$u = Invoke-RestMethod "$api/upload-url?contentType=image/jpeg"
Invoke-RestMethod -Method Put -Uri $u.uploadUrl -ContentType "image/jpeg" -InFile "C:\path\to\envelope.jpg"
Invoke-RestMethod -Method Post -Uri "$api/scan" -ContentType "application/json" -Body (@{key=$u.key; kind="envelope"; save=$true} | ConvertTo-Json) | ConvertTo-Json -Depth 6
```
If `/scan` fails, see the error with:
```powershell
sam logs -n ScanFunction --stack-name shagun-api --tail
```

## 6. Push (no secrets!)
```powershell
git status          # .aws-sam must NOT be listed; no key anywhere
git add .
git commit -m "backend: gifts, upload-url, scan APIs"
git pull --rebase
git push
```

Then send Lakshmi Nandana the base URL and `API.md`.
