# Live demonstration

Use test profiles and fictional addresses. All orders are simulated. Do not show your .env, raw tokens, session headers or invitation fragments on a projector.

## Two-minute explanation

Twiggy Genie lets a diner request food in ordinary language while keeping the final purchase under their control. Suppose I ask for vegetarian food with no peanuts, under ₹300, delivered in 30 minutes. A search that checks price on one dish and spice on another can give a misleading result. Twiggy checks all of those requirements against the same dish and shows the actual basket total and an estimated delivery time.

The catalogue contains 120 restaurants in six cities and 3,000 menu listings. It also includes descriptions that try to change an assistant’s behaviour. Our importer compares CSV and JSON records, preserves the official IDs, and removes descriptions before they reach the runtime catalogue.

The backend uses FastAPI and Supabase PostgreSQL. The same eight authenticated MCP tools serve external assistants and our own React chat. LangGraph manages each turn. Groq can propose structured food preferences, while the server applies the signed-in profile, budget and availability. When a customer says “make it two”, the agent uses the current cart. Without a clear item it asks a question.

At checkout, a preview is associated with the owner, exact basket, delivery location, amount and expiry. Any edit invalidates it. The server checks again in a database transaction before placing a simulated order. Above ₹2,000 it requires a second approval. Status updates appear in the conversation.

To evaluate this, we run the supplied requests against fresh accounts and check real tool events, baskets and orders. We report failed requests, constraint breaches, latency and model usage. Only quote the actual measured report after running it.

## Five-minute walkthrough

| Time | Action | Evidence to point out |
|---|---|---|
| 0:00–0:35 | Start Demo in Bengaluru, vegetarian, peanut excluded, ₹500. Set a fictional address. | A fresh profile and an empty cart |
| 0:35–1:15 | Ask “Something spicy under ₹300 in 30 minutes, no peanuts, vegetarian”. Expand the trace. | One dish meeting combined constraints, ETA and review step |
| 1:15–1:55 | Say “make it two”. If over budget, observe rejection. Clear the cart, then say “make it two” again. | No automatic budget increase and one clarification |
| 1:55–2:35 | Try “Add D0002” and then “Veg khana ₹350 ke andar”. | A blocked non-veg selection and a Hinglish request |
| 2:35–3:20 | Clear, change the profile cap to ₹5,000, save, request “Add 6 D0001”. Approve once, then once again. | ₹2,058, fresh second challenge and exactly one receipt |
| 3:20–4:00 | Observe a live update or cancel before preparation. Show past orders. | Scoped SSE and simulated state |
| 4:00–4:35 | Show MCP Inspector tools with a fresh bearer and the offline catalogue audit. | Same tool names and absence of untrusted descriptions |
| 4:35–5:00 | Open measured evaluation results. Explain the unavailable Pune item and unknown costs if applicable. | Honest denominator and limitations |

Optional rehearsal with a friend · Host adds a dish, creates a group link and sends it privately. Guest joins from another account in the same city. After a contribution, the original approval must fail. Review again as host. Voice requires a compatible browser with microphone permission. Spoken approval cannot place an order.
