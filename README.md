# Shagun Ledger

**Every Gift Has a Memory.** An AI gift ledger for Indian weddings, built for **AWS Winter Hacks** (WeMakeDevs × AWS Builder Center).

> 🎬 **Demo video:** _coming soon (YouTube link)_
> 🌐 **Live app:** _coming soon (Amplify URL)_

---

## The problem

At a Kerala, North Indian or South Indian wedding, guests hand the family envelopes of cash: *moi*, *shagun* or *panapayattu*. Each one has a name, a town, an amount and a blessing, all handwritten, often in Malayalam or Hindi, sometimes in English, and often mixed.

Families keep these records for decades. When that relative's own child gets married, the family looks back at the record to decide what to give in return. Today the record is a notebook, a pile of envelopes, or nothing at all. And the same uncle shows up as "Rameshettan", "R. Kumar" and "Ramesh Nair" in three different handwritings.

## What Shagun Ledger does

1. **Scan an envelope** (or a notebook page with many gifts). AI reads the name, the name in its own script, the town, the amount (including Devanagari digits like ₹२००१ and amounts written in words) and the message. Each field gets a confidence score, and unsure fields are highlighted for review.
2. **Review and save** it to the family's private gift ledger.
3. **RishtaResolve** recognises the same relative under different spellings, kinship words and initials:
   "Rameshettan, Kollam" = "R. Kumar" = "Ramesh Nair". It strips kin words (*ettan, chechi, ji, uncle, aunty …*), transliterates Malayalam and Hindi, and scores names with fuzzy matching:
   **≥ 90** merge automatically · **70–89** ask the family ("Is Sharma ji the same person as Anil Sharma?") · **< 70** new person.
   A bare family surname ("Sharma ji", "Nair") always asks, because many families share it.
4. **Scan a wedding invitation.** AI reads the couple, the host family (from the parents' names if needed), the date and the venue, then finds that family in your ledger.
5. **Reverse Shagun suggestion.** It takes what that family gave you, adjusts it for inflation with India's official CPI (MOSPI, Combined All-India), and rounds **up** to an auspicious amount ending in 1 (501, 1001, 2001, 2501 …).
6. **Thank-you messages.** It writes a short, warm note to each giver, in the language they wrote in.

## Ethics

- **Amounts stay private to the family.** Every API call is scoped to one family's ledger (Cognito login). Photos are deleted from S3 automatically after 30 days. Thank-you messages never mention the amount unless the family asks for it.
- **The suggestion is a reference, not an obligation.** The app shows how the number was worked out, and the family decides. Giving is about the relationship, not a debt.
- **No real data in this repo.** API keys are passed in at deploy time and are never committed.

---

## Architecture (AWS, us-east-1)

```mermaid
flowchart LR
    U["📱 Family member<br/>(phone browser)"] --> A["AWS Amplify<br/>React + Vite + Tailwind"]
    A -- "sign in" --> C["Amazon Cognito<br/>user pool"]
    A -- "REST + ID token" --> G["Amazon API Gateway<br/>(Cognito authorizer)"]
    A -- "PUT photo<br/>(presigned URL)" --> S3[("Amazon S3<br/>photos, 30-day expiry")]
    G --> L1["Lambda<br/>/upload-url"]
    G --> L2["Lambda<br/>/scan"]
    G --> L3["Lambda<br/>/gifts"]
    G --> L4["Lambda<br/>/households"]
    G --> L5["Lambda<br/>/invite"]
    L1 -. "presign" .-> S3
    L2 --> S3
    L5 --> S3
    L2 -- "extract.py" --> GM["Google Gemini API<br/>(vision, JSON output)"]
    L5 -- "extract.py" --> GM
    L2 --> D[("Amazon DynamoDB<br/>GiftsTable<br/>familyId + giftId")]
    L3 --> D
    L4 -- "RishtaResolve<br/>match.py" --> D
    L5 -- "match.py +<br/>CPI suggestion" --> D
```

| AWS service | What it does here |
|---|---|
| **AWS Amplify** | Hosts the React frontend; Amplify UI provides the login screen |
| **Amazon Cognito** | User sign-up/sign-in; each user sees only their own family's ledger |
| **Amazon API Gateway** | REST API with CORS and a Cognito authorizer |
| **AWS Lambda** (Python 3.12) | `upload-url`, `scan`, `gifts`, `households`, `invite` |
| **Amazon S3** | Private bucket for uploaded photos, with public access blocked and a 30-day lifecycle rule |
| **Amazon DynamoDB** | One table, keyed by `familyId` + time-sortable `giftId` |
| **AWS SAM / CloudFormation** | All of the above is defined in [`backend/shagun-api/template.yaml`](backend/shagun-api/template.yaml) |

### Why Google Gemini and not Bedrock

Our AWS account is on the new **Free plan**, where **Amazon Bedrock and Amazon Textract are blocked** (`ValidationException: Operation not allowed`). We chose not to upgrade for a hackathon, so the AI runs on the **Google Gemini API (free tier)**:

- `ai/extract.py` sends the photo to Gemini with a strict JSON schema and gets back names, amounts and confidences. It then checks the result itself, for example comparing the amount in digits with the amount in words. It falls back across several Gemini models, gives every call a timeout, and retries with backoff when Gemini is busy.
- `ai/agent.py` wraps the same readers as tools for **[Strands Agents](https://strandsagents.com)**, the AWS open-source agent SDK, using its Gemini model provider. This lets an agent read a photo and answer follow-up questions ("Who gave the most?"). It's optional, and the Lambda package doesn't need it.
- Everything else (storage, auth, API, hosting, compute) runs on AWS.

---

## Repository layout

```
ai/                 AI module (Python): Gemini readers, RishtaResolve, thank-you notes, tests
  extract.py          envelope + invite reader (Gemini → JSON, confidence, checks)
  match.py            RishtaResolve name matcher (kin words, transliteration, rapidfuzz)
  thanks.py           thank-you message generator (ml / hi / en)
  agent.py            optional Strands Agents wrapper
backend/shagun-api/ AWS SAM app: template.yaml, Lambda handlers in src/, API.md
frontend/           React + Vite + Tailwind web app (Scan, Review, Ledger, Family, Invite screens)
data/               test envelopes and invites, CPI table (cpi.csv + cpi_notes.md), name rules
```

## Setup and run

You need Python 3.12, Node 20+, the AWS CLI and SAM CLI (for the backend), and a free Gemini API key from [aistudio.google.com](https://aistudio.google.com). **Never commit the key.** Keep it in an environment variable.

### 1. AI module (`ai/`)

```bash
cd ai
pip install -r requirements.txt          # google-genai, rapidfuzz
export GEMINI_API_KEY=...                 # PowerShell: $env:GEMINI_API_KEY="..."
python extract.py ../data/env1.jpeg       # read an envelope → JSON
python extract.py ../data/invite_1.jpeg --invite
python thanks.py envelopes.json "Anjali & Vishnu" "Nair family"

pip install -r requirements-dev.txt       # pytest (+ optional strands-agents)
python -m pytest -q                       # offline tests, no key needed
```

See [`ai/README.md`](ai/README.md) for the JSON format, the matcher's rules and the environment variables (`GEMINI_MODEL`, `GEMINI_CALL_TIMEOUT`, `GEMINI_RETRY_ROUNDS`).

### 2. Backend (`backend/shagun-api/`)

```bash
cd backend/shagun-api
sam build
sam deploy --parameter-overrides "GeminiApiKey=$GEMINI_API_KEY" "Login=CognitoLogin"
```

`samconfig.toml` deploys the stack `shagun-api` to **us-east-1**. The outputs give you `ApiUrl`, `UserPoolId` and `UserPoolClientId`. Use `Login=NoLogin` for an open demo family without sign-in. The endpoints are documented in [`backend/shagun-api/API.md`](backend/shagun-api/API.md), and Windows steps are in [`SETUP-WINDOWS.md`](backend/shagun-api/SETUP-WINDOWS.md).

### 3. Frontend (`frontend/`)

```bash
cd frontend
npm install
cp .env.example .env.local    # fill in the values from the SAM outputs
npm run dev
```

| Variable | Value |
|---|---|
| `VITE_API_URL` | `ApiUrl` from the SAM output |
| `VITE_COGNITO_USER_POOL_ID` | `UserPoolId` (leave empty for no login) |
| `VITE_COGNITO_CLIENT_ID` | `UserPoolClientId` |
| `VITE_FAMILY_ID` | optional, keeps test data apart |

Without `VITE_API_URL` the app runs in demo mode with sample data. To deploy, connect the repo to **AWS Amplify Hosting**, set the app root to `frontend/`, build with `npm run build` (output in `dist/`), and add the same `VITE_*` variables in the Amplify console.

---

## Team

| Name | Role |
|---|---|
| **Hari** ([@HaridathUnnithan](https://github.com/HaridathUnnithan)) | Team lead, AI: Gemini readers, RishtaResolve, thank-you notes |
| **Gokul** ([@okayygokul](https://github.com/okayygokul)) | Backend: SAM, Lambda, API Gateway, DynamoDB, S3, Cognito, Reverse Shagun calculator |
| **Lakshmi Nandana** | Frontend: React + Vite + Tailwind on Amplify |
| **Lakshmi Nandakumar** | Test data, name rules, CPI table, demo video and writeup |

## AI tools used

- **Claude** (Anthropic) helped us write code, tests and documentation during the event.
- **Google Gemini API** is the AI inside the app, reading envelopes and invites and writing the thank-you messages.

All work in this repository was done during the hackathon.

## License

See [LICENSE](LICENSE).
