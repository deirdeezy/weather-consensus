"""Guard test: no user-visible Swift string or String Catalog entry says Beta or Unscored."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IOS_APP_DIRS = [
    ROOT / "ios" / "ForecastShared",
    ROOT / "ios" / "WeatherConsensus",
    ROOT / "ios" / "MacApp",
    ROOT / "ios" / "WeatherWidget",
    ROOT / "ios" / "WidgetShared",
]
CATALOG = ROOT / "ios" / "WeatherConsensus" / "Localizable.xcstrings"

# Published JSON builders mirror the backend schema note ("Beta. Not yet checked...")
# and method name ("plain_average_beta_v1"), which are not user-visible UI strings.
PUBLISHED_JSON_SWIFT = {
    "ios/ForecastShared/Data/PointDocument.swift",
    "ios/ForecastShared/Data/PointHourly.swift",
}

FORBIDDEN = re.compile(r"\b(beta|unscored)\b", re.IGNORECASE)
STRING_LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"')


def _strip_non_user_visible(src: str) -> str:
    # Drop comments, #Preview("...") lines, and Swift localization translator comments (`comment: "..."`).
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    src = re.sub(r'\bcomment:\s*"(?:[^"\\]|\\.)*"', "", src)
    lines = []
    for line in src.splitlines():
        code = re.sub(r"//.*$", "", line)
        if code.lstrip().startswith("#Preview"):
            continue
        lines.append(code)
    return "\n".join(lines)


ALLOWED_INTERNAL_LITERALS = {
    "preview-beta-kitimat-2026-11-28T0557Z",
}


def test_no_beta_pill_or_user_visible_beta_unscored_in_swift():
    offenders = []
    for base in IOS_APP_DIRS:
        for path in sorted(base.rglob("*.swift")):
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8")
            if "BetaPill" in text:
                offenders.append(f"{rel}: still references BetaPill")
            if rel in PUBLISHED_JSON_SWIFT:
                continue
            code = _strip_non_user_visible(text)
            for match in STRING_LITERAL.finditer(code):
                literal = match.group(1)
                if literal in ALLOWED_INTERNAL_LITERALS:
                    continue
                if FORBIDDEN.search(literal):
                    offenders.append(f"{rel}: user-visible literal {literal!r}")
    assert not offenders, "Found Beta/Unscored in Swift sources:\n" + "\n".join(offenders)


def test_no_beta_or_unscored_in_string_catalog():
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    offenders = []
    for key, entry in data.get("strings", {}).items():
        if FORBIDDEN.search(key):
            offenders.append(f"catalog key: {key!r}")
        for lang, loc in entry.get("localizations", {}).items():
            val = loc.get("stringUnit", {}).get("value", "")
            if FORBIDDEN.search(val):
                offenders.append(f"catalog value ({lang}) for {key!r}: {val!r}")
    assert not offenders, "Found Beta/Unscored in Localizable.xcstrings:\n" + "\n".join(offenders)
