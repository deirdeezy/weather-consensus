"""Compare the published land alerts and checkpoint a development push outbox."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from wxc import places
from wxc.citypage import _unix, load_alerts
from wxc.push.cloudkit import Writer
from wxc.push.transitions import advance, digest, fresh

CONFIG = ("CLOUDKIT_CONTAINER", "CLOUDKIT_ENVIRONMENT", "CLOUDKIT_PRIVATE_KEY", "CLOUDKIT_KEY_ID")
STATE = "warning-push.json"


def checkpoint():
    env = {k: v for k, v in os.environ.items() if k not in CONFIG}
    subprocess.run(["bash", "backend/ci/save_data.sh", "Save warning push state"], check=True, env=env, cwd=ROOT)
    # A previous interrupted git push can leave an already-committed local
    # queue. save_data treats a clean index as success, so check its upstream.
    branch = env.get("DATA_BRANCH", "data")
    git = ["git", "-C", str(ROOT / "data/store"), "rev-parse"]
    if subprocess.check_output([*git, "HEAD"], env=env) != subprocess.check_output(
        [*git, f"refs/remotes/origin/{branch}"], env=env
    ):
        raise RuntimeError("warning state has not reached the data branch")


def run(store, public, selected, env, *, save=lambda: None, writer=Writer, clock=time.time, from_store=False):
    path = store / STATE
    state = json.loads(path.read_text()) if path.exists() else {"ledger": {}, "outbox": {}}
    before = json.dumps(state, sort_keys=True)
    live = (env.get("PUSH_SEND") == "1" and all(env.get(k) for k in CONFIG)
            and env["CLOUDKIT_ENVIRONMENT"] == "development")
    if env.get("PUSH_SEND") == "1" and not live:
        print("::warning::Development push configuration incomplete or invalid. Running in shadow mode.")
    blocks = {}
    now = clock()
    for place in selected:
        pid = place["id"]
        if from_store:
            # Same bound city-page file and receipt used by the successful publish.
            # The parent workflow holds the shared data-branch queue until this job ends.
            block = load_alerts(store, place, now)
        else:
            file = public / f"{pid}.json"
            if not file.is_file():
                continue
            published = json.loads(file.read_text())
            if published.get("place", {}).get("id") != pid:
                continue
            block = published.get("alerts")
        state["ledger"], changes = advance(state["ledger"], place, block, now)
        if fresh(place, block, now) and state["ledger"][pid]["snapshot"] == digest(block):
            blocks[pid] = (place, block)
        for n in changes:
            print(f"warning push {'queued' if live else 'shadow'} {pid} {n['kind']} {n['level']} {n['key']}")
            if live:
                state["outbox"][n["key"]] = n

    def eligible(n):
        pid = n["placeID"]
        t = clock()
        if pid not in blocks or not fresh(*blocks[pid], t):
            return False
        item = state["ledger"][pid]["current"].get(n["incident"])
        return (item is not None and item["revision"] == n["revision"]
                and item["ended"] == (n["kind"] == "ended") and item["level"] == n["level"]
                and all(not exp or _unix(exp) > t for exp in (n["expiresAt"], item["expires"])))

    def updated(n):
        """A queued push whose warning ECCC has reissued since, with what the page says now. None when
        that warning is no longer in effect, or an upgrade's colour went down again."""
        place, block = blocks[n["placeID"]]
        item = state["ledger"][place["id"]]["current"].get(n["incident"])
        if n["kind"] == "ended" or item is None or item["ended"] or n["kind"] == "upgrade" and item["level"] != n["level"]:
            return None
        event = next((e for e in block["events"] if digest(e) == item["revision"]), None)
        if event is None or any(x["incident"] == n["incident"] and x is not n for x in state["outbox"].values()):
            return None
        return {**n, "key": digest(n["incident"], n["kind"], item["level"]), "revision": item["revision"],
                "level": item["level"], "headline": event["description"], "issuedAt": event["issued_at"],
                "expiresAt": event.get("expires_at") or "", "sourceURL": event.get("url") or block.get("page_url", "")}

    def persist():
        store.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, sort_keys=True) + "\n")
        tmp.replace(path)
        save()

    outbox = state["outbox"]
    for k, n in list(outbox.items()):
        # Only a verified check can say a queued warning is over or has changed: until then it waits, unsent.
        if n["placeID"] in blocks and not eligible(n):
            new = updated(n)
            del outbox[k]
            if new and eligible(new):
                outbox[new["key"]] = new
    ready = [n for n in outbox.values() if n.get("retryAt", 0) <= now and eligible(n)] if live else []
    if json.dumps(state, sort_keys=True) != before or ready:
        persist()  # The data branch must acknowledge the queue before the first create.
    if ready:
        client = writer(env)
        confirmed = client.send(ready, eligible)
        if len(confirmed) != len(ready):
            print(f"::warning::CloudKit confirmed {len(confirmed)} of {len(ready)} warning records")
        for k in confirmed:
            notice = outbox.pop(k)
            incident = state["ledger"][notice["placeID"]]["incidents"][notice["incident"]]
            incident.setdefault("confirmed", {})[k] = int(clock())
        for k, deadline in client.retry_at.items():
            outbox[k]["retryAt"] = deadline
        if confirmed or client.retry_at:
            persist()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save-data", action="store_true", help="checkpoint on the data branch")
    parser.add_argument("--from-store", action="store_true", help="use the published city-page receipts")
    args = parser.parse_args(argv)
    try:
        run(ROOT / "data/store", ROOT / "public", places.selected(), os.environ,
            save=checkpoint if args.save_data else lambda: None, from_store=args.from_store)
    except Exception as error:
        # Exception messages can include headers, URLs or a response from a service.
        print(f"::warning::Warning push did not finish ({type(error).__name__})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
