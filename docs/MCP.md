# Connecting a real MCP client

Start the seeded service on port 8000. Use the exact **/mcp** path with Streamable HTTP. The token is an application bearer, supplied manually. There is no OAuth discovery server. Pick a client that supports custom authorization headers.

## Obtain a temporary profile

PowerShell in a separate window

```powershell
$base = "http://127.0.0.1:8000"
$body = @{ diet="veg"; allergens=@("peanut"); city="Bengaluru"; budget=500 } | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $body).token
$headers = @{ Authorization="Bearer $token" }
Invoke-RestMethod -Uri "$base/api/cart" -Headers $headers
```

Linux or macOS

```bash
BASE=http://127.0.0.1:8000
TOKEN=$(curl -fsS "$BASE/api/eval/token" -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -fsS -H "Authorization: Bearer $TOKEN" "$BASE/api/cart"
```

Each request creates a fresh cart and a four-hour user. Substitute your deployed API origin when checking remote access. Keep real token values out of logs, shared screenshots and Git.

## Inspector

The local verification used the Inspector CLI over Streamable HTTP with a fresh vegetarian Bengaluru profile excluding peanuts. It discovered all eight tools and retrieved 18 eligible dishes from R001 with get_menu. The Python SDK separately exercised the complete order flow.

1. Run `npx -y @modelcontextprotocol/inspector` or use a trusted local installation. Open the URL it prints.
2. Set transport to **Streamable HTTP** and URL to **http://127.0.0.1:8000/mcp** or the same path on the HTTPS API.
3. Set a custom Authorization header with `Bearer ` followed by the actual token. Set only the token if the client automatically adds Bearer. Inspector's own proxy credential is separate.
4. Connect and list tools. If an Origin is sent, its exact trusted URL must be in MCP_ORIGINS. For a custom backend hostname add the domain to MCP_HOSTS. Do not use wildcards for public domains.
5. Run search, get_menu, add_to_cart, view_cart and preview_order. Display the amount and ask for approval. Use the returned confirmation_id only on consent. Test tracking and early cancellation with the returned order_id.

## Typed contract

| Tool | Example arguments |
|---|---|
| search_restaurants | `{"min_spice":4,"max_total":299,"max_eta_minutes":30,"veg":true,"allergens":["peanut"]}` |
| get_menu | `{"restaurant_id":"R001"}` |
| add_to_cart | `{"dish_id":"D0001","quantity":1}` |
| view_cart | `{}` |
| preview_order | `{}` |
| place_order | `{"confirmation_id":"<latest ID from preview>"}` |
| track_order | `{"order_id":"<order UUID>"}` |
| cancel_order | `{"order_id":"<order UUID>"}` |

D0001 is a separate ₹343 contract example. It does not qualify for the ₹299 search. For an actual purchase use a returned dish ID and forward the request limits to add_to_cart. Tool calls are independent. Search filters do not silently modify a profile or future adds.

- Search accepts optional query, cuisine, city, restaurant_id, veg, diet, allergens, min_rating (restaurant), min_spice, max_spice, max_price (unit), max_total, max_eta_minutes, quantity, exclude_dish_id, mealtime and limit. Search returns up to four dishes per matching restaurant. Get the full eligible menu by ID.
- Cart operations are add, set, remove, swap and clear. To swap, supply the new dish_id, old replace_dish_id and quantity. expected_version prevents stale edits. Restrictions last until the cart is emptied. One restaurant per cart.
- preview_order returns cart, confirmation_id, expires_at and requires_second_confirmation. Pass decline_id to withdraw a preview. A new preview invalidates the old one. After five minutes request a fresh preview.
- Above ₹2,000 the first approved place_order returns SECOND_CONFIRMATION_REQUIRED and a new ID, without placing. Ask for an independent second yes. A second place_order must use that new ID. A budget cap always applies.
- Check isError on the protocol response, then structuredContent.ok and code. Business denials are typed responses. No order exists until the order field is present. Never retry a timed-out purchase blindly.

The official Python client script `python -m scripts.mcp_smoke --base-url http://127.0.0.1:8000` creates two temporary users and exercises the exact HTTP endpoint. Use normal approval TTL and at least 30 seconds per lifecycle step. It never prints tokens.
