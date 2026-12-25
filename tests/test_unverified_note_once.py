"""Guard test: UnverifiedInfoText.note appears at most once per Weather page in Swift sources."""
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
NOTE_TEXT = "Made from the forecast sources. Not yet checked against station records."
SOURCE_OF_TRUTH = "ios/ForecastShared/Screens/ConditionViews.swift"
ALLOWED_NOTE_USERS = {
    "ios/WeatherConsensus/Screens/NextDayCard.swift",
    "ios/WeatherConsensus/Screens/HourlyCard.swift",
    "ios/WeatherConsensus/Screens/DayRows.swift",
}


def _strip_comments(src: str) -> str:
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return "\n".join(re.sub(r"//.*$", "", line) for line in src.splitlines())


def test_unverified_note_single_source_and_popup_sites():
    literal_files = []
    note_ref_files = []
    for base in IOS_APP_DIRS:
        for path in sorted(base.rglob("*.swift")):
            rel = path.relative_to(ROOT).as_posix()
            code = _strip_comments(path.read_text(encoding="utf-8"))
            if NOTE_TEXT in code:
                literal_files.append(rel)
            if "UnverifiedInfoText.note" in code:
                note_ref_files.append(rel)

    assert literal_files == [SOURCE_OF_TRUTH], (
        f"Expected note literal only in {SOURCE_OF_TRUTH}, found in {literal_files}"
    )
    assert set(note_ref_files) == ALLOWED_NOTE_USERS, (
        f"Expected UnverifiedInfoText.note only in {sorted(ALLOWED_NOTE_USERS)}, "
        f"found in {note_ref_files}"
    )


def test_unverified_note_only_once_per_weather_page_in_swift():
    hourly = _strip_comments(
        (ROOT / "ios/WeatherConsensus/Screens/HourlyCard.swift").read_text(encoding="utf-8")
    )
    day_rows = _strip_comments(
        (ROOT / "ios/WeatherConsensus/Screens/DayRows.swift").read_text(encoding="utf-8")
    )
    weather = _strip_comments(
        (ROOT / "ios/WeatherConsensus/Screens/WeatherScreen.swift").read_text(encoding="utf-8")
    )

    assert "var showUnverifiedNote = false" in hourly
    assert "HourlyText.info + (showUnverifiedNote ? [UnverifiedInfoText.note] : [])" in hourly
    assert hourly.count("UnverifiedInfoText.note") == 1
    assert "var showUnverifiedNote = false" in day_rows
    assert "if showUnverifiedNote" in day_rows
    assert "UnverifiedInfoText.section(" in weather
    assert "showUnverifiedNote: noteSection == .hourly" in weather
    assert "showUnverifiedNote: noteSection == .forecast" in weather
