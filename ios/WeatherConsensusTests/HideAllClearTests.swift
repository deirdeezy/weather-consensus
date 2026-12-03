import Foundation
import Testing
@testable import WeatherConsensus

/// To-do #68 (owner decision, 3 Dec 2026): with no alerts in effect after a complete, recent, verified check, the
/// Weather screen (iPhone and Mac share it) shows nothing about alerts, to save space. The grey "Alerts not checked"
/// banner stays for any check that is not complete, recent and verified (safety rule, to-do #56). SAMPLE events only.
@MainActor
struct HideAllClearTests {
    private func utc(_ s: String) -> Date { ISO8601DateFormatter().date(from: s)! }
    private let now = ISO8601DateFormatter().date(from: "2026-11-30T18:20:00Z")!

    private let warning: [String: Any] = [
        "type": "warning", "priority": "high", "colour": "orange", "description": "SAMPLE - ORANGE WARNING - SNOWFALL",
        "issued_at": "2026-11-30T15:15:00Z", "expires_at": "2026-12-01T06:00:00Z",
        "url": "https://weather.gc.ca/warnings/report_e.html?bcrm30"]

    private func alerts(events: [Any], stale: Bool = false, verified: Bool? = true) throws -> EcccAlerts {
        var block: [String: Any] = [
            "source": "Environment and Climate Change Canada",
            "credit": "Data Source: Environment and Climate Change Canada",
            "licence_url": "https://eccc-msc.github.io/open-data/licence/readme_en/",
            "product": "public city page alerts", "site": "s0000756", "site_name": "Kitimat",
            "page_url": "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
            "checked_at": "2026-11-30T17:56:00Z", "file_sent_at": "2026-11-30T17:41:12Z",
            "stale_after_minutes": 90, "stale": stale, "note": "SAMPLE", "events": events, "ended": [] as [Any]]
        if let verified {
            block["check_verified"] = verified
            block["check_problem"] = verified ? NSNull() : "receipt_mismatch"
        }
        var object = try Fixture.jsonObject()
        object["alerts"] = block
        return try #require(try ForecastDecoder.decode(Fixture.encode(object)).alerts)
    }

    @Test func verifiedCheckWithNoAlertsShowsNothingOnWeather() throws {
        let alerts = try alerts(events: [])
        #expect(!AlertsSection.isShown(alerts, now: now))
        #expect(!AlertsSection.showsNotChecked(alerts, now: now))
    }

    @Test func staleCheckStillShowsTheGreyBanner() throws {
        let marked = try alerts(events: [], stale: true, verified: false)
        #expect(AlertsSection.isShown(marked, now: now))
        #expect(AlertsSection.showsNotChecked(marked, now: now))
        let old = try alerts(events: [])
        let later = utc("2026-11-30T19:26:01Z")                 // over 90 minutes on our clock
        #expect(AlertsSection.isShown(old, now: later))
        #expect(AlertsSection.showsNotChecked(old, now: later))
    }

    @Test func unverifiedCheckStillShowsTheGreyBanner() throws {
        for verified in [false, nil] as [Bool?] {
            let alerts = try alerts(events: [], verified: verified)
            #expect(AlertsSection.isShown(alerts, now: now))
            #expect(AlertsSection.showsNotChecked(alerts, now: now))
        }
    }

    @Test func activeWarningIsShownAsBefore() throws {
        let checked = try alerts(events: [warning])
        #expect(AlertsSection.isShown(checked, now: now))
        #expect(!AlertsSection.showsNotChecked(checked, now: now))
        #expect(checked.active(now: now).map(\.description) == ["SAMPLE - ORANGE WARNING - SNOWFALL"])
        let unverified = try alerts(events: [warning], verified: false)
        #expect(AlertsSection.isShown(unverified, now: now))
        #expect(AlertsSection.showsNotChecked(unverified, now: now))
    }
}
