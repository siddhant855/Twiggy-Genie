# One service for Genie, FastAPI and MCP

The root Dockerfile compiles the web app in a Node build stage. The Python stage serves the built assets, API and MCP at one HTTPS origin. The runtime connects to an already seeded Supabase project. No local dataset, keys, development server or frontend host is needed in production. Set the server secrets in the hosting dashboard.

## Deploy from a local release

1. Use the clean release directory with Dockerfile at its root. Keep all .env files outside the upload. The example template has no secrets.
2. In Railway create an empty project and an empty service. Check account limits, trial expiry and billing before deploying. Set DATABASE_URL to the encoded Supabase session pooler connection with TLS, JWT_SECRET to a new long random value, GROQ_API_KEY to the server key, GROQ_MODEL to openai/gpt-oss-120b and PORT to 8000. Provision a public domain targeting port 8000. Set MCP_HOSTS to the public hostname followed by ,localhost,127.0.0.1 and WEB_ORIGINS to the HTTPS origin. Keep the default 30 second simulation step and 300 second confirmation lifetime. Select /health as the health check.
3. Install the [Railway CLI](https://docs.railway.com/cli) and run the following from the clean release directory. Link the correct project and service. The upload sends the full application to your hosting account.

```powershell
railway.cmd login
railway.cmd link
railway.cmd up
```

4. Check the homepage and /health from a private browser window. Run the following from the full checkout with dependencies installed. This exercises the live API, MCP SDK and Groq path with simulated profiles and orders. Only target your own service.

```powershell
python -m scripts.live_check https://YOUR-HOST
```

A custom hostname must be added to MCP_HOSTS and WEB_ORIGINS. Set a strong unique signing secret per deployment. The server uses one worker and connects back to /mcp on the same PORT. The Docker build uses deployment.lock for the Linux Python dependencies and npm ci for the web client.

## Alternative hosting

Render can deploy the same Dockerfile from a linked repository. The Vercel instructions below only apply when hosting the frontend separately.

## 1. Supabase PostgreSQL

1. Create a dedicated project. In **Connect** select the PostgreSQL **Session pooler** URI on port 5432. Replace the database password placeholder with its URL-encoded value. A project URL or an anon key is not a database connection string.
2. Use TLS. The local setup script adds sslmode=require for a remote URL without that parameter. For certificate verification install the provider CA and use sslmode=verify-full where supported. Never add the database secret to Vercel.
3. Run the data importer, then `python -m scripts.seed` on your own machine with this URI. This creates the twiggy schema and loads the two catalogue tables in one transaction. Repeating the seed restores official catalogue rows and preserves accounts and orders.
4. Keep twiggy outside the exposed Data API schemas. No browser needs direct database access. For deployment use a dedicated database role restricted to USAGE on twiggy, SELECT on restaurants/dishes and SELECT, INSERT, UPDATE and DELETE on the application state tables. Keep the schema owner for migrations. Review the optional role grant template below with your database administrator.
5. Check the counts from the Supabase SQL editor.

```sql
select count(*) from twiggy.restaurants;
select count(*) from twiggy.dishes;
select city, count(*) filter (where is_open) as open_count
from twiggy.restaurants group by city order by city;
```

The optional grants assume you have separately created a login role called twiggy_runtime with a privately managed password.

```sql
grant usage on schema twiggy to twiggy_runtime;
grant select on twiggy.restaurants, twiggy.dishes to twiggy_runtime;
grant select, insert, update, delete on twiggy.accounts, twiggy.sessions,
  twiggy.carts, twiggy.previews, twiggy.orders, twiggy.invites to twiggy_runtime;
```

PostgreSQL row locks on the menu also require update privilege on at least one column of each locked relation. The service uses FOR SHARE for price and availability stability. Grant an appropriate column privilege to this role or use a reviewed stored procedure to perform those locked reads.

```sql
grant update (rating) on twiggy.restaurants, twiggy.dishes to twiggy_runtime;
```

## 2. Render backend

- Connect the final GitHub repo as a Web Service using Docker at the repository root. The supplied Dockerfile binds to 0.0.0.0 and Render's PORT. Run a single worker. Health check is /health. The optional render.yaml is a Blueprint alternative. Select your preferred plan explicitly.
- Set DATABASE_URL, a new JWT_SECRET from a secure generator, GROQ_API_KEY, GROQ_MODEL and WEB_ORIGINS in Render's environment. Each value goes into its own field without enclosing quotes. Never upload .env. Use an initial exact trusted origin and replace it with the frontend URL once Vercel is ready.
- Keep ORDER_STEP_SECONDS=30 and PREVIEW_TTL_SECONDS=300. Do not override the platform PORT. For a custom domain set MCP_HOSTS to include its hostname as well as localhost and 127.0.0.1. The default Render hostname is detected via RENDER_EXTERNAL_HOSTNAME. Only add exact, trusted Inspector origins to MCP_ORIGINS.
- Visit https://YOUR-API.onrender.com/health and /docs. Health must report 120 restaurants and 3000 dishes. If the service cannot connect, check TLS, URI encoding, database permissions, IP restrictions, Supabase availability and the seed.
- The image needs no ZIP or eval inputs. The API reads live state from PostgreSQL. Keep the separate Day 1 local catalogue explorer outside this deployment.

## 3. Vercel frontend

- Import the repository into Vercel, choose frontend as the root directory and Vite as the framework. Build with npm run build and use dist as output. Select Node 22.12+ or a compatible newer LTS.
- Add only VITE_API_BASE_URL with the exact HTTPS Render origin, without /api or a trailing slash. Rebuild the frontend after changing this value.
- Copy the deployed Vercel origin into Render WEB_ORIGINS, such as https://YOUR-APP.vercel.app. Apply the new environment and wait for a healthy backend. CORS origins include the protocol and no paths. The frontend uses fetch with explicit bearer headers. No cross-site cookies are required.

## 4. Final checks

Use a new incognito session, create a disposable demo profile and send the main example. Observe the tool trace and cart, edit the quantity, decline once, review and explicitly approve. Verify status pushes and cancellation. Try a group invitation in another profile in the same city. Verify the sign-up/login path using a private test password.

From your local active environment run the following after substituting the real backend origin.

```bash
python -m scripts.mcp_smoke --base-url https://YOUR-API.onrender.com
python -m scripts.chat_smoke --base-url https://YOUR-API.onrender.com
```

Then connect Inspector directly to the same backend at /mcp, with a fresh token. Repeat one request after a backend restart. Check that no credentials, invitation URLs, confirmation IDs or private messages appear in screenshots. Put the verified URLs and screenshots in the README and submission form. Keep the original five-day history. If deployment has a cold start, open and check health before the demonstration.

## Provider references

[Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Render web services](https://render.com/docs/web-services) · [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite) · [Groq tool use](https://console.groq.com/docs/tool-use/overview)
