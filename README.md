# Twiggy Genie · Day 4

This cumulative milestone includes the checked catalogue pipeline and the Postgres commerce API. [Architecture](ARCHITECTURE.md) · [Source audit](docs/DATASET.md).

## Included

- Import of the private v1 ZIP, aggregate data reports and local explorer.
- Dedicated Supabase Postgres schema, sign-up/login/logout, temporary evaluation users and profile updates.
- Restaurant filters, eligible menus, versioned one-restaurant cart, preview, guarded simulated ordering, tracking and early cancellation.
- Official Python SDK and eight typed tools at /mcp, using per-request bearer credentials. [Connect Inspector](docs/MCP.md).
- LangGraph and Groq planning, streaming React chat, live cart, speech controls, Hinglish, shared-order invitations, tracking and opt-in suggestions.

The publication sequence groups features by dependency. The integrated code was prepared in advance with AI assistance. Verification must use actual local or hosted runs. Full benchmark evidence and deployment configuration belong to Day 5.

## Setup

Use Python 3.12. Create a clean virtual environment, install requirements, and copy .env.example to .env. On Windows use PowerShell from the repo root.

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
Copy-Item .env.example .env
& $py -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the generated private value into JWT_SECRET in .env. Set DATABASE_URL to the Supabase Connect → Session pooler PostgreSQL URI, port 5432, with URL-encoded password and sslmode=require. Use a dedicated project and keep the twiggy schema outside the public Data API. Keep credentials entirely outside Git. Download the [original dataset ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip) to Downloads. Do not repack it.

```powershell
& $py -m scripts.prepare_data --source "$HOME\Downloads\1797832421911-twiggy_genie_v1.zip"
& $py -m scripts.audit
& $py -m scripts.seed
& $py -m unittest discover -s tests -v
& $py -m uvicorn app.genie:app --host 127.0.0.1 --port 8000
```

On Linux create an environment with `python3.12 -m venv .venv`, activate via `source .venv/bin/activate`, use `cp .env.example .env`, replace `& $py` with `python` and use forward slashes. Use only requirements.txt for this milestone. constraints.txt documents the earlier catalogue-only environment.

Open [health](http://127.0.0.1:8000/health) or [the API](http://127.0.0.1:8000/docs). Use POST /api/eval/token with `{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}`. It returns `{"token":"..."}`. Use the value as a bearer. Each call creates a new four-hour demo account. For persistent test access create your own account with POST /api/auth/signup. No shared password is stored.

From another terminal with the environment active run `python -m scripts.commerce_smoke`. The separate Day 1 explorer runs with `python -m uvicorn app.main:app --port 8001`.

Use `python -m scripts.mcp_smoke` against the running API to check the official client. Transport is Streamable HTTP at http://127.0.0.1:8000/mcp. Keep default order step and confirmation timings.

Set GROQ_API_KEY in .env before starting the server for tool-calling mode. A blank key uses local parsing. Use Node 22.12+ and run `cd frontend`, `npm install` and `npm run dev`. Open [Genie](http://localhost:5173). From the project root run `python -m scripts.chat_smoke`. The UI's Demo button needs no password. Browser voice support varies. All purchases are simulated.

## AI usage

OpenAI Codex assisted with the design, implementation, tests and documentation. The developer is responsible for running the tests and reviewing output. Source data is from India AI Open Round 2. Treat ingredient labels and travel estimates as simulated. No public deployment or agent results are claimed at this milestone.
