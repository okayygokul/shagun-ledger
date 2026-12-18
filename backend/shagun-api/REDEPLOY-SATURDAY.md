# Deploy the Saturday backend (households, invite, return-gift calculator, login)

New routes: `GET /households`, `GET /households/{id}`, `POST /households/merge`,
`POST /households/split`, `POST /invite`. New: Cognito user pool + login switch.
Nothing existing changes for the website: login stays OFF until you switch it on (step 5).

## 1. Get the latest code
```powershell
cd C:\Users\Lenovo\Documents\shagun-ledger
git pull
cd backend\shagun-api
```

## 2. Copy in the new files
Unzip `saturday-backend.zip` and copy everything into `backend\shagun-api` (say **Replace**):
- `template.yaml` (updated)
- `API.md` (updated; send to Lakshmi Nandana)
- `src\` folder. New files: `households.py`, `invite.py`, `suggest.py`, `auth_open.py`, `match.py`,
  `cpi.csv`. Updated: `gifts.py`, `scan.py`, `requirements.txt`, `extract.py`.

`src\extract.py` and `src\match.py` are copies of Hari's files in `ai\`. If Hari changes them:
```powershell
Copy-Item ..\..\ai\extract.py src\extract.py
Copy-Item ..\..\ai\match.py src\match.py
```

## 3. Build
```powershell
sam build
```
This now also downloads `rapidfuzz` (for name matching). It should end with `Build Succeeded`.

## 4. Deploy (login still OFF)
```powershell
$env:GEMINI_API_KEY = Read-Host "Paste the Gemini key"
sam deploy --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY" "Login=NoLogin"
```
Type `y` at "Deploy this changeset?". It creates a few new things (user pool, 3 functions), so it takes
2-3 minutes. At the end, **Outputs** shows `UserPoolId` and `UserPoolClientId`: send both to
Lakshmi Nandana (they are not secret).

## 5. Test
```powershell
$api = "https://6r2xclbth8.execute-api.us-east-1.amazonaws.com/Prod"

# relatives, grouped (the first call also groups your old gifts)
Invoke-RestMethod "$api/households" | ConvertTo-Json -Depth 6

# one relative: copy a personId from above
Invoke-RestMethod "$api/households/p_xxxxxxxx" | ConvertTo-Json -Depth 6

# invite: without a photo, just to test the matching + suggestion
Invoke-RestMethod -Method Post -Uri "$api/invite" -ContentType "application/json" -Body '{"invite":{"host_family":"Ramesh Nair family","venue":"Kollam","couple":"Anu & Vishnu","date":"2027-01-15"}}' | ConvertTo-Json -Depth 6

# invite: with a real wedding card photo
$u = Invoke-RestMethod "$api/upload-url?contentType=image/jpeg"
Invoke-RestMethod -Method Put -Uri $u.uploadUrl -ContentType "image/jpeg" -InFile "$HOME\Downloads\invite.jpeg"
Invoke-RestMethod -Method Post -Uri "$api/invite" -ContentType "application/json" -Body (@{key=$u.key} | ConvertTo-Json) | ConvertTo-Json -Depth 6
```
Logs if something fails: `sam logs -n HouseholdsFunction --stack-name shagun-api --tail` (or `InviteFunction`).

## 6. Switch login ON (only after Lakshmi's website sends the token, see API.md "Login")
```powershell
sam deploy --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY" "Login=CognitoLogin"
```
Check it worked: `Invoke-RestMethod "$api/gifts"` should now fail with **401 Unauthorized**.
To switch it OFF again, deploy with `"Login=NoLogin"`.

**Every later deploy must include the Login part too.** If you leave it out, login goes back to OFF.

## 7. Replace the CPI placeholder when Lakshmi Nandakumar's CSV arrives
`src\cpi.csv` has dummy numbers (its first line says PLACEHOLDER). Replace the file with the real one:
two columns, `year,cpi`, one row per year (a header row and `#` comment lines are fine, extra columns
are ignored). Then `sam build` and deploy again (step 4). If the real file needs a different layout,
send it over and the reader can be adjusted.

## 8. Push (no secrets!)
```powershell
git status          # no .aws-sam, no key
git add .
git commit -m "backend: households, invite, return-gift calculator, Cognito login switch"
git pull --rebase
git push
```
