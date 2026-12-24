"""Pure land warning lifecycle. The city page has no CAP update/cancel references.

Use the report fragment when it survives a revision. Otherwise match a unique
hazard from the structured headline within the same product, ECCC site and
selected place. Never resolve a tie by row order. Seed each episode with the
first observed revision, so a later warning after a matched end has a new ID.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import json
import re
from urllib.parse import urlsplit

from wxc.citypage import ALERTS_FILE_MAX_AGE_MIN, ALERTS_STALE_AFTER_MIN, FUTURE_SKEW_S, _unix

RANK = {"yellow": 1, "orange": 2, "red": 3}
PRODUCT = "public city page alerts"


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def fresh(place, block, now):
    cfg = place.get("eccc_city_forecast")
    if not cfg:
        return False
    if not isinstance(block, dict) or block.get("check_verified") is not True or block.get("stale") is not False:
        return False
    # The site code names the city page. site_name is ECCC's own wording ("Ottawa" for s0000430, not our config's name).
    if (block.get("product") != PRODUCT or block.get("site") != cfg["site"]
            or not all(isinstance(block.get(k), list) for k in ("events", "ended"))):
        return False
    for key, minutes in (("checked_at", ALERTS_STALE_AFTER_MIN), ("file_sent_at", ALERTS_FILE_MAX_AGE_MIN)):
        t = _unix(block.get(key))
        if t is None or not -FUTURE_SKEW_S <= now - t <= minutes * 60:
            return False
    return True


def _identity(event):
    # Only an ECCC bulletin fragment can identify an event. City-wide report
    # URLs (including their area query) commonly cover several warnings.
    url = urlsplit(event.get("url") or "")
    anchor = url.geturl() if url.scheme == "https" and url.hostname == "weather.gc.ca" and url.fragment else ""
    match = re.search(r"\bWARNING\s*[-:]\s*(.+)$", event["description"], re.I)
    hazard = " ".join(match[1].casefold().split()) if match else ""
    if (event.get("type") or "").lower() == "ended":
        hazard = hazard.removesuffix(" ended")  # ECCC sends "YELLOW WARNING - WIND ENDED", with no fragment
    return anchor, hazard


def _other(anchor, hazard, item):
    """Another bulletin number and another hazard: not a revision of this incident."""
    return bool(anchor and item["anchor"] and anchor != item["anchor"] and hazard != item["hazard"])


def advance(ledger, place, block, now):
    """Return a replacement ledger and new immutable transition payloads."""
    if not fresh(place, block, now):
        return ledger, []
    pid = place["id"]
    prior = ledger.get(pid)
    checked, sent = (_unix(block[k]) for k in ("checked_at", "file_sent_at"))
    if prior and (checked <= prior["checked"] or sent < prior["file"]):
        return ledger, []
    state = deepcopy(prior["incidents"]) if prior else {}
    rows = []
    # Ends first: a warning with its own bulletin number is then never taken for the one that ended.
    for field, kind in (("ended", "ended"), ("events", "warning")):
        for e in block[field]:
            issue = _unix(e.get("issued_at"))
            if (e.get("type") or "").lower() != kind or not e.get("description") or issue is None or issue > now:
                continue
            expiry = _unix(e.get("expires_at"))
            if expiry is not None and expiry <= now:
                continue
            anchor, hazard = _identity(e)
            if anchor or hazard:
                rows.append((e, kind, anchor, hazard))

    anchors = Counter(row[2] for row in rows)
    hazards = Counter((row[1], row[3]) for row in rows)
    listed = {row[2] for row in rows if row[1] == "warning" and row[2]}
    issues = Counter((row[3], row[0]["issued_at"]) for row in rows)
    # Keep unresolved bootstrap rows as silent baselines if a later check
    # distinguishes them. They must never emerge as newly issued warnings.
    baselines = list(prior.get("baselines", [])) if prior else []
    # Match against the previous snapshot only. An explicit end cannot
    # accidentally close an incident created by a neighbour in this snapshot.
    old = prior["incidents"] if prior else {}
    current = {}
    notices = []
    matches = []
    new_rows = []
    ending = set()
    for event, kind, anchor, hazard in rows:
        issue = _unix(event["issued_at"])
        candidates = {key: item for key, item in old.items() if not item["ended"]}
        if kind == "ended":
            previous = [key for key, item in old.items() if item.get("end_revision") == digest(event)]
            if previous:
                key = previous[0]
                current[key] = {"level": old[key]["level"], "ended": True, "revision": digest(event),
                                "expires": event.get("expires_at")}
                continue
            # A generic headline cannot cancel a historical incident that
            # dropped out of recent checks, or one still listed or reissued since.
            # A matching bulletin anchor is stronger.
            candidates = {k: v for k, v in candidates.items() if (anchor and anchor == v["anchor"]) or
                          (v["anchor"] not in listed and issue >= v["issue"] and
                           now - v["last_seen"] <= ALERTS_STALE_AFTER_MIN * 60 and
                           (v["expiry"] is None or issue <= v["expiry"]))}
        else:
            # Expiry plus verified absence can separate two episodes. A
            # continuously listed report can have its expiry extended silently.
            candidates = {k: v for k, v in candidates.items() if k in prior["current"] or
                          v["expiry"] is None or issue <= v["expiry"] or (anchor and anchor == v["anchor"])}
            candidates = {k: v for k, v in candidates.items()
                          if not (k in ending and anchor and v["anchor"] and anchor != v["anchor"])}
        exact = [key for key, item in candidates.items() if anchor and item["anchor"] == anchor]
        similar = [key for key, item in candidates.items() if hazard and item["hazard"] == hazard]
        row = (event, kind, anchor, hazard)
        same_issue = [k for k in similar if candidates[k]["issue"] == issue]
        unique_issue = bool(hazard) and issues[hazard, event["issued_at"]] == 1
        if len(exact) == 1 and anchors[anchor] == 1:
            matches.append((exact[0], row))
        elif len(similar) == 1 and hazards[kind, hazard] == 1:
            matches.append((similar[0], row))
        elif len(same_issue) == 1 and unique_issue:
            matches.append((same_issue[0], row))
        elif kind == "warning":
            if hazards[kind, hazard] > 1 and (not anchor or anchors[anchor] != 1) and not unique_issue:
                if not prior:
                    baselines.append({"hazard": hazard, "anchor": anchor, "expiry": _unix(event.get("expires_at")),
                                      "rank": RANK.get((event.get("colour") or "").lower(), 0)})
                continue
            new_rows.append((row, candidates))
        if kind == "ended" and matches and matches[-1][1] is row:
            ending.add(matches[-1][0])

    counts = Counter(key for key, _ in matches)
    assigned = {key for key, count in counts.items() if count == 1}
    work = [(k, row) for k, row in matches if k in assigned]
    for row, candidates in new_rows:
        event, _, anchor, hazard = row
        # A simultaneous disappearance and rename/re-link may be a revision.
        # Without a positive match we can neither send it nor end its predecessor.
        if any(k not in assigned and not _other(anchor, hazard, v) for k, v in candidates.items()):
            continue
        if any(v["ended"] and v["issue"] >= _unix(event["issued_at"]) and
               (anchor and v["anchor"] == anchor or hazard and v["hazard"] == hazard) for v in old.values()):
            continue
        work.append((None, row))

    for key, (event, kind, anchor, hazard) in work:
        issue = _unix(event["issued_at"])
        level = (event.get("colour") or "").lower()
        rank = RANK.get(level, 0)
        if key is None:
            key = digest(PRODUCT, block["site"], block["site_name"], pid, anchor, hazard, event["issued_at"])
            if key in state:
                continue
            state[key] = {"peak": rank, "level": level, "ended": False}
            inherited = [v["rank"] for v in baselines if (v["expiry"] is None or issue <= v["expiry"])
                         and ((anchor and anchor == v["anchor"]) or (hazard and hazard == v["hazard"]))]
            transition = None if inherited else "new"
            state[key]["peak"] = max([rank, *inherited])
        else:
            item = state[key]
            if issue < item["issue"] or key in current:
                continue
            transition = None
            if kind == "ended":
                transition = "ended"
                level = item["level"]
                item["ended"] = True
                item["end_revision"] = digest(event)
            elif rank > item["peak"] > 0:
                transition = "upgrade"
            if kind != "ended":
                item["peak"] = max(item["peak"], rank)
                item["level"] = level
        item = state[key]
        item.update(anchor=anchor or item.get("anchor", ""), hazard=hazard or item.get("hazard", ""), issue=issue,
                    expiry=_unix(event.get("expires_at")), last_seen=checked)
        current[key] = {"level": level, "ended": item["ended"], "revision": digest(event),
                        "expires": event.get("expires_at")}
        if transition and prior:
            notices.append({"key": digest(key, transition, level), "incident": key, "revision": digest(event),
                            "placeID": pid,
                            "placeName": place["name"], "kind": transition, "level": level,
                            "headline": event["description"], "area": block["site_name"],
                            "issuedAt": event["issued_at"], "expiresAt": event.get("expires_at") or "",
                            "sourceURL": event.get("url") or block.get("page_url", ""), "test": 0})
    return {**ledger, pid: {"checked": checked, "file": sent, "snapshot": digest(block), "incidents": state,
                            "current": current, "baselines": baselines}}, notices
