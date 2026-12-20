# Shagun Ledger 🪔

**Read handwritten wedding gift envelopes, keep a family gift ledger, and know what to give back.**
Built for Winter Hacks (AWS), December 2026.

▶️ Demo video: https://youtu.be/wp5YxzXOhqk · 🌐 Live app: https://shagun-ledger-p34sdv.amplify.app

## What it does
1. **Snap an envelope.** Take a photo of a moi / shagun envelope (Malayalam, Hindi or English). AI reads the name, place, amount and message.
2. **Keep the ledger.** Every gift, received or given, is saved to your family's private ledger.
3. **Recognise relatives.** "Ramesh Uncle", "R. Kumar" and "Rameshettan, Kollam" are matched as the same person. If it's unsure, it asks you.
4. **Suggest what to give back.** When a new invite arrives, it looks at the full history with that person, adjusts old amounts for inflation using India's official CPI, and suggests a fair amount (e.g. ₹1,501).

## How it's built (AWS)
```
Phone / browser ──► AWS Amplify (website hosting)
                    Amazon Cognito (family sign-in)
                         │
                         ▼
                Amazon API Gateway
                         │
                         ▼
                   AWS Lambda ──► Strands Agents + Google Gemini
                    │      │        (reads handwriting, matches names,
                    ▼      ▼         suggests the amount)
             Amazon S3   Amazon DynamoDB
          (envelope photos) (gift ledger)
```

| Service | What we use it for |
|---|---|
| AWS Amplify | Hosts the website |
| Amazon Cognito | Sign-in, so each family's ledger is private |
| Amazon API Gateway | The app's API |
| AWS Lambda | Runs the backend and the AI agent |
| Amazon S3 | Stores envelope and invitation photos |
| Amazon DynamoDB | Stores the gift ledger |
| Strands Agents + Gemini | The AI agent (reading, name matching, suggestions) |

> **Note:** Amazon Bedrock was blocked on our new account, so we used Strands Agents with Gemini.

## Repo layout
| Folder | What's inside | Owner |
|---|---|---|
| `/frontend` | React + Vite + Tailwind website | Lakshmi Nandana |
| `/backend/shagun-api` | SAM app: Lambda, API Gateway, DynamoDB, S3, Cognito | Gokul |
| `/ai` | Gemini envelope/invite reader, RishtaResolve name matcher, thank-you notes | Hari |
| `/data` | Sample envelopes, demo family, CPI table, name rules, video script | Lakshmi Nandakumar |

## Run it yourself
**You need:** an AWS account (region us-east-1), Python 3.12, AWS CLI, AWS SAM CLI, Git, and a free Gemini API key from aistudio.google.com.

1. **Clone and sign in to AWS**
   ```
   git clone https://github.com/okayygokul/shagun-ledger
   cd shagun-ledger/backend/shagun-api
   aws configure        # your access key, region us-east-1, output json
   ```
2. **Set your Gemini key** in the terminal. It goes to Lambda as an environment variable, never into code or git.
   - PowerShell: `$env:GEMINI_API_KEY="your-key"`
   - bash: `export GEMINI_API_KEY=your-key`
3. **Build and deploy** the SAM stack. It creates API Gateway, the Lambdas, the DynamoDB table, the S3 bucket and the Cognito user pool.
   ```
   sam build
   sam deploy --guided --parameter-overrides "GeminiApiKey=$env:GEMINI_API_KEY" "Login=CognitoLogin"
   ```
   Use `Login=NoLogin` to test without sign-in. On Windows, `powershell -ExecutionPolicy Bypass -File .\deploy.ps1 -Login CognitoLogin` does all of this: it copies the latest `ai/*.py`, builds, deploys and refreshes the Prod stage.
4. **Note the outputs:** the API URL, `UserPoolId` and `UserPoolClientId`.
5. **Check it:** `curl <API URL>/gifts` returns your gifts with `NoLogin`, or **401 Unauthorized** with `CognitoLogin`, which means sign-in is working.
6. **Deploy the frontend:** in AWS Amplify, choose Deploy an app → GitHub → this repo, branch `main`, monorepo root `frontend`. Add these environment variables, then Save and deploy:
   - `VITE_API_URL` = the API URL, ending in `/Prod`
   - `VITE_SCAN_PATH` = `scan`
   - `VITE_COGNITO_USER_POOL_ID`, `VITE_COGNITO_CLIENT_ID` = the IDs from step 4

   Add a rewrite rule `/<*>` → `/index.html` (200) so page refreshes work.

**Try just the AI reader locally (no AWS needed):**
```
pip install -r ai/requirements.txt      # Python 3.12+
python ai/extract.py photo.jpg          # needs GEMINI_API_KEY set as in step 2
```

**API endpoints:** `/upload-url`, `/scan`, `/gifts`, `/households`, `/households/{id}`, `/invite`, `/thanks`. Full details are in `backend/shagun-api/API.md`.

## Data
- `data/cpi.csv` – India CPI (Combined), 2015–2026, from MOSPI. See `cpi_notes.md`.
- `data/name_rules.md` – how names are cleaned and matched.
- `data/demo_family.csv` – a made-up family's gift history (all names are fictional).

## Team
| Name | Role |
|---|---|
| Hari (@HaridathUnnithan) | Team lead, AI: Gemini readers, RishtaResolve, thank-you notes |
| Gokul (@okayygokul) | Backend: SAM, Lambda, API Gateway, DynamoDB, S3, Cognito, Reverse Shagun calculator |
| Lakshmi Nandana | Frontend: React + Vite + Tailwind on Amplify |
| Lakshmi Nandakumar | Test data, name rules, CPI table, demo video and writeup |

## AI tools used
- **Claude** – helped write code, data files, the demo script and this README.
- **Google Gemini** – the AI inside the app (via Strands Agents).
