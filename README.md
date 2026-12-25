# Twiggy Genie

[**Open Genie**](https://twiggy-genie-production-d1118337.up.railway.app) · [API docs](https://twiggy-genie-production-d1118337.up.railway.app/docs) · [Health](https://twiggy-genie-production-d1118337.up.railway.app/health) · [Architecture](ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md)

Twiggy Genie lets you order from 120 restaurants across six Indian cities through a web chat or an MCP client. Both interfaces use the same eight tools. The server checks each dish against your preferences and asks for approval before placing a simulated order.

**35 of 40 sample tasks succeeded** on Railway Singapore. The evaluator observed zero constraint violations across 13 distinct request texts. [See the results and five missed cases](#evaluation-results).

## Try the live demo

1. Open [Genie](https://twiggy-genie-production-d1118337.up.railway.app), select **Demo**, and choose Bengaluru, Vegetarian, ₹500 and Peanut under exclusions. Keep the simulated address and click **Start demo**.
2. Ask “Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I’m vegetarian.”
3. Expand the tool trace. Check the price, diet, listed allergens and ETA in the cart. Try “make it two” to see whether the new total fits your original budget.
4. Select **Review order** to see the current total. Approve the preview to follow a simulated delivery, or decline to leave the order unplaced.

The demo creates a fresh four-hour profile. Refreshing the page clears the browser session. To test persistent login, choose **Sign up**, enter a unique test email, a 10–128 character password and a fictional address, then sign out and log in with the same credentials.

No payments or deliveries occur. Menu labels may be incomplete. Use fictional details because Groq may process chat messages.

![Desktop order preview and tool trace](docs/screenshots/chat.png)

[Mobile preview](docs/screenshots/preview.png) · [Walkthrough](docs/DEMO.md)

## Connect an MCP client

Use Streamable HTTP at `https://twiggy-genie-production-d1118337.up.railway.app/mcp`. Create a fresh test profile with `POST /api/eval/token`. The supported diet values are `veg`, `jain`, `eggetarian` and `nonveg`.

```powershell
$origin = "https://twiggy-genie-production-d1118337.up.railway.app"
$body = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = (Invoke-RestMethod -Method Post -Uri "$origin/api/eval/token" -ContentType "application/json" -Body $body).token
Invoke-RestMethod -Uri "$origin/api/cart" -Headers @{Authorization="Bearer $token"}
```

The response contains `{"token":"..."}`. The example keeps the token in `$token` and checks the cart. Set the client’s `Authorization` header to `Bearer <token>` on each request. For a local server, use `http://127.0.0.1:8000` as the origin. [Inspector and shell instructions](docs/MCP.md)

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

| Area | Implementation |
|---|---|
| M1 | Profile, account auth, expiring JWTs with revocation, per-user cart and order queries |
| M2 | Seeded Postgres, compound filters, great-circle travel estimate, versioned cart, simulated lifecycle and cancellation |
| M3 | Official Python MCP SDK server and client, typed structured responses, replay-resistant checkout |
| M4 | LangGraph, Groq function call for structured interpretation, live tool execution, one-question clarification, quantity changes and milder swaps |
| M5 | Server-side diet and allergen checks, effective budget, closure checks, exclusion of untrusted restaurant descriptions, single-use preview and double approval |
| M6 | 40-case HTTP/SSE runner, independent cart and history checks, CSV, JSON and README import |
| G1–G3 | Streamed tool events and reply chunks, opt-in last-delivered-dish suggestion and live status in chat |
| Bonus | Romanized Hinglish, browser speech input/output, expiring guest-add links and IST meal-time ranking |

For a double-approval example, use a fresh Bengaluru profile with a ₹5,000 limit and ask “Add 6 D0001”. The catalogue total is ₹2,058. For memory, enable the preference before placing a simulated order, wait for delivery and ask “my usual”.

## Evaluation results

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

The evaluator sent all 40 supplied cases to Railway Singapore with Supabase in Mumbai. Mean latency was **6.11 seconds per case**, with a **10.42-second p95**. Timing excludes the 10-second pause between cases. The estimated cost for `openai/gpt-oss-120b` uses 14,644 input tokens at $0.33 per million and 3,243 output tokens at $0.71 per million. This estimate excludes hosting.

| Missed cases | Expected | Observed |
|---|---|---|
| 5 · Pune | A preview above ₹2,000 to exercise double approval, despite a ₹400 profile cap | Genie asked for clarification. |
| 15, 29 · Delhi and Pune | Preview two chicken biryanis | Genie returned no matching option. |
| 20, 34 · Mumbai and Hyderabad | Preview a dessert under ₹150 | Genie returned no matching option. |

All five count as failures. The separate MCP smoke test checks double approval using a ₹5,000 profile. The sample includes repeated prompts across profiles, so it cannot establish reliability on unseen requests. [Scoring and run history](docs/EVALUATION.md) · [Separate integration checks](reports/checks.json)

## Local setup

### Windows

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

### Linux and macOS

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

From a second terminal run `cd frontend && npm ci && npm run dev`.

## Reproduce the checks

From a separate terminal at the project root, activate the Python environment. On Windows use `& .\.venv\Scripts\python.exe` in place of `python` if needed. With the local API and frontend running, execute `python -m scripts.verify`. For the browser tests, install Chromium with `npx playwright install chromium` in `frontend` and add `--browser` to the verification command.

To repeat the production evaluation, run the following command from the project root with the dataset prepared. It creates temporary users, runs simulated orders and can consume Groq quota. Save a copy of `reports/evals.json` and `reports/evals.csv` first because the runner replaces both. Configure the cost rates in the evaluator’s environment as described in the [evaluation guide](docs/EVALUATION.md).

```bash
python -m scripts.evaluate --base-url https://twiggy-genie-production-d1118337.up.railway.app --limit 40 --delay 10
```

## Architecture and deployment

- FastAPI and Pydantic serve typed REST endpoints. SQL is parameterized with psycopg. The official MCP SDK exposes Streamable HTTP. LangGraph plans one turn and executes bounded calls. Groq receives the user message for interpretation, without database credentials, menu descriptions or approval IDs.
- React, Vite and Tailwind provide a simple chat and cart. Browser speech depends on device support. The address alone does not resolve coordinates. Without coordinates the backend uses a city centroid. A basket uses one restaurant and parallel preparation.
- Deploy the root Dockerfile as a single service with Supabase. A separate Vercel frontend is optional. Seed from a local trusted environment before deploying. See [deployment and environment variables](docs/DEPLOYMENT.md).
- Explore the catalogue locally with `python -m scripts.standalone` or `python -m uvicorn app.main:app --port 8001`. The integrated entry point is app.genie:app.

## Dataset and scope

The India AI Open Twiggy Genie v1 ZIP supplies 120 restaurants, 3,000 dishes and 40 test requests. The importer checks SHA-256, CSV/JSON parity, strict labels and relationships. All restaurant descriptions are excluded. The audit identified eight off-template descriptions and 430 spice-zero records. [Full observations](docs/DATASET.md).

Limitations include static availability, straight-line estimates, incomplete allergen information, single-process rate limits, fixed simulated status timing and a small local-language fallback. This is an engineering demonstration. A production system needs verified food labels, consent and retention controls, real routing, identity hardening, monitoring and payment integration.

## AI usage log

| Stage | AI contribution | Verification |
|---|---|---|
| Development | OpenAI Codex generated the initial integrated backend, MCP client and server, React interface, tests and documentation. It also prepared the milestone exports before publication. | I configured Supabase and Groq, ran the catalogue audit, and tested the API, MCP and chat flows. |
| Iteration and release | Codex helped diagnose budget parsing and follow-up suggestions, revise the UI and prepare the evaluation reports. | I tested the changes, deployed to Railway and ran the four browser tests and 40-case evaluation against the hosted service. |
| Runtime | Groq interprets messages as structured intent. LangGraph coordinates the tools. | The server validates profile constraints, cart state and checkout approvals independently of model output. |

India AI Open supplied the challenge and dataset. [Technical references](ARCHITECTURE.md#references)
