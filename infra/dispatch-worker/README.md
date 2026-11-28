# Dispatch Worker (`wxc-dispatch`)

A Cloudflare Worker (Workers Free plan) that starts the GitHub workflows on time, because GitHub's own schedule is best effort (`docs/HOSTING.md`, "What starts the runs"). It only starts runs; GitHub Actions stays the only writer of the `data` branch and Pages. This folder is the source of truth for the deployed Worker (since 28 Nov 2026).

## What it does
- Cron trigger every 5 minutes (`*/5 * * * *`).
- Slots (UTC, in `worker.js`): `refresh.yml` at minute 10 of every hour; `nightly.yml` at 09:52 and 15:52; `now.yml` at minute 55 of every hour (added 28 Nov 2026).
- For each slot it asks the Actions API whether a run of that workflow started since 5 minutes before the slot (any event: Worker, GitHub cron, manual). If none has, it sends `workflow_dispatch` on `main`. It keeps checking for 45 minutes after the slot (`now.yml`: 10 minutes, so it gives up before the hourly refresh at minute 10).
- Ticks fall on multiples of 5 minutes, so the 09:52 and 15:52 slots are first tried at 09:55 and 15:55.
- No public address: no `workers.dev` route and no preview URLs (`wrangler.jsonc`). The `fetch` handler answers 404.

## The secret
- `GH_TOKEN`: a fine-grained GitHub personal access token for this repository only, with repository permission Actions: read and write (Metadata: read is added by GitHub). Nothing else.
- It lives only as the Worker's encrypted secret in Cloudflare. Never in this repo, a workflow, a GitHub secret, or a local file.
- `wrangler deploy` keeps existing secrets (it sends `keep_bindings: secret_text`), so deploying code does not touch it.
- To replace it (for example when it expires): `npx wrangler secret put GH_TOKEN` in this folder and paste the new token at the prompt.

## Deploy
1. `cd infra/dispatch-worker`
2. `npx wrangler login --scopes account:read user:read workers_scripts:write` (approve in the browser; the token stays in wrangler's own config on that machine).
3. Check without uploading: `npx wrangler deploy --dry-run`
4. `npx wrangler deploy`
5. Check: workers.dev and preview URLs still off, the cron still `*/5 * * * *`, the `GH_TOKEN` binding still there (Cloudflare dashboard: Workers & Pages, `wxc-dispatch`, Settings; or the API's `workers/scripts/wxc-dispatch/subdomain`, `/schedules` and `/settings`).

No account id is stored here: wrangler uses the logged-in account. Never commit `.wrangler/` (git-ignored).

## Checks
- Logs: Cloudflare dashboard, `wxc-dispatch`, Logs (each tick logs `tick <time> dispatched: <workflows or none>`). The last 100 cron runs: Settings, Trigger Events.
- On GitHub: Actions tab, the workflow's runs with event `workflow_dispatch` at the slot time.

## Changes
- 26 Nov 2026: first deployed from the dashboard editor (refresh and nightly slots).
- 28 Nov 2026: source moved here; `now.yml` slot at minute 55 with a 10-minute retry; hourly slots now keep their retries across the top of the hour (`lastSlot`). Checked by simulating a day of ticks against the old code: the refresh and nightly slots dispatch at the same ticks as before.
