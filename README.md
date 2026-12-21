# Twiggy Genie

A food-ordering assistant for the India AI Open. The goal is to give third-party MCP assistants and Twiggy's own chat the same catalogue, user restrictions and confirmation rules.

**Day 1 of 5 · Catalogue foundation.** This release imports and validates the supplied data, serves a read-only FastAPI report and exports aggregate results. It cannot take orders yet.

[Architecture](ARCHITECTURE.md) · [Dataset findings](docs/DATASET.md) · [Audit JSON](reports/audit.json) · [City CSV](reports/cities.csv)

## Run locally

Use Python 3.12, a terminal in this directory and the [original Twiggy Genie v1 ZIP](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip). Keep the ZIP intact. No API key, database or Node installation is required to run the service.

### Windows PowerShell

These commands use the virtual environment directly, so no change to PowerShell execution policy is needed. Change the ZIP path if you saved it elsewhere.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -m scripts.prepare_data --source "$HOME\Downloads\1797832421911-twiggy_genie_v1.zip"
& $python -m scripts.audit
& $python -m scripts.standalone
& $python -m unittest discover -s tests -v
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Linux or macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scripts.prepare_data --source "$HOME/Downloads/1797832421911-twiggy_genie_v1.zip"
python -m scripts.audit
python -m scripts.standalone
python -m unittest discover -s tests -v
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the catalogue](http://127.0.0.1:8000/catalogue) and select a city. With Bengaluru and **Open only**, expect 18 restaurants, 450 dishes and median price ₹228. The CSV always includes all six cities. Use Ctrl+C to stop. The generated `data/Twiggy-Catalogue.html` is also usable offline with JavaScript enabled.

### Reproduction and configuration

- Optional download mode is `python -m scripts.prepare_data --download`. It uses the official URL and the same checksum as local import. Use the local file if the network is restricted. Repacked or updated archives fail verification by design.
- To reproduce the tested Linux package versions use `python -m pip install -r requirements.txt -c constraints.txt`. Run `python -m pip check` afterwards. The regular setup allows compatible versions. Command examples with `python` assume an activated environment. In PowerShell use `& $python` instead.
- Defaults work without a .env file. To override the data directory copy [.env.example](.env.example) to .env and change TWIGGY_DATA_DIR. Relative paths resolve from the project root. Use a private directory outside the repository or the ignored data directory.
- The importer verifies the ZIP digest and file set, cross-checks both CSVs against typed JSON, validates the stable IDs and strips every restaurant description. The server reads only catalogue.json. The original ZIP stays private for audits and later evals.
- If startup reports missing or invalid data, run the import again and restart. Do not extract the ZIP into the repository or disable verification.
- Aggregate reports and the two SVG figures are reproducible. After regenerating, use `git diff -- reports docs/figures` to check for drift before committing.

## Read-only API

| Request | Response |
|---|---|
| GET / or /catalogue | Interactive local data report |
| GET /health | Service status and dataset version after successful startup |
| GET /api/catalogue/summary | Aggregate counts, dietary mix, median price, prep, allergens, spice and cuisines |
| GET /api/catalogue/cities | Six canonical city names |
| GET /api/catalogue/cities/Bengaluru?open_only=true | Open-restaurant summary, city is case-insensitive |
| GET /api/catalogue/cities.csv | Downloadable six-city summary |
| GET /openapi.json | Machine-readable API schema |

The summary and city detail routes accept `open_only=true`. Default false includes closed restaurants. Unknown cities return 404 and invalid boolean filters return 422. Counts represent menu listings. Prep minutes exclude delivery travel. The data is a static simulation.

## Verification

Run `python -m unittest discover -s tests -v` after importing the source. The suite checks real source parity, invalid labels, corrupt imports, ID integrity, private-file isolation, all city filters, HTTP errors, CSV export, offline snapshot and deterministic reports. Optional Node 20+ checks after `python -m scripts.standalone` use `node tests/report.cjs`. Pass the generated HTML path as a final argument if your data directory is customized. These isolate JavaScript calculations and control updates. They do not render browser layouts.

| Dataset finding | Result |
|---|---:|
| Restaurants / open | 120 / 111 |
| Listings / at open restaurants | 3,000 / 2,775 |
| Dishes tagged vegetarian / Jain-friendly | 2,032 / 768 |
| Zero-spice records preserved | 430 |
| Off-template descriptions isolated | 8 |
| Sample intents / distinct request texts | 40 / 13 |

![Vegetarian coverage in the six cities](docs/figures/city_coverage.svg)

## Feature status

| Component | Day 1 status |
|---|---|
| Validated seed, city report, CSV, audit and tests | Implemented |
| Sign-up, login, eval token, searchable menus, carts, orders, simulator | Scheduled for Day 2 |
| Authenticated Streamable HTTP /mcp and eight typed tools | Scheduled for Day 3 |
| Genie streaming chat, cart edits, approvals and tracking | Scheduled for Day 4 |
| End-to-end evaluation, measured results, public deployment | Scheduled for Day 5 |

**Test access** · The aggregate report requires no login. No accounts or bearer tokens exist in this milestone. The planned POST /api/eval/token contract and tool names are documented in [the architecture](ARCHITECTURE.md). No live ordering URL is published.

**Evaluation** · Day 1 verifies source data only. Task success, constraint violations, mean tool calls, latency and cost will be measured against the integrated agent. No agent scores are reported yet.

## AI usage log and attribution

| Milestone | Assistance | Verification |
|---|---|---|
| Day 1 | OpenAI Codex assisted with requirements analysis, design, implementation, charts, tests and documentation | Checked the original ZIP, regenerated reports, ran the Python suite, isolated JavaScript checks and local HTTP requests |

Source data and evaluation intents were supplied by India AI Open, Round 2, AI Engineer (Build). The raw data is excluded from version control. Do not use the sample labels as real-world food safety assurances.
