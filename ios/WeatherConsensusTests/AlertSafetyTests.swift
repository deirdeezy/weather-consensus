import Foundation
import Testing
@testable import WeatherConsensus

/// To-do #56 (owner rule, 30 Nov 2026): "no alerts" may be implied only after a complete, recent, verified check
/// (since to-do #68 by showing nothing; there is no all-clear line). Anything less shows "Alerts not checked ... may
/// be in effect", and a valid warning is never thrown away because something next to it could not be read. SAMPLE events only.
@MainActor
struct AlertSafetyTests {
    private func utc(_ s: String) -> Date { ISO8601DateFormatter().date(from: s)! }
    private let now = ISO8601DateFormatter().date(from: "2026-11-30T18:20:00Z")!

    private let warning: [String: Any] = [
        "type": "warning", "priority": "high", "colour": "orange", "description": "SAMPLE - ORANGE WARNING - SNOWFALL",
        "issued_at": "2026-11-30T15:15:00Z", "expires_at": "2026-12-01T06:00:00Z",
        "url": "https://weather.gc.ca/warnings/report_e.html?bcrm30"]

    /// A block as the backend writes it after a complete, bound check 24 minutes before `now`.
    private func block(events: [Any], stale: Bool = false, verified: Bool? = true,
                       siteName: String = "Kitimat") -> [String: Any] {
        var b: [String: Any] = [
            "source": "Environment and Climate Change Canada",
            "credit": "Data Source: Environment and Climate Change Canada",
            "licence_url": "https://eccc-msc.github.io/open-data/licence/readme_en/",
            "product": "public city page alerts", "site": "s0000756", "site_name": siteName,
            "page_url": "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
            "checked_at": "2026-11-30T17:56:00Z", "file_sent_at": "2026-11-30T17:41:12Z",
            "stale_after_minutes": 90, "stale": stale, "note": "SAMPLE", "events": events, "ended": [] as [Any]]
        if let verified {
            b["check_verified"] = verified
            b["check_problem"] = verified ? NSNull() : "receipt_mismatch"
        }
        return b
    }

    private func forecast(alerts: Any) throws -> PlaceForecast {
        var object = try Fixture.jsonObject()
        object["alerts"] = alerts
        return try ForecastDecoder.decode(Fixture.encode(object))
    }

    private func decode(_ block: [String: Any]) throws -> EcccAlerts {
        try #require(try forecast(alerts: block).alerts)
    }

    // MARK: (c) a malformed sibling event

    @Test func malformedSiblingEventKeepsTheValidWarning() throws {
        var broken = warning
        broken["description"] = "SAMPLE - YELLOW ADVISORY - FOG"
        broken["expires_at"] = "2026-11-30 25:99"          // not a time
        let alerts = try decode(block(events: [warning, broken]))
        let active = alerts.active(now: now).compactMap(\.description)
        #expect(active.contains("SAMPLE - ORANGE WARNING - SNOWFALL"))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    @Test func malformedOnlyEventIsNeverAnAllClear() throws {
        var broken = warning
        broken["issued_at"] = 12345                         // wrong type
        let alerts = try decode(block(events: [broken]))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    // MARK: (a), (b) the backend could not vouch for the check

    @Test func checkTheBackendMarkedStaleIsNeverAnAllClear() throws {
        // An older city file refused, or the saved city data missing: recent checked_at, but stale and unverified.
        let alerts = try decode(block(events: [], stale: true, verified: false))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    @Test func unverifiedCheckIsNeverAnAllClear() throws {
        let alerts = try decode(block(events: [], stale: false, verified: false))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    @Test func fileWithoutTheVerifiedFieldIsNeverAnAllClear() throws {
        let alerts = try decode(block(events: [], verified: nil))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    @Test func unreadableAlertsBlockSaysNotCheckedRatherThanNothing() throws {
        let forecast = try forecast(alerts: ["events": "nonsense", "checked_at": "yesterday"])
        #expect(forecast.days.count == 14)
        let alerts = try #require(forecast.alerts)
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
        #expect(alerts.isStale(now: now))
    }

    // MARK: the positive case stays positive

    @Test func completeRecentVerifiedCheckWithNothingInEffectIsGood() throws {
        let alerts = try decode(block(events: []))
        #expect(!AlertsSection.showsNotChecked(alerts, now: now))
        #expect(!AlertsSection.isShown(alerts, now: now))                                    // to-do #68: nothing shown
        #expect(AlertsSection.showsNotChecked(alerts, now: utc("2026-11-30T19:26:01Z")))   // 90 min on our clock
    }

    // MARK: the words

    @Test func incompleteRecentCheckIsCalledIncompleteAndMayBeInEffect() throws {
        var broken = warning
        broken["expires_at"] = "soon"
        let alerts = try decode(block(events: [warning, broken]))
        let tz = TimeZone(identifier: "America/Vancouver")!
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
        #expect(AlertText.notChecked(alerts, now: now, timeZone: tz) == "Alerts check incomplete")
        #expect(AlertText.mayBeInEffect == "Environment Canada alerts may be in effect. Check weather.gc.ca.")
    }

    /// Lakelse Lake uses Terrace's city page (s0000757); MK Bay Marina uses Kitimat's (s0000756).
    @Test func reportingAreaIsNamedBesideWarningsAndTheAllClear() throws {
        let terrace = try decode(block(events: [], siteName: "Terrace"))
        #expect(AlertText.area(terrace, now: now) == "Checked: Terrace")
        let withWarning = try decode(block(events: [warning], siteName: "Terrace"))
        let event = try #require(withWarning.active(now: now).first)
        let tz = TimeZone(identifier: "America/Vancouver")!
        #expect(AlertText.spoken(event, area: AlertText.area(withWarning, now: now), now: now, timeZone: tz)
                    .hasSuffix("Checked: Terrace."))
        let notChecked = try decode(block(events: [], stale: true, verified: false, siteName: "Terrace"))
        #expect(AlertText.area(notChecked, now: now) == "Area: Terrace")
        #expect(AlertText.area(try decode(block(events: [], siteName: " ")), now: now) == nil)
    }

    @Test func realLakelseLakeFileNamesTerrace() throws {
        let forecast = try ForecastDecoder.decode(AlertSafetyFixture.data())
        #expect(forecast.place.id == "lakelse-lake")
        let alerts = try #require(forecast.alerts)
        #expect(alerts.siteName == "Terrace")
        #expect(AlertText.area(alerts, now: forecast.issuedAt) == "Checked: Terrace")
    }

    // MARK: an open alert sheet follows the file

    @Test func openSheetFollowsTheEventAndClosesWhenItEndsOrGoes() throws {
        let alerts = try decode(block(events: [warning]))
        let id = try #require(alerts.active(now: now).first).id
        #expect(AlertsSection.current(id, in: alerts, now: now)?.description == "SAMPLE - ORANGE WARNING - SNOWFALL")
        // expires on the phone's clock
        #expect(AlertsSection.current(id, in: alerts, now: utc("2026-12-01T06:00:00Z")) == nil)
        // the next file extends it: same alert, new expiry shown
        var extended = warning
        extended["expires_at"] = "2026-12-01T18:00:00Z"
        let later = try decode(block(events: [extended]))
        #expect(AlertsSection.current(id, in: later, now: utc("2026-12-01T07:00:00Z"))?.expiresAt
                    == utc("2026-12-01T18:00:00Z"))
        // the next file has it ended, or no longer lists it
        var ended = warning
        ended["type"] = "ended"
        #expect(AlertsSection.current(id, in: try decode(block(events: [ended])), now: now) == nil)
        #expect(AlertsSection.current(id, in: try decode(block(events: [])), now: now) == nil)
    }

    // MARK: the Weather screen asks again while it stays open

    @Test func visibleRecheckRule() {
        let issued = utc("2026-11-27T13:11:00Z")
        func due(_ now: String, last: String) -> Bool {
            RefreshPolicy.isDueWhileVisible(issuedAt: issued, lastAttempt: utc(last), now: utc(now))
        }
        #expect(RefreshPolicy.visibleRecheck == 600)
        #expect(!due("2026-11-27T13:20:59Z", last: "2026-11-27T13:11:00Z"))   // under 10 minutes
        #expect(due("2026-11-27T13:21:00Z", last: "2026-11-27T13:11:00Z"))    // 10 minutes
        #expect(!due("2026-11-27T13:21:30Z", last: "2026-11-27T13:21:00Z"))   // never twice within a minute
    }

    @Test func weatherScreenRechecksEveryTenMinutesWhileVisible() async throws {
        let clock = TestClock(utc("2026-11-25T04:20:00Z"))
        let server = FakeServer()
        let loader = ForecastLoader(store: makeTemporaryStore()) { _ in try await server.fetch() }
        let model = ForecastScreenModel(placeID: "kitimat", loader: loader, clock: { clock() })
        var ticks = 0
        await model.recheckWhileVisible { duration in
            #expect(duration == .seconds(600))
            ticks += 1
            if ticks > 3 { throw CancellationError() }   // the screen goes away
            clock.now += 600
        }
        // on appear (nothing on screen yet), then after each of three 10-minute waits
        #expect(await server.calls == 4)
    }

    // MARK: to-do #99 safety checks (R1.1, R1.3, R1.4, R1.5)

    @Test func fileSentAtMissingOldFutureAndPublishedStaleAreNotGood() throws {
        // Missing or null file_sent_at is stale.
        var omitted = block(events: [])
        omitted.removeValue(forKey: "file_sent_at")
        let fromOmitted = try decode(omitted)
        #expect(fromOmitted.fileSentAt == nil)
        #expect(fromOmitted.isStale(now: now))
        #expect(AlertsSection.showsNotChecked(fromOmitted, now: now))

        var nullSent = block(events: [])
        nullSent["file_sent_at"] = NSNull()
        let fromNull = try decode(nullSent)
        #expect(fromNull.isStale(now: now))
        #expect(AlertsSection.showsNotChecked(fromNull, now: now))

        // Unparseable file_sent_at is both stale and incomplete.
        var badSent = block(events: [])
        badSent["file_sent_at"] = "not-a-timestamp"
        let fromBad = try decode(badSent)
        #expect(fromBad.fileSentAt == nil && fromBad.isStale(now: now) && !fromBad.isComplete)

        // Exact 120-minute boundary on file_sent_at (now is 2026-11-30T18:20:00Z).
        var atLimit = block(events: [])
        atLimit["file_sent_at"] = "2026-11-30T16:20:00Z"
        let onLimit = try decode(atLimit)
        #expect(!onLimit.isStale(now: now))
        #expect(!AlertsSection.showsNotChecked(onLimit, now: now))

        var pastLimit = block(events: [])
        pastLimit["file_sent_at"] = "2026-11-30T16:19:59Z"
        let overLimit = try decode(pastLimit)
        #expect(overLimit.isStale(now: now))
        #expect(AlertsSection.showsNotChecked(overLimit, now: now))

        // Future skew boundary on file_sent_at (+300 s ok, +301 s stale).
        var atSkew = block(events: [])
        atSkew["file_sent_at"] = "2026-11-30T18:25:00Z"
        let withinSkew = try decode(atSkew)
        #expect(!withinSkew.isStale(now: now))
        #expect(!AlertsSection.showsNotChecked(withinSkew, now: now))

        var pastSkew = block(events: [])
        pastSkew["file_sent_at"] = "2026-11-30T18:25:01Z"
        let overSkew = try decode(pastSkew)
        #expect(overSkew.isStale(now: now))
        #expect(AlertsSection.showsNotChecked(overSkew, now: now))

        // Published stale: true is honoured even if check_verified is true and timestamps are recent.
        let publishedStale = try decode(block(events: [], stale: true, verified: true))
        #expect(publishedStale.isStale(now: now))
        #expect(!publishedStale.isComplete)
        #expect(AlertsSection.showsNotChecked(publishedStale, now: now))
    }

    @Test func explicitNullAlertsDecodesAsNotChecked() throws {
        let withNull = try forecast(alerts: NSNull())
        let alerts = try #require(withNull.alerts)
        #expect(alerts == .unreadable)
        #expect(alerts.isStale(now: now))
        #expect(AlertsSection.isShown(alerts, now: now))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    @Test func futureCheckedAtBadThresholdAndProblemAreRejected() throws {
        // checked_at within 300 s skew is accepted; 301 s ahead is stale.
        var atSkew = block(events: [])
        atSkew["checked_at"] = "2026-11-30T18:25:00Z"
        let withinSkew = try decode(atSkew)
        #expect(!withinSkew.isStale(now: now))
        #expect(withinSkew.isCheckGood(now: now))

        var pastSkew = block(events: [])
        pastSkew["checked_at"] = "2026-11-30T18:25:01Z"
        let overSkew = try decode(pastSkew)
        #expect(overSkew.isStale(now: now))
        #expect(!overSkew.isCheckGood(now: now))

        // Non-positive stale_after_minutes is stale.
        for minutes in [0, -15] {
            var badThreshold = block(events: [])
            badThreshold["stale_after_minutes"] = minutes
            let alerts = try decode(badThreshold)
            #expect(alerts.isStale(now: now))
            #expect(!alerts.isCheckGood(now: now))
        }

        // Non-nil check_problem marks the check incomplete even when verified is true.
        var withProblem = block(events: [])
        withProblem["check_problem"] = "clock_skew"
        let problemAlerts = try decode(withProblem)
        #expect(!problemAlerts.isComplete)
        #expect(!problemAlerts.isCheckGood(now: now))
        #expect(AlertsSection.showsNotChecked(problemAlerts, now: now))
    }

    @Test func blankDescriptionOrTypeIsIncompleteNeverEmptyBannerOrDropped() throws {
        for badDescription: Any in ["   \t\n ", "", NSNull()] {
            var blank = warning
            blank["description"] = badDescription
            let alerts = try decode(block(events: [blank]))
            #expect(alerts.events.count == 1)
            #expect(alerts.active(now: now).isEmpty)
            #expect(!alerts.isComplete)
            #expect(!alerts.isCheckGood(now: now))
            #expect(AlertsSection.showsNotChecked(alerts, now: now))
        }

        for badType: Any in ["   ", "", NSNull()] {
            var blankType = warning
            blankType["type"] = badType
            let alerts = try decode(block(events: [blankType]))
            #expect(alerts.events.count == 1)
            #expect(alerts.active(now: now).map(\.description) == ["SAMPLE - ORANGE WARNING - SNOWFALL"])
            #expect(!alerts.isComplete)
            #expect(!alerts.isCheckGood(now: now))
            #expect(AlertsSection.showsNotChecked(alerts, now: now))
        }
    }

    @Test func malformedEventFieldsKeepWarningAndMarkIncomplete() throws {
        var fractionalIssued = warning
        fractionalIssued["description"] = "SAMPLE - RED WARNING - WIND"
        fractionalIssued["colour"] = "red"
        fractionalIssued["issued_at"] = "30 Nov 2026 3:15 PM"   // not ISO 8601 (fractional seconds decode fine, so they are not a malformed case)
        let a1 = try decode(block(events: [fractionalIssued]))
        let kept1 = try #require(a1.active(now: now).first)
        #expect(kept1.description == "SAMPLE - RED WARNING - WIND")
        #expect(kept1.colour == "red")
        #expect(kept1.issuedAt == nil)
        #expect(kept1.expiresAt == utc("2026-12-01T06:00:00Z"))
        #expect(!a1.isComplete && AlertsSection.showsNotChecked(a1, now: now))

        var numericPriority = warning
        numericPriority["priority"] = 1
        let a2 = try decode(block(events: [numericPriority]))
        let kept2 = try #require(a2.active(now: now).first)
        #expect(kept2.description == "SAMPLE - ORANGE WARNING - SNOWFALL")
        #expect(kept2.priority == nil)
        #expect(!a2.isComplete && AlertsSection.showsNotChecked(a2, now: now))

        var badExpiry = warning
        badExpiry["expires_at"] = "not-a-time"
        let a3 = try decode(block(events: [badExpiry]))
        let kept3 = try #require(a3.active(now: now).first)
        #expect(kept3.description == "SAMPLE - ORANGE WARNING - SNOWFALL")
        #expect(kept3.expiresAt == nil)
        #expect(!a3.isComplete && AlertsSection.showsNotChecked(a3, now: now))

        // Non-object or null elements in events do not drop following valid warnings.
        let a4 = try decode(block(events: [NSNull(), "nonsense", warning]))
        #expect(a4.active(now: now).map(\.description) == ["SAMPLE - ORANGE WARNING - SNOWFALL"])
        #expect(!a4.isComplete && AlertsSection.showsNotChecked(a4, now: now))
    }
}

/// A Lakelse Lake place file written by the new backend code from the `data` branch of 1 Dec 2026 (commit 014d515) at a
/// fixed clock, 15:05 UTC, after one replayed check of ECCC's city pages (to-do #56 proof). Real data, not a sample:
/// Lakelse Lake reads Terrace's city page, and nothing was in effect.
enum AlertSafetyFixture {
    static let name = "fixture-lakelse-lake-alerts-2026-12-01"
    private final class BundleToken {}

    static func data() throws -> Data {
        let bundle = Bundle(for: BundleToken.self)
        guard let url = bundle.url(forResource: name, withExtension: "json")
            ?? bundle.url(forResource: name, withExtension: "json", subdirectory: "Fixtures")
        else { throw Fixture.FixtureError.missing }
        return try Data(contentsOf: url)
    }
}
