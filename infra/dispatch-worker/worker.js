// Weather Consensus run trigger (Cloudflare Worker, cron every 5 min).
// Dispatches the GitHub workflows on time because GitHub's own schedule is
// best effort. GitHub cron stays as backup. Token is the GH_TOKEN secret.
// Source of truth: infra/dispatch-worker/ in the repo (README.md there).
const REPO = 'deirdeezy/weather-consensus';
// UTC times; hour null = every hour; retry = minutes after the slot to keep
// trying (default 45)
const SLOTS = [
{ wf: 'refresh.yml', hour: null, min: 10 },
{ wf: 'nightly.yml', hour: 9, min: 52 },
{ wf: 'nightly.yml', hour: 15, min: 52 },
// light "now only" run (28 Nov 2026): by minute 55 the Province's air station
// file has the hour just ended; stop retrying by minute 05, before the
// hourly refresh at minute 10 takes over
{ wf: 'now.yml', hour: null, min: 55, retry: 10 },
];

async function gh(env, path, init = {}) {
const headers = { Authorization: 'Bearer ' + env.GH_TOKEN, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'weather-consensus-dispatch' };
if (init.body) headers['Content-Type'] = 'application/json';
const r = await fetch('https://api.github.com/repos/' + REPO + path, { ...init, headers });
if (!r.ok) throw new Error(path + ' -> HTTP ' + r.status);
return r;
}

async function ranSince(env, wf, t) {
const q = '?per_page=1&created=' + encodeURIComponent('>=' + t.toISOString().slice(0, 19) + 'Z');
const j = await (await gh(env, '/actions/workflows/' + wf + '/runs' + q)).json();
return j.total_count > 0;
}

// The newest slot time at or before now, or null. An hourly slot whose minute
// has not come yet this hour is last hour's (so a slot late in the hour keeps
// its retries across the top of the hour).
export function lastSlot(s, now) {
const slot = new Date(now);
slot.setUTCMinutes(s.min, 0, 0);
if (slot.getTime() > now.getTime()) {
if (s.hour !== null) return null;
slot.setTime(slot.getTime() - 3600000);
}
if (s.hour !== null && slot.getUTCHours() !== s.hour) return null;
return slot;
}

export async function tick(env, now) {
const done = [];
for (const s of SLOTS) {
const slot = lastSlot(s, now);
if (!slot) continue;
// only retry within the slot's window (45 min unless set)
if (now.getTime() - slot.getTime() > (s.retry ?? 45) * 60000) continue;
// skip if any run (ours, GitHub cron or manual) started since 5 min before the slot
if (await ranSince(env, s.wf, new Date(slot.getTime() - 5 * 60000))) continue;
await gh(env, '/actions/workflows/' + s.wf + '/dispatches', { method: 'POST', body: JSON.stringify({ ref: 'main' }) });
done.push(s.wf);
}
console.log('tick', now.toISOString(), 'dispatched:', done.join(',') || 'none');
}

export default {
async scheduled(event, env, ctx) {
await tick(env, new Date(event.scheduledTime));
},
async fetch() {
return new Response('Not found', { status: 404 });
},
};
