# RankPilot SEO Agency - Autonomous AI Agency (1 PM + 7 specialists)

Boss Command Center (Streamlit) + background worker + Google Sheet ledger + daily Gmail report.
Built on the `markfulton/ai-employees` idea: employees defined in `config/agents.json`, installed list in `.installed.json`.

## Employees
Atlas (PM), Kira (Keywords), Orion (Technical Audit), Wren (Content), Lex (On-Page), Nova (Link Outreach), Scout (Competitors), Pulse (Analytics). Details: `docs/Agency_Plan.docx`.

## What is real vs demo
- Real: task flow/statuses, SQLite database, Google Sheet + CSV ledger, charts, chat answers (from DB), Orion's live URL audit, Atlas/Pulse reports, daily email.
- Demo mode (no API key): Kira/Wren/Nova/Scout/Lex write template outputs, labelled "Demo mode". Add `ANTHROPIC_API_KEY` for AI-written outputs.

## Run locally
```bash
pip install -r requirements.txt
cp .env.example .env   # fill values; export them or use .streamlit/secrets.toml
streamlit run app.py
```
Test login (change in env): `boss` / `AgencyBoss2026!`

## Google Sheet ledger
1. Google Cloud: create a Service Account, enable Sheets API, download JSON key.
2. Create a Google Sheet, share it (Editor) with the service-account email, copy its ID.
3. Set `GOOGLE_SERVICE_ACCOUNT_JSON` (whole JSON) and `SHEET_ID`. Columns are created automatically:
   Task ID | Timestamp | Assigned By | Agent Name | Task Description | Priority | Status | Output / Result Link | Completion Time.
4. Share the sheet link with view access for submission.

## Daily email
Gmail -> enable 2-step verification -> create an App Password. Set `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `BOSS_EMAIL`, `REPORT_HOUR`.
The worker sends once per day after `REPORT_HOUR`; the sidebar button sends one now. Without credentials it saves HTML to `data/outbox/`.
The app must stay running 3+ days to collect 3 emails on different days.

## Deploy (public URL)
**Streamlit Community Cloud (free, easiest):** push repo to GitHub -> share.streamlit.io -> New app -> `app.py` -> paste the env vars in *Secrets* (TOML, `KEY = "value"`). Set `BASE_URL` to your app URL.
Note: free hosting can sleep and its disk is not permanent; the Google Sheet is the permanent ledger. For always-on, use Render/Railway with a persistent disk (start command `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`).

## Tests
`python -m pytest tests` (or run the functions in `tests/test_agency.py`).

## Structure
`app.py` dashboard | `agency/worker.py` task engine | `agency/agents.py` employee logic | `agency/chat.py` PM chat (creates tasks) | `agency/ledger.py` Sheets bridge | `agency/emailer.py` Gmail bridge | `config/agents.json` team.
