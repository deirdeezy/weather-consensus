import Foundation
import SwiftUI
import Testing
@testable import WeatherConsensus

/// A real place file from the backend with the `alerts` block (30 Nov 2026 code), published on this Mac by the
/// fixed-clock proof harness from a frozen copy of the `data` branch (commit 9fc1e77, clock 29 Nov 2026 14:30 UTC).
/// That copy had never checked the city page, so the block says so: `checked_at` null, no events. Real data.
/// File: `Fixtures/fixture-kitimat-alerts-2026-11-29T1430Z.json`.
enum AlertsFixture {
    static let name = "fixture-kitimat-alerts-2026-11-29T1430Z"
    private final class BundleToken {}

    static func data() throws -> Data {
        let bundle = Bundle(for: BundleToken.self)
        guard let url = bundle.url(forResource: name, withExtension: "json")
            ?? bundle.url(forResource: name, withExtension: "json", subdirectory: "Fixtures")
        else { throw Fixture.FixtureError.missing }
        return try Data(contentsOf: url)
    }
}

@MainActor
struct AlertsTests {
    private let vancouver = TimeZone(identifier: "America/Vancouver")!
    private func utc(_ s: String) -> Date { ISO8601DateFormatter().date(from: s)! }

    /// SAMPLE events in the backend's format (descriptions as ECCC writes them; not real alerts for any place).
    private func sampleBlock(checkedAt: String? = "2026-11-30T17:56:00Z", events: [[String: Any]]) -> [String: Any] {
        var block: [String: Any] = [
            "source": "Environment and Climate Change Canada",
            "credit": "Data Source: Environment and Climate Change Canada",
            "licence_url": "https://eccc-msc.github.io/open-data/licence/readme_en/",
            "product": "public city page alerts", "site": "s0000756", "site_name": "Kitimat",
            "page_url": "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
            "file_sent_at": NSNull(), "stale_after_minutes": 90, "stale": false, "note": "SAMPLE",
            "events": events, "ended": [] as [Any]]
        block["checked_at"] = checkedAt ?? NSNull()
        return block
    }

    private let advisory: [String: Any] = [
        "type": "advisory", "priority": NSNull(), "colour": "yellow", "description": "YELLOW ADVISORY - FOG",
        "issued_at": "2026-11-30T14:24:33Z", "expires_at": "2026-11-30T19:01:33Z",
        "url": "https://weather.gc.ca/warnings/report_e.html?onrm93"]

    private func decode(_ block: [String: Any]) throws -> EcccAlerts {
        var object = try Fixture.jsonObject()
        object["alerts"] = block
        return try #require(try ForecastDecoder.decode(Fixture.encode(object)).alerts)
    }

    @Test func realBackendFileDecodesAndSaysNeverChecked() throws {
        let forecast = try ForecastDecoder.decode(AlertsFixture.data())
        let alerts = try #require(forecast.alerts)
        #expect(alerts.checkedAt == nil && alerts.events.isEmpty)
        #expect(alerts.isStale(now: forecast.issuedAt))
        #expect(alerts.credit == "Data Source: Environment and Climate Change Canada")
        #expect(forecast.days.count == 14)
    }

    @Test func olderFilesHaveNoAlertsBlock() throws {
        #expect(try Fixture.forecast().alerts == nil)
        #expect(try NormalsFogFixture.forecast().alerts == nil)
    }

    /// Since to-do #56 an unreadable block keeps the forecast and says "not checked" instead of vanishing.
    @Test func unreadableBlockKeepsTheForecastAndSaysNotChecked() throws {
        var object = try Fixture.jsonObject()
        object["alerts"] = ["events": "nonsense"]
        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(forecast.days.count == 14)
        let alerts = try #require(forecast.alerts)
        #expect(!alerts.isComplete && alerts.events.isEmpty)
        object["alerts"] = "nonsense"
        #expect(try ForecastDecoder.decode(Fixture.encode(object)).alerts == .unreadable)
    }

    @Test func descriptionIsShownExactlyAsSent() throws {
        let alerts = try decode(sampleBlock(events: [advisory]))
        let event = try #require(alerts.active(now: utc("2026-11-30T18:00:00Z")).first)
        #expect(event.description == "YELLOW ADVISORY - FOG")
        #expect(AlertText.spoken(event, now: utc("2026-11-30T18:00:00Z"), timeZone: vancouver)
                    .contains("YELLOW ADVISORY - FOG"))
    }

    @Test func endedExpiredAndEmptyEventsAreNotActive() throws {
        var ended = advisory; ended["type"] = "ended"
        var empty = advisory; empty["description"] = ""
        var open = advisory; open["expires_at"] = NSNull()
        let alerts = try decode(sampleBlock(events: [advisory, ended, empty, open]))
        #expect(alerts.active(now: utc("2026-11-30T18:00:00Z")).count == 2)       // advisory and the one without expiry
        #expect(alerts.active(now: utc("2026-11-30T19:01:33Z")).count == 1)       // advisory expired on our own clock
    }

    @Test func staleOnTheDeviceClockAfterNinetyMinutes() throws {
        let alerts = try decode(sampleBlock(events: []))
        #expect(!alerts.isStale(now: utc("2026-11-30T19:26:00Z")))   // 90 min
        #expect(alerts.isStale(now: utc("2026-11-30T19:26:01Z")))
        #expect(try decode(sampleBlock(checkedAt: nil, events: [])).isStale(now: utc("2026-11-30T17:56:00Z")))
    }

    @Test func wordsForTheCheck() throws {
        let alerts = try decode(sampleBlock(events: []))
        let now = utc("2026-11-30T18:20:00Z")
        #expect(AlertText.none(alerts, now: now, timeZone: vancouver) == "No Environment Canada alerts as of 10:56\u{202F}AM")
        #expect(AlertText.notChecked(alerts, now: utc("2026-12-01T18:20:00Z"), timeZone: vancouver)
                    == "Alerts not checked since Mon 10:56\u{202F}AM")
        let never = try decode(sampleBlock(checkedAt: nil, events: []))
        #expect(AlertText.notChecked(never, now: now, timeZone: vancouver) == "Alerts not checked yet")
    }

    /// Text on every banner fill keeps 4.5:1 or more (WCAG 2.x); the fills are fixed, so light and dark mode match.
    @Test(arguments: [AlertLevel.yellow, .orange, .red, .other])
    func bannerTextContrast(level: AlertLevel) {
        #expect(level.text.contrast(with: level.fill) >= 4.5, "\(level): \(level.text.contrast(with: level.fill))")
    }

    @Test func levelsFollowEcccColours() {
        #expect(AlertLevel("yellow") == .yellow && AlertLevel("ORANGE") == .orange && AlertLevel("red") == .red)
        #expect(AlertLevel(nil) == .other && AlertLevel("grey") == .other)
    }

    /// No frequency promises, no accuracy or official claims in the alert words (app-text rules).
    @Test func alertWordsMakeNoPromisesOrClaims() throws {
        let alerts = try decode(sampleBlock(events: [advisory]))
        let now = utc("2026-11-30T18:20:00Z")
        let texts = [AlertText.none(alerts, now: now, timeZone: vancouver),
                     AlertText.notChecked(alerts, now: now, timeZone: vancouver),
                     AlertText.checked(alerts, now: now, timeZone: vancouver),
                     AlertText.mayBeInEffect, AlertText.independence, AlertText.fullText, AboutText.alerts,
                     AlertText.area(alerts, now: now) ?? ""]
        let promise = try Regex(#"(?i)\bevery (hour|night|morning|evening|week|\d+ (hours?|minutes?))\b|\bhourly\b|\bnightly\b|\bdaily\b"#)
        let claim = try Regex(#"(?i)accura|verified|tested|checked against|reliable|precise|\bofficial\b|endorse"#)
        for text in texts {
            #expect(text.firstMatch(of: promise) == nil, "\(text)")
            #expect(text.firstMatch(of: claim) == nil, "\(text)")
        }
        #expect(AboutText.alerts.contains("Data Source: Environment and Climate Change Canada"))
    }

    @Test func sampleFileIsLabelledSample() throws {
        let model = AlertsPreview.model()
        let alerts = try #require(model.forecast?.alerts)
        #expect(!alerts.events.isEmpty)
        #expect(alerts.events.allSatisfy { ($0.description ?? "").hasPrefix("SAMPLE") })
    }
}
