# Twiggy Genie architecture

**Day 1 · Data import and exploration**. The catalogue explorer is the executable entry point. Supabase, commerce, MCP and chat are design targets for subsequent releases.

## Catalogue boundary · implemented in the foundation

```mermaid
flowchart TD
    Z["Private v1 ZIP"] --> V["Verify files and schemas"]
    V --> C["Compare CSV and JSON"]
    C --> P["Project approved catalogue fields"]
    P --> F["Local catalogue.json"]
    F --> A["FastAPI read-only summary"]
    A --> W["City report and CSV"]
    C --> E["Offline intent and data audit"]
    E --> R["Aggregate reports and SVG charts"]
```

The importer reads named members in memory with size bounds. The original ZIP stays private. Source IDs, boolean flags, allergens, prices and spice values are preserved. The runtime file excludes every description, sample request and expected outcome. The web process reads only the projected catalogue and returns aggregates. It never serves the data directory. Missing or invalid data prevents startup.

Run one service with Python 3.12, FastAPI, Pydantic and Uvicorn. The CLI uses the same schema checks as the service. Standard-library statistics and SVG keep the audit portable. HTTPX supports integration tests. The interactive report is plain HTML, CSS and browser JavaScript.


## Integrated design target

This section describes the complete planned architecture, including later milestones.

One FastAPI deployment hosts three logical components. The web interface is a separate Vite build. PostgreSQL on Supabase is the durable source of truth. The original ZIP and benchmark expectations stay on the evaluator's machine.

```mermaid
flowchart TD
    User["Diner"] --> Web["React chat on Vercel"]
    Web -->|Bearer and streamed replies| Chat["FastAPI /api/chat"]
    Chat --> Graph["LangGraph turn"]
    Graph -->|Request text| Groq["Groq function call"]
    Groq -->|Validated preferences| Graph
    Graph --> Client["Official MCP client"]
    Client --> Gateway["Streamable HTTP /mcp"]
    External["External MCP client"] --> Gateway
    Gateway --> Tools["Eight typed tools"]
    Tools --> Core["Commerce and policy"]
    REST["REST commerce routes"] --> Core
    Web --> REST
    Core --> DB[("Supabase PostgreSQL")]
    Clock["Order simulator"] --> DB
    DB --> SSE["Owner-scoped status feed"]
    SSE --> Web
```

## Data path

1. Verify the private ZIP and compare JSON to CSV. Drop descriptions, preserve IDs and validate labels. The runtime projection has no intent text or expected answers. scripts.seed writes the catalogue in one transaction.
2. FastAPI issues a fresh account for each eval profile. Vendor-specific Supabase Auth is unnecessary here. The requested bearer and web sign-up use the same account and session tables. Argon2id hashes passwords. HS256 JWTs have issuer, audience, expiry, subject and revocable session IDs. The browser keeps tokens only in memory. The backend stores session IDs and preview digests.
3. A user turn enters a bounded LangGraph. Exact confirmation, decline, cart and status intents bypass the model. For general food requests, the Groq Chat Completions API receives a single function schema for proposing preferences. Local extraction also resolves familiar Hindi and English phrases. Validation applies explicit caps and unions exclusions. The code never exposes placement as a model-callable function. With no key or a provider failure, a local rule parser handles common requests and reports its mode.
4. Genie opens a real stateless Streamable HTTP MCP connection to its own loopback port. The server validates bearer identity per request and gets the principal from the SDK request scope. Tool handlers call commerce through worker threads. No tool accepts an owner ID. Profile and recent-order lookups supply opt-in context. All eight purchasing operations go through MCP. REST powers account management, page refresh, history and guest invitations.
5. Chat sends start/end events, cart updates, confirmation metadata, chunked answer text and completion stats. The reply is composed from validated tool results. The Groq parsing call itself is nonstreaming. Sensitive input and internal reasoning are excluded from the visible trace. The browser retains the latest preview in memory for a later yes, and discards it when the cart version changes.
6. A simulator advances active orders every three seconds, with additional catch-up on reads. Deadlines use Postgres time and a per-order step duration. Reconnection reads the current state. Missed intermediate states can be skipped on catch-up. SSE tracks the latest active order, and manual tracking works for previous orders.

## PostgreSQL model

All application relations live in the private twiggy schema. A transaction sets the search path locally. Foreign keys cascade for expired test accounts. Access via the server must remain the only public route to these tables.

| Relation | Keys and content |
|---|---|
| restaurants | Original R IDs, city, coordinates, cuisine, open flag, hours, price band and rating |
| dishes | Original D IDs, restaurant FK, name, diet flags, allergen array, spice, integer ₹, prep time and rating |
| accounts | UUID, unique email and password hash for registered accounts, JSONB profile and optional disposable-account expiry |
| sessions | JWT ID as UUID, owner FK and expiry. Deletion revokes the token |
| carts | Owner PK, version, JSONB map of exact dish IDs to quantities, persistent request restrictions |
| previews | One row per owner, unique SHA-256 digest of a random token, phase, full snapshot and expiry |
| orders | UUID, owner FK, unique receipt hash, immutable JSONB quote and address snapshot, status, placement time and step duration |
| invites | One current 30-minute token digest per host. Replacement or deletion revokes access |

The cart is a small JSON document to update under one row lock. Each quote re-joins IDs to trusted database rows, checks prices and computes totals. Unknown IDs fail. The immutable order copy preserves historical price and address. Relational line items would simplify analytics at higher scale. This design avoids storing raw model conversations and does not train on customer data.

## How filtering works

- User city must match. The v1 is_open flag governs availability. Hours can span midnight. Blank coordinates use the average of all restaurant coordinates in the city. A user can provide an explicit pair.
- Haversine great-circle distance uses a radius of 6,371 km. Travel minutes are ceil(distance × 60 / 25). ETA is prep plus travel, with maximum prep for a single-restaurant cart. Return distances rounded for display only. No unstated delivery fees.
- Eligibility narrows from nonveg (all types) to eggetarian (veg and egg), vegetarian and Jain. Jain requires veg and jain_friendly. Allergen labels are canonicalized and unioned. Unknown labels in profile input fail. Ingredient labels are simulated and cannot prove clinical safety.
- Search applies restaurant rating and cuisine plus the same dish's label, spice, unit cost, quantity and ETA. Under ₹300 maps to a ₹299 cap. Spicy means 4–5. Prices and quantities are integers. Search results rank by optional IST meal preference, dish rating, ETA, price and stable ID. No price or rating can override a mandatory restriction.
- Edits merge the request restrictions with the stored cart and profile. An external client must supply additional conversational restrictions on add. Search has no side effects. An explicit user profile change clears the basket and outstanding approvals. A swap fails atomically if the replacement is invalid. No automatic restaurant substitution on a missing exact numbered name.

## Consent and concurrency

```mermaid
flowchart TD
    Cart["Validate and price cart"] --> Preview["Show preview and issue ID"]
    Preview --> Approval{"Explicit yes?"}
    Approval -->|Decline or edit| Stop["Discard approval"]
    Approval -->|Yes| Check["Lock owner and revalidate"]
    Check -->|Invalid or expired| Stop
    Check -->|Above ₹2,000 and first approval| Second["Rotate ID and ask again"]
    Second --> Approval
    Check -->|All approvals complete| Commit["Consume ID and insert order"]
    Commit --> Clear["Clear cart and revoke invite"]
```

Take a per-owner row lock, then lock the cart and read the current dish/restaurant rows with FOR SHARE. The quote includes basket version, quantities, prices, ETA, destination and limits. A new preview replaces the previous one. A changed, expired, missing, used or foreign ID cannot place. Check the deadline when deleting the row inside the same transaction as inserting an order and clearing the cart. A failed transaction rolls back all three. Concurrent consumers cannot place twice. After a network timeout read order history before retrying. The double approval never waives the budget. A third-party assistant is responsible for showing the preview and collecting human consent. A valid bearer and ID alone cannot attest to that external UI.

Simulated orders follow PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. Cancellation is allowed in the first two states. Order updates lock the same row before choosing the next state. CANCELLED and DELIVERED are terminal.

A group link carries a random token in the URL fragment. The UI removes it from the address bar and posts it in a JSON body. A signed-in guest in the same city can add one or more units to the host's existing restaurant. The host never exposes their address or bearer. The combined guest restrictions must hold across the basket. Guest cost is checked per contribution and host budget on the entire cart. Guest edits revoke prior previews. Only the owner may execute checkout. The group link is a capability, so share it privately.

## Operational trade-offs

- SQL connection pool size is six per process. One worker simplifies timer and rate-limit behaviour. A multi-instance deployment would need shared rate limits and coordinated scheduling.
- A bounded graph and explicit tool schemas limit what a planner can do. The local parser cannot cover every dialect, negation or novel allergy. Keep confirmed profile restrictions authoritative. Never use synthetic labels for actual medical decisions.
- Streamed HTTP works with ordinary proxies that preserve event streaming. The browser reconnects to current order state. Voice features require browser support and may use external speech services.
- Public eval token issuance is required for judging. Test users expire after four hours. Registered users need a full retention and deletion process before production. Add abuse monitoring, verified routing, consent logging and model spend limits before a real rollout.

## References

- India AI Open Round 2 brief, supplied v1 archive and data README.
- [Official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) and [tool schema](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
- [Groq tool use](https://console.groq.com/docs/tool-use/overview), [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) and [Supabase Postgres connections](https://supabase.com/docs/guides/database/connecting-to-postgres).
- OWASP guidance on [password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).
