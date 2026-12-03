"""Run against a built Release .app, including the app inside a distribution archive."""
import plistlib
import sys
from pathlib import Path


def check(app: Path) -> None:
    mac = (app / "Contents/Info.plist").is_file()
    contents = app / "Contents" if mac else app
    resources = contents / "Resources" if mac else contents
    binaries = contents / "MacOS" if mac else contents
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    executable = (binaries / info["CFBundleExecutable"]).read_bytes()
    forbidden = [p.relative_to(app) for p in app.rglob("*") if
                 p.name.lower().startswith(("preview-", "fixture-", "sample-"))
                 or p.name in {"PreviewContent", "Fixtures"} or p.suffix == ".xctest"]
    if forbidden:
        raise ValueError(f"Release contains test or preview resources: {forbidden}")
    for argument in (b"-fixture", b"-sampleFog", b"preview-fixture-kitimat"):
        if argument in executable:
            raise ValueError(f"Release contains a fixture launch hook: {argument!r}")
    manifest = plistlib.loads((resources / "PrivacyInfo.xcprivacy").read_bytes())
    expected = {"NSPrivacyCollectedDataTypeCoarseLocation", "NSPrivacyCollectedDataTypeOtherDiagnosticData"}
    entries = manifest["NSPrivacyCollectedDataTypes"]
    if {entry["NSPrivacyCollectedDataType"] for entry in entries} != expected:
        raise ValueError("Reconcile the shipped data types with the App Privacy answers")
    if manifest["NSPrivacyTracking"] or any(
        entry["NSPrivacyCollectedDataTypeTracking"] or not entry["NSPrivacyCollectedDataTypeLinked"]
        or entry["NSPrivacyCollectedDataTypePurposes"] != ["NSPrivacyCollectedDataTypePurposeAppFunctionality"]
        for entry in entries
    ):
        raise ValueError("Reconcile the shipped tracking, linkage and purposes with the App Privacy answers")
    if not any(entry["NSPrivacyAccessedAPIType"] == "NSPrivacyAccessedAPICategoryUserDefaults"
               and "CA92.1" in entry["NSPrivacyAccessedAPITypeReasons"]
               for entry in manifest["NSPrivacyAccessedAPITypes"]):
        raise ValueError("The shipped manifest lacks the app-local preferences reason")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
    print("Release bundle passed the fixture and privacy manifest checks.")
