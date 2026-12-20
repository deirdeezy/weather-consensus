import json
import re
from pathlib import Path


def test_app_name_in_swift_and_catalogs():
    # Internal WeatherConsensus identifiers, weather-consensus URLs and storage
    # keys stay. Historical preview and fixture JSON and catalog comments are exempt.
    ios = Path(__file__).resolve().parents[1] / "ios"
    old = re.compile(r"weather consensus", re.I)
    stale = []
    for source in ios.rglob("*.swift"):
        if old.search(source.read_text()):
            stale.append(source.name)
    for catalog in ios.rglob("*.xcstrings"):
        entries = json.loads(catalog.read_text())["strings"]
        for key, entry in entries.items():
            if old.search(key) or old.search(json.dumps(entry.get("localizations"))):
                stale.append((catalog.name, key))
    project = ios / "WeatherConsensus.xcodeproj" / "project.xcproj"
    names = re.findall(r'"INFOPLIST_KEY_CFBundleDisplayName":\s*"([^"]+)"', project.read_text())
    assert names and set(names) == {"Cedar Sky"}
    assert not stale
