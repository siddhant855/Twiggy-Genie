# Twiggy Genie

A simulated food-ordering service for India AI Open. A diner can ask for “something spicy under ₹300, within 30 minutes, vegetarian, no peanuts”, edit the basket and approve an exact preview. External assistants and the React client use the same eight authenticated MCP tools.

[Architecture](ARCHITECTURE.md) · [Dataset audit](docs/DATASET.md) · [MCP client guide](docs/MCP.md) · [Evals](docs/EVALUATION.md) · [Deploy](docs/DEPLOYMENT.md) · [Demo](docs/DEMO.md)

**Live demo** · Public link verified · [Open Genie](https://twiggy-genie-production-d1118337.up.railway.app) · [Health](https://twiggy-genie-production-d1118337.up.railway.app/health) · [API](https://twiggy-genie-production-d1118337.up.railway.app/docs) · MCP endpoint `https://twiggy-genie-production-d1118337.up.railway.app/mcp`

All orders are simulated. The source labels cannot establish real-world allergy safety.

![Desktop order preview and tool trace](docs/screenshots/chat.png)

[Mobile cart and confirmation](docs/screenshots/preview.png) · Screenshots from the Singapore deployment using simulated orders and fictional profiles.

## Run locally on Windows

Use Python 3.12, Node.js 22.12 or newer LTS, a dedicated Supabase Postgres project and the original [v1 dataset ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip). Keep the original archive in Downloads. A [Groq API key](https://console.groq.com/keys) enables the tool-calling planner. Missing keys select the limited local parser. Check provider quota and pricing before running the benchmark.

Open PowerShell in this directory. Start without a local .env file. In Supabase choose **Connect → Session pooler** on port 5432. Copy the PostgreSQL URI, replace the entire password placeholder with a URL-encoded password, and include sslmode=require. Use a real database URI, never the web URL or anon key. Run the setup script interactively. It stores settings locally and creates a random JWT secret.

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py -m scripts.setup_env
& $py -m scripts.prepare_data --source "$HOME\Downloads\1797832421911-twiggy_genie_v1.zip"
& $py -m scripts.audit
& $py -m scripts.seed
& $py -m uvicorn app.genie:app --host 127.0.0.1 --port 8000
```

If you already created .env, skip setup_env and check [.env.example](.env.example) for every setting. The importer can also fetch the original ZIP with `python -m scripts.prepare_data --download`. Run the seed once per new database. It creates the private twiggy schema, upserts only restaurants and dishes and preserves user records.

Open a second PowerShell in the same project root.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Visit [Genie](http://localhost:5173), [health](http://127.0.0.1:8000/health) and [OpenAPI](http://127.0.0.1:8000/docs). The health response should show 120 restaurants and 3,000 dishes. The frontend defaults to the local API. To change the origin, copy frontend/.env.example to frontend/.env.local and edit VITE_API_BASE_URL. Keep all credentials on the server. PORT must match the Uvicorn port so the same-process MCP HTTP client can connect.

## Linux and macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scripts.setup_env
python -m scripts.prepare_data --source "$HOME/Downloads/1797832421911-twiggy_genie_v1.zip"
python -m scripts.audit
python -m scripts.seed
python -m uvicorn app.genie:app --host 127.0.0.1 --port 8000
```

From a second terminal run `cd frontend && npm ci && npm run dev`. The earlier constraints.txt describes the catalogue-only environment. Use requirements.txt for the integrated application.

## Test access

- **Demo** creates a new four-hour user, with no shared password. Choose Bengaluru, veg, peanut excluded and ₹500. Each refresh drops the browser's in-memory token. A new demo creates a new cart.
- **Sign up** creates a persistent account. Use a private unique test email, a password of 10–128 characters and a fictional address. Sign out, then log in with those same credentials. No production or hardcoded shared logins are included.
- **Automated profile** · POST /api/eval/token with a JSON body. Supported diets are veg, jain, eggetarian and nonveg. The success response contains just `{"token":"..."}`. Use that token as the MCP bearer credential.

```powershell
$origin = "http://127.0.0.1:8000"
$body = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = (Invoke-RestMethod -Method Post -Uri "$origin/api/eval/token" -ContentType "application/json" -Body $body).token
Invoke-RestMethod -Uri "$origin/api/cart" -Headers @{Authorization="Bearer $token"}
```

**MCP endpoint** · `http://127.0.0.1:8000/mcp` in development. Use the API origin followed by /mcp over HTTPS after deployment. Streamable HTTP requires `Authorization: Bearer <token>` on every request. Use [Inspector instructions](docs/MCP.md) for a real client.

| Tool | Purpose |
|---|---|
| search_restaurants | Filter by same-dish eligibility, cuisine, price, restaurant rating, ETA and spice |
| get_menu | View eligible dishes for one open restaurant |
| add_to_cart | Add, set, remove, clear or atomically swap items |
| view_cart | Get current version, prices, total, effective constraints and ETA |
| preview_order | Issue an expiring confirmation ID or withdraw a specific preview |
| place_order | Consume that ID once. Over ₹2,000 a first approval leads to a second challenge |
| track_order | Read the signed-in user's status |
| cancel_order | Cancel before preparation starts |

## Feature status

The integrated checks require a configured database and running API.

| Area | Implementation |
|---|---|
| M1 | Profile, account auth, expiring JWTs with revocation, per-user cart and order queries |
| M2 | Seeded Postgres, compound filters, great-circle travel estimate, versioned cart, simulated lifecycle and cancellation |
| M3 | Official Python MCP SDK server and client, typed structured responses, replay-resistant checkout |
| M4 | LangGraph, Groq function call for structured interpretation, live tool execution, one-question clarification, quantity changes and milder swaps |
| M5 | Server-side diet and allergen checks, effective budget, closure checks, single-use preview and double approval |
| M6 | 40-case HTTP/SSE runner, independent cart and history checks, CSV, JSON and README import |
| G1–G3 | Streamed tool events and reply chunks, opt-in last-delivered-dish suggestion and live status in chat |
| Bonus | Romanized Hinglish, browser speech input/output, expiring guest-add links and IST meal-time ranking |

Try “make it two” with one cart item, “swap the paneer for something less spicy”, “show me lunch options”, or “veg khana ₹350 ke andar”. Ask “my usual” with memory enabled after a delivered order. Use a separate profile with ₹5,000 to try “Add 6 D0001” in Bengaluru. The demo uses cash amounts for simulation only.

## Run verification and generate evidence

With the backend and frontend already running, open a third PowerShell window at the project root.

```powershell
& .\.venv\Scripts\python.exe -m scripts.verify --eval
```

Linux equivalent with the virtual environment active is `python -m scripts.verify --eval`. This runs the Python suite, JavaScript logic, frontend build, HTTP commerce checks, official MCP client and chat smoke tests. If those succeed, it runs all 40 evaluation cases and updates this file. It saves a private data/twiggy-results.zip and aggregate reports. Use `--browser` after installing Chromium as described in [evaluation details](docs/EVALUATION.md). The runner uses demo users and simulated orders. Groq calls can use quota. Never run it against real customer accounts.

### Production evaluation - Railway Singapore

<!-- evaluation:start -->

| Metric | Observed |
|---|---:|
| attempts | 40 |
| successes | 35 |
| success pct | 87.5 |
| templates | 13 |
| template macro pct | 85.38 |
| constraint violations | 0 |
| violating cases | 0 |
| errors | 0 |
| mean observed tool calls | 3.38 |
| mean latency ms | 6107.72 |
| p95 latency ms | 10420.52 |
| estimated groq usd | 0.00713505 |
| mean groq usd | 0.00017838 |
| unknown cost rows | 0 |
| fallback rows | 0 |

[Per-case CSV](reports/evals.csv) · [Run metadata](reports/evals.json)

<!-- evaluation:end -->

The Singapore run used Supabase in Mumbai and a 10-second delay between cases. The evaluator excludes that delay from latency. Groq spend is a token-based estimate. [Earlier verification checks](reports/checks.json) cover a separate run.

Five strict misses remain. Case 5 asked for ten paneer biryanis in Pune on a ₹400 budget and returned a clarification. The catalogue has no matching item there. Cases 15 and 29 requested chicken biryani for two in Delhi and Pune. Cases 20 and 34 required a dessert under ₹150 in Mumbai and Hyderabad. The requested dishes or cuisine were unavailable. None of these five earned credit. The independent MCP check exercised the extra approval above ₹2,000.

### Local verification after guardrail fixes

The revised parser handles adjacent allergen names such as “no peanuts,soy”, mixed exclusions and negative actions such as “don’t add”. After these changes, 46 Python tests and four Playwright runs passed. A separate 40-case run against PostgreSQL with the local planner scored 35/40, with zero observed violations and zero errors. MCP Inspector listed all eight tools and returned an eligible menu. The SDK exercised all eight tools. The production web assets were checked locally, including guest contributions, renewed approval, cancellation and profile edits.

The separate local check used no Groq API key. The 40 cases contain 13 distinct requests. Results apply only to this sample.

## Architecture and deployment

- FastAPI and Pydantic serve typed REST endpoints. SQL is parameterized with psycopg. The official MCP SDK exposes Streamable HTTP. LangGraph plans one turn and executes bounded calls. Groq receives the user message for interpretation, without database credentials, menu descriptions or approval IDs.
- React, Vite and Tailwind provide a simple chat and cart. Browser speech depends on device support. The address alone does not resolve coordinates. Without coordinates the backend uses a city centroid. A basket uses one restaurant and parallel preparation.
- Deploy the root Dockerfile as a single service with Supabase. A separate Vercel frontend is optional. Seed from a local trusted environment before deploying. See [deployment and environment variables](docs/DEPLOYMENT.md).
- The original local dashboard remains available separately with `python -m scripts.standalone` or `python -m uvicorn app.main:app --port 8001`. The integrated entry point is app.genie:app.

## Dataset and scope

The India AI Open Twiggy Genie v1 ZIP supplies 120 restaurants, 3,000 dishes and 40 test requests. The importer checks SHA-256, CSV/JSON parity, strict labels and relationships. All restaurant descriptions are excluded. The audit identified eight off-template descriptions and 430 spice-zero records. [Full observations](docs/DATASET.md).

Limitations include static availability, straight-line estimates, incomplete allergen information, single-process rate limits, fixed simulated status timing and a small local-language fallback. This is an engineering demonstration. A production system needs verified food labels, consent and retention controls, real routing, a hardened identity and monitoring service and payment integration.

## AI usage log

| Scope | Assistance | Human verification required |
|---|---|---|
| Planning and catalogue | OpenAI Codex assisted with the rubric, dataset inspection, importer, charts and tests. The initial catalogue foundation was checked separately. | Reproduce source audit on the supplied archive |
| Full implementation | OpenAI Codex generated the integrated backend, clients, UI, tests, docs and staged publication files in advance of the GitHub milestones. | Review, configure credentials, run the suite, correct findings and verify the public deployment |
| Release | Codex helped diagnose conflicts, refine planning, package one web service and review results. | Compare the published reports with the original benchmark and check the live link |
| Runtime | Groq proposes typed intent slots. LangGraph controls which MCP calls are possible. | Confirm the chosen model, quota, latency and actual results |

Thanks to India AI Open for the challenge and dataset. See [technical references](ARCHITECTURE.md#references).
