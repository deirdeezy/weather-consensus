"""Land warnings: bugs found in the deep hunt of 24 Dec 2026, one test (or more) for each.

Offline only. Every warning here is SAMPLE data. Its shape (names, links, times) follows the
events saved on the data branch from 8 to 24 Dec 2026, unless a test says it is only possible.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from scripts import obs as obs_script  # noqa: E402
from scripts import push  # noqa: E402
from wxc import citypage as cp  # noqa: E402
from wxc import geomet_alerts as ga  # noqa: E402
from wxc.push.transitions import advance  # noqa: E402
from wxc.refresh import iso  # noqa: E402

T0 = int(dt.datetime(2026, 12, 14, 6, 0, tzinfo=dt.timezone.utc).timestamp())
H = 3600
REPORT = "https://weather.gc.ca/warnings/report_e.html?bcrm21"
PLACE = {"id": "kitimat", "name": "Kitimat", "lat": 54.0536, "lon": -128.6336,
         "eccc_city_forecast": {"site": "s0000756", "province": "BC", "name": "Kitimat"}}
LIVE = {"PUSH_SEND": "1", "CLOUDKIT_CONTAINER": "iCloud.example", "CLOUDKIT_ENVIRONMENT": "development",
        "CLOUDKIT_PRIVATE_KEY": "unused", "CLOUDKIT_KEY_ID": "unused"}


def quiet(*_):
    return None


def warning(hazard="SNOWFALL", at=0, until=12 * H, colour="yellow", number="9284531918118391272"):
    """An active warning as the city page sends it: the link carries the bulletin's own number."""
    return {"type": "warning", "priority": None, "colour": colour,
            "description": f"{colour.upper()} WARNING - {hazard}", "issued_at": iso(T0 + at),
            "expires_at": iso(T0 + until), "url": f"{REPORT}#{number}"}


def ended(hazard="SNOWFALL", at=0, colour="yellow"):
    """An ended warning as the city page sends it: " ENDED" after the name, no number in the link,
    listed for one hour."""
    return {"type": "ended", "priority": None, "colour": colour,
            "description": f"{colour.upper()} WARNING - {hazard} ENDED", "issued_at": iso(T0 + at),
            "expires_at": iso(T0 + at + H), "url": REPORT}


def city_name(t, site="s0000756"):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y%m%dT%H%M%S.000Z") \
        + f"_MSC_CitypageWeather_{site}_en.xml"


def save_city(store, t, warnings, place=PLACE, name=None):
    """What citypage.fetch leaves for a file sent and read at `t`: the saved file and its receipt."""
    cfg = place["eccc_city_forecast"]
    saved = {"format": cp.SAVED_FORMAT, "file": city_name(t, cfg["site"]), "fetched_at": iso(t),
             "site": cfg["site"], "name": name or cfg["name"], "issued_at": iso(t), "utc_offset_h": -8.0,
             "periods": [], "warnings": warnings, "warnings_malformed": 0}
    folder = store / place["id"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / cp.SAVED).write_text(json.dumps(saved))
    (folder / cp.CHECKED).write_text(json.dumps(cp.receipt(saved, t)))


def kinds(state, at, events=(), over=()):
    """One verified check `at` seconds after T0: (new ledger, [(kind, headline)])."""
    now = T0 + at
    saved = {"site": "s0000756", "name": "Kitimat", "file": city_name(now),
             "warnings": [*events, *over], "warnings_malformed": 0}
    block = cp.alerts_block(PLACE, saved, cp.receipt(saved, now), now)
    state, notices = advance(state, PLACE, block, now)
    return state, [(n["kind"], n["headline"]) for n in notices]


# --- 1. the way ECCC writes an ended warning ------------------------------------------

def test_an_ended_warning_as_eccc_sends_it_ends_the_incident():
    state, _ = kinds({}, 0)
    state, got = kinds(state, 60, [warning(at=30)])
    assert got == [("new", "YELLOW WARNING - SNOWFALL")]
    state, got = kinds(state, H, [], [ended(at=H - 60)])
    assert got == [("ended", "YELLOW WARNING - SNOWFALL ENDED")]
    assert [i["ended"] for i in state["kitimat"]["incidents"].values()] == [True]
    assert kinds(state, H + 600, [], [ended(at=H - 60)])[1] == []     # still listed: said once


@pytest.mark.parametrize("hazard", ["SNOWFALL", "FREEZING RAIN"])
def test_a_new_warning_after_an_ended_one_is_pushed(hazard):
    # The first warning ended early, hours before its own expiry time.
    state, _ = kinds({}, 0)
    state, _ = kinds(state, 60, [warning(at=30)])
    state, _ = kinds(state, H, [], [ended(at=H - 60)])
    fresh = warning(hazard, at=3 * H, until=18 * H, number="1142362121284658120")
    assert kinds(state, 3 * H + 60, [fresh])[1] == [("new", f"YELLOW WARNING - {hazard}")]


@pytest.mark.parametrize("hazard", ["SNOWFALL", "FREEZING RAIN"])
def test_one_ended_and_another_issued_in_the_same_file(hazard):
    state, _ = kinds({}, 0)
    state, _ = kinds(state, 60, [warning(at=30)])
    fresh = warning(hazard, at=H - 30, until=18 * H, number="1142362121284658120")
    state, got = kinds(state, H, [fresh], [ended(at=H - 60)])
    assert sorted(got) == [("ended", "YELLOW WARNING - SNOWFALL ENDED"), ("new", f"YELLOW WARNING - {hazard}")]
    assert kinds(state, H + 600, [fresh], [ended(at=H - 60)])[1] == []


def test_an_ended_row_never_ends_a_warning_that_is_still_listed():
    state, _ = kinds({}, 0)
    state, _ = kinds(state, 60, [warning(at=30)])
    state, got = kinds(state, H, [warning(at=30)], [ended(at=H - 60)])
    assert got == [] and not any(i["ended"] for i in state["kitimat"]["incidents"].values())


# --- 2. a warning whose end nobody saw blocks the next one (only possible) --------------

def test_a_warning_that_left_unseen_does_not_silence_a_different_one():
    state, _ = kinds({}, 0)
    state, _ = kinds(state, 60, [warning(at=30)])
    state, got = kinds(state, 2 * H)                       # gone, its hour as "ended" fell in an outage
    assert got == []
    other = warning("FREEZING RAIN", at=3 * H, until=18 * H, colour="red", number="1142362121284658120")
    assert kinds(state, 3 * H + 60, [other])[1] == [("new", "RED WARNING - FREEZING RAIN")]


# --- 3. Ottawa: the city page's own name is not the one in config/places.json -----------

def test_ottawa_gets_pushes_although_eccc_calls_the_site_ottawa(tmp_path, capsys):
    places = json.loads((ROOT / "config" / "places.json").read_text())["places"]
    ottawa = next(p for p in places if p["id"] == "ottawa")
    for at, events in [(0, []), (60, [warning(at=30)])]:
        save_city(tmp_path, T0 + at, events, ottawa, name="Ottawa")   # <name code="s0000430">Ottawa</name>
        push.run(tmp_path, tmp_path / "absent", [ottawa], {}, from_store=True, clock=lambda: T0 + at)
    assert "shadow ottawa new yellow" in capsys.readouterr().out


# --- 4. a queued push whose warning was updated before it could be sent ------------------

class Cloud:
    """A CloudKit writer that is down, then up; keeps what it accepted."""
    def __init__(self):
        self.up, self.sent, self.retry_at = False, [], {}

    def __call__(self, env):
        return self

    def send(self, notices, eligible):
        if not self.up:
            return set()
        ok = [n for n in notices if eligible(n)]
        self.sent += ok
        return {n["key"] for n in ok}


def push_at(store, cloud, at, events=None):
    if events is not None:
        save_city(store, T0 + at, events)
    push.run(store, store / "absent", [PLACE], LIVE, from_store=True, clock=lambda: T0 + at, writer=cloud)


def test_an_updated_warning_is_still_pushed_after_cloudkit_was_down(tmp_path):
    cloud = Cloud()
    push_at(tmp_path, cloud, 0, [])
    push_at(tmp_path, cloud, 60, [warning(at=30)])
    cloud.up = True
    update = warning(at=H, until=20 * H)                   # ECCC reissued it in the meantime
    push_at(tmp_path, cloud, H + 60, [update])
    assert [(n["kind"], n["issuedAt"], n["expiresAt"]) for n in cloud.sent] \
        == [("new", update["issued_at"], update["expires_at"])]
    push_at(tmp_path, cloud, H + 120, [update])
    assert len(cloud.sent) == 1                            # once


def test_a_queued_upgrade_survives_an_update_too(tmp_path):
    cloud = Cloud()
    cloud.up = True
    push_at(tmp_path, cloud, 0, [])
    push_at(tmp_path, cloud, 60, [warning(at=30)])
    cloud.up = False
    push_at(tmp_path, cloud, H, [warning(at=H - 60, colour="orange")])
    cloud.up = True
    push_at(tmp_path, cloud, 2 * H, [warning(at=2 * H - 60, colour="orange")])
    assert [(n["kind"], n["level"]) for n in cloud.sent] == [("new", "yellow"), ("upgrade", "orange")]


def test_a_queued_push_waits_out_unverified_checks_past_its_first_expiry(tmp_path):
    cloud = Cloud()
    push_at(tmp_path, cloud, 0, [])
    push_at(tmp_path, cloud, 60, [warning(at=30, until=2 * H)])
    push_at(tmp_path, cloud, 2 * H + 60)                   # no newer file: the check is stale, nothing is sent
    cloud.up = True
    push_at(tmp_path, cloud, 2 * H + 600, [warning(at=2 * H - 60, until=20 * H)])
    assert [n["kind"] for n in cloud.sent] == ["new"]


def test_a_queued_push_for_a_warning_that_ended_is_dropped(tmp_path):
    cloud = Cloud()
    push_at(tmp_path, cloud, 0, [])
    push_at(tmp_path, cloud, 60, [warning(at=30)])
    push_at(tmp_path, cloud, H, [])
    cloud.up = True
    push_at(tmp_path, cloud, H + 60, [])
    assert cloud.sent == [] and json.loads((tmp_path / push.STATE).read_text())["outbox"] == {}


# --- 5. just after midnight UTC --------------------------------------------------------

def test_the_last_file_before_midnight_utc_is_found_just_after_it():
    # /today/ moved on to the new day at midnight: 23Z is only in yesterday's dated folder.
    now = int(dt.datetime(2026, 12, 24, 0, 1, 28, tzinfo=dt.timezone.utc).timestamp())
    name = city_name(now - 180)
    page = f'<a href="{name}">x</a>'.encode()
    dated = "https://dd.weather.gc.ca/20261223/WXO-DD/citypage_weather/BC/23/"
    asked = []

    def get(url):
        asked.append(url)
        return page if url == dated else None
    assert cp.newest_file("BC", "s0000756", now, get) == dated + name
    assert asked == [f"{cp.BASE}/BC/00/", dated]


# --- 6. the bulletin text of another issue ----------------------------------------------

@pytest.mark.parametrize("old", [{"colour": "yellow", "issued_at": iso(T0 - 8 * H)},     # 22 Dec, Kitimat
                                 {"colour": "orange", "issued_at": iso(T0 - 8 * H)}])    # 23 Dec, Victoria
def test_text_of_an_earlier_issue_is_not_shown_under_the_new_headline(old):
    city = warning(colour="orange")
    geo = {"type": "warning", "description": "snowfall warning", "expires_at": iso(T0 + 8 * H),
           "text": "SAMPLE 10 cm.", "impact": "moderate", "confidence": "high", "area": "SAMPLE area"}
    alerts = {"checked_at": iso(T0), "events": [city]}

    def shown(**over):
        latest = {"checked_at": iso(T0 + 30), "events": [{**geo, **over}]}
        return ga.enrich_alerts(alerts, latest, T0 + 60)["events"]
    assert shown(**old) == [city]
    assert shown(colour="orange", issued_at=city["issued_at"])[0]["text"] == "SAMPLE 10 cm."


# --- 7. two alerts of one name: ECCC puts "A - " and "B - " in front ----------------------

def test_lettered_names_are_the_same_alert_in_both_routes():
    assert ga.name_key("A - SPECIAL WEATHER STATEMENT") == ga.name_key("special weather statement")
    assert ga.name_key("B - YELLOW WARNING - WIND") == ga.name_key("wind warning") == "wind warning"


# --- 8. slow stations keep later places from being checked --------------------------------

def test_every_city_page_is_read_before_any_station(tmp_path, monkeypatch):
    places = [{**PLACE, "id": x, "obs_station": {"name": "SAMPLE"}} for x in ("kitimat", "terrace", "ottawa")]
    checked = []

    class Killed(BaseException):
        """`timeout` in now.sh and hourly.sh stopped the script."""

    def slow(*_):
        raise Killed
    monkeypatch.setattr(obs_script, "STORE", tmp_path)
    monkeypatch.setattr(obs_script.catalogue_places, "selected", lambda _: places)
    monkeypatch.setattr(obs_script.citypage, "fetch", lambda place, *a, **kw: checked.append(place["id"]))
    monkeypatch.setattr(obs_script, "fetch_now", slow)
    monkeypatch.setattr(sys, "argv", ["obs.py"])
    with pytest.raises(Killed):
        obs_script.main()
    assert checked == ["kitimat", "terrace", "ottawa"]


# --- 9. the fast job runs before the new city page is listed -------------------------------

def test_fast_job_reads_again_when_geomet_is_ahead_of_the_city_page(tmp_path, monkeypatch):
    # As on 23 Dec 2026, 05:12 UTC, Powell River: GeoMet had the warning, the listing still ended at 05:01.
    reads, waits = [], []

    def fetch(place, store, **kw):
        reads.append(place["id"])
        save_city(store, T0 - 600, []) if len(reads) == 1 else save_city(store, T0, [warning(at=-30)])
        return {"file": "x", "new": True, "issued_at": "x", "logged": False}

    def shadow(places):
        (tmp_path / "kitimat" / ga.LATEST).write_text(json.dumps(
            {"checked_at": iso(T0), "events": [{"type": "warning", "issued_at": iso(T0 - 30)}]}))
    monkeypatch.setattr(obs_script, "STORE", tmp_path)
    monkeypatch.setattr(obs_script.catalogue_places, "selected", lambda _: [PLACE])
    monkeypatch.setattr(obs_script.citypage, "fetch", fetch)
    monkeypatch.setattr(obs_script, "alerts_shadow", shadow)
    monkeypatch.setattr(obs_script.time, "sleep", waits.append)
    monkeypatch.setattr(sys, "argv", ["obs.py", "--alerts-only"])
    assert obs_script.main() == 0
    assert len(cp.load_alerts(tmp_path, PLACE, T0)["events"]) == 1
    assert reads == ["kitimat"] * 2 and len(waits) == 1


# --- 10. one unreadable forecast field throws the whole file away (only possible) -------------

def test_an_unreadable_utc_offset_does_not_hide_the_warning():
    xml = (ROOT / "tests/fixtures/eccc_citypage/sault-ste-marie-fog-advisory-2026-11-29T15Z_en.xml").read_text()
    import re
    broken = re.sub(r'(name="forecastIssue" zone="(?!UTC)[^"]*" UTCOffset=")[^"]*', r"\1SAMPLE", xml)
    assert broken != xml
    rec = cp.parse(broken.encode())
    assert [w["description"] for w in rec["warnings"]] == ["YELLOW ADVISORY - FOG"]
    assert rec["utc_offset_h"] is None


# --- 11. a job that began before the warning uploads its site after it ---------------------

UV = r'''#!/usr/bin/env bash
# SAMPLE runner: real alert scripts, no network. The first publish.py is a job's own forecast publish.
while [ "$1" != python ]; do shift; done; shift
[ "$1" = -u ] && shift
case "$1" in
  *sync_eccc_alerts.py) exec "$PY" "$@" ;;
  *publish.py) if [ -f public/kitimat.json ]; then exec "$PY" "$@"; fi
    mkdir -p public; echo '{"place":{"id":"kitimat"},"days":[{}],"issued_at":"SAMPLE","newest_run_at":"SAMPLE",
      "stale":false,"weights_as_of":null}' | "$PY" "$SEED" ;;
  *publish_marine.py) git -C "$OTHER" push -q origin HEAD:data 2>/dev/null ;;  # alerts.yml saves here
esac
exit 0
'''
SEED = '''import json, sys, time
sys.path.insert(0, "backend")
from pathlib import Path
from wxc import citypage, places
doc = json.load(sys.stdin)
doc["alerts"] = citypage.load_alerts(Path("data/store"), places.selected("kitimat")[0], int(time.time()))
Path("public/kitimat.json").write_text(json.dumps(doc))
'''


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, capture_output=True)


@pytest.mark.parametrize("script", ["now.sh", "hourly.sh", "nightly.sh", "alerts.sh"])
def test_a_job_uploads_the_newest_saved_warning(tmp_path, script):
    repo, origin, other = tmp_path / "repo", tmp_path / "origin.git", tmp_path / "other"
    for part in ("backend", "config"):
        shutil.copytree(ROOT / part, repo / part, ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "data", str(origin)], check=True)
    git(tmp_path, "clone", "-q", str(origin), str(other))
    now = int(time.time())
    save_city(other, now - 300, [])
    git(other, "add", "-A")
    git(other, "commit", "-qm", "seed")
    git(other, "push", "-q", "origin", "HEAD:data")
    git(tmp_path, "clone", "-q", "-b", "data", str(origin), str(repo / "data" / "store"))
    snow = {**warning(), "issued_at": iso(now - 90), "expires_at": iso(now + 12 * H)}
    save_city(other, now - 60, [snow])            # committed there, pushed while the job runs
    git(other, "commit", "-qam", "Alerts SAMPLE")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text(UV)
    (bin_dir / "sleep").write_text("#!/bin/sh\n")
    for tool in ("uv", "sleep"):
        (bin_dir / tool).chmod(0o755)
    (tmp_path / "seed.py").write_text(SEED)
    # BASH_ENV can put the real uv back in front of the stand-in, and the real one goes online.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "PLACE_CATALOGUE", "DATA_", "BASH_ENV"))}
    env.update(PATH=f"{bin_dir}:{env['PATH']}", PY=sys.executable, OTHER=str(other), SEED=str(tmp_path / "seed.py"))
    run = subprocess.run(["bash", f"backend/ci/{script}", "--separate-push"], cwd=repo, env=env,
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    alerts = json.loads((repo / "public" / "kitimat.json").read_text())["alerts"]
    assert [e["description"] for e in alerts["events"]] == ["YELLOW WARNING - SNOWFALL"], run.stdout + run.stderr
    assert alerts["check_verified"] is True
