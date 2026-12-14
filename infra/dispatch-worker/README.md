# Dispatch Worker (`wxc-dispatch`)

A Cloudflare Worker (Workers Free plan) that starts the GitHub workflows on time (`docs/HOSTING.md`, "What starts the runs") and polls MSC GeoMet OGC API `weather-alerts` every minute to dispatch `.github/workflows/alerts.yml` within minutes of an Environment Canada alert change (`docs/research/FAST_ALERTS.md`). It only starts runs; GitHub Actions stays the only writer of the `data` branch and Pages. This folder is the source of truth for the deployed Worker (since 28 Nov 2026).

## What it does
- Cron trigger every 1 minute (`* * * * *`).
- **Scheduled slots** (UTC, in `worker.js`), checked on every 5-minute mark and on each slot's exact minute: `refresh.yml` at minute 10 of every hour; `nightly.yml` at 09:52 and 15:52; `now.yml` at minute 55 of every hour (10-minute retry window; 45-minute retry window for refresh and nightly).
- For each scheduled slot it asks the Actions API whether a run of that workflow started since 5 minutes before the slot (any event: Worker, GitHub cron, manual). If none has, it sends `workflow_dispatch` on `main`.
- **Fast alerts change detector** (added 14 Dec 2026): on every 1-minute tick, fetches `https://api.weather.gc.ca/collections/weather-alerts/items?f=json&skipGeometry=true&limit=100&bbox=...` for each of the 8 unique ECCC sites in `config/places.json` (11,520 requests/day, 13.3% of MSC's 86,400/day threshold; meaningful User-Agent; no `no-cache` headers; zero Datamart directory listings). Computes a canonical SHA-256 hash per site and compares against a single KV key (`alerts-state-v1` in namespace binding `ALERTS_STATE`: 1 KV read/min = 1,440/day; KV write only when a site changes and only after GitHub accepts the `alerts.yml` dispatch). If a site fetch fails transiently, its prior hash is kept so an outage never causes spurious dispatches.
- No public address: no `workers.dev` route and no preview URLs (`wrangler.jsonc`). The `fetch` handler answers 404.

## The secret and KV binding
- `GH_TOKEN`: a fine-grained GitHub personal access token for this repository only, with repository permission Actions: read and write (Metadata: read is added by GitHub). Nothing else. Covers `refresh.yml`, `now.yml`, `nightly.yml` and `alerts.yml`.
- It lives only as the Worker's encrypted secret in Cloudflare. Never in this repo, a workflow, a GitHub secret, or a local file.
- `wrangler deploy` keeps existing secrets (`keep_bindings: secret_text`), so deploying code does not touch it.
- To replace it (for example when it expires): `npx wrangler secret put GH_TOKEN` in this folder and paste the new token at the prompt.
- `ALERTS_STATE`: a Workers KV namespace (Free plan: 100,000 reads/day, 1,000 writes/day, 1 GB storage). If `ALERTS_STATE` is not bound yet, the Worker logs a warning and continues running the scheduled slots without crashing.

## Tests
Run the unit tests locally with Node (no network, no Cloudflare account needed):
```bash
node --test infra/dispatch-worker/worker.test.mjs
```

## Deploy (for the lead)
Do not commit `.wrangler/` or real Cloudflare account/namespace IDs if keeping identifiers out of the public repo (add `wrangler.local.jsonc` to `.gitignore` or pass bindings via dashboard).

1. `cd infra/dispatch-worker`
2. Log in with Workers and KV permissions:
   ```bash
   npx wrangler login --scopes account:read user:read workers_scripts:write workers_kv:write
   ```
3. Create the KV namespace once (skip if already created) and note the returned `id`:
   ```bash
   npx wrangler kv namespace create ALERTS_STATE
   ```
4. Bind `ALERTS_STATE` to `wxc-dispatch` in one of two ways:
   - **Option A (Cloudflare dashboard, keeps namespace ID out of git):** Workers & Pages > `wxc-dispatch` > Settings > Bindings > Add > KV namespace > Variable name `ALERTS_STATE` > select the namespace created in step 3.
   - **Option B (local untracked config):** copy `wrangler.jsonc` to an untracked `wrangler.local.jsonc`, uncomment `"kv_namespaces"` with the namespace `id`, and pass `-c wrangler.local.jsonc` to the commands below.
5. Check without uploading:
   ```bash
   npx wrangler deploy --dry-run
   ```
6. Deploy:
   ```bash
   npx wrangler deploy
   ```
   (If using Option A, verify in the dashboard that the `ALERTS_STATE` KV binding stays attached, or pass `--keep-vars` / re-attach if Wrangler resets unbound KV bindings; Option B with an untracked `wrangler.local.jsonc` avoids any reset.)
7. Verify in Cloudflare dashboard (`Workers & Pages > wxc-dispatch > Settings`):
   - `workers.dev` and preview URLs are still disabled.
   - Cron trigger is `* * * * *`.
   - Secret `GH_TOKEN` and KV binding `ALERTS_STATE` are both present.
   - Logs show `tick <time> dispatched: ... alertChanges: none alertFailures: none` every minute.

## Checks
- Logs: Cloudflare dashboard, `wxc-dispatch`, Logs (each tick logs `tick <time> dispatched: <workflows or none> alertChanges: <sites or none> alertFailures: <sites or none>`). Last 100 cron runs: Settings > Trigger Events.
- KV state: `npx wrangler kv key get alerts-state-v1 --binding ALERTS_STATE --remote` (or Cloudflare dashboard > Storage & Databases > KV).
- On GitHub: Actions tab, `Fast alerts` runs with event `workflow_dispatch` within 1 to 2 minutes of an ECCC alert change.

## Changes
- 26 Nov 2026: first deployed from the dashboard editor (refresh and nightly slots).
- 28 Nov 2026: source moved here; `now.yml` slot at minute 55 with a 10-minute retry; hourly slots keep retries across the top of the hour (`lastSlot`).
- 14 Dec 2026: cron changed to `* * * * *`; added 1-minute MSC GeoMet `weather-alerts` change detector with per-site SHA-256 fingerprints in `ALERTS_STATE` KV and `alerts.yml` dispatch; added `worker.test.mjs` unit tests.
