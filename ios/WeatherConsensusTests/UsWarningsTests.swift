import Foundation
import Testing
@testable import WeatherConsensus

/// US National Weather Service warnings, from real replies saved in `tests/fixtures/nws/` (shared with the website).
/// Safety rule: a failed, damaged or old check always says so and never reads as "no warnings".
struct UsWarningsTests {
    private static let now = ISO8601DateFormatter().date(from: "2026-12-25T18:00:00Z")!
    private static let newYork = TimeZone(identifier: "America/New_York")!
    private static let replies = ["southern-erie-ny", "lake-tahoe-ca", "phoenix-az", "none-new-york"]

    private static func fixture(_ name: String) throws -> Data {
        let url = URL(filePath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .appending(path: "tests/fixtures/nws/\(name).json")
        return try Data(contentsOf: url)
    }

    private struct Expected: Decodable {
        let id: String
        let colour: String?
        let issuedAt: String
        let endsAt: String?
        let expiresAt: String

        enum CodingKeys: String, CodingKey {
            case id, colour
            case issuedAt = "issued_at"
            case endsAt = "ends_at"
            case expiresAt = "expires_at"
        }
    }

    private static func properties(_ name: String) throws -> [[String: Any]] {
        let object = try #require(try JSONSerialization.jsonObject(with: fixture(name)) as? [String: Any])
        let features = try #require(object["features"] as? [[String: Any]])
        return features.compactMap { $0["properties"] as? [String: Any] }
    }

    @Test func repliesReadAsTheSharedListSays() throws {
        let expected = try JSONDecoder().decode([String: [Expected]].self, from: Self.fixture("expected"))
        #expect(Set(expected.keys) == Set(Self.replies))
        let formatter = ISO8601DateFormatter()
        for (name, items) in expected {
            let alerts = try UsWarnings.read(Self.fixture(name), checkedAt: Self.now)
            #expect(alerts.events.map(\.id) == items.map(\.id), "\(name) order")
            #expect(alerts.isCheckGood(now: Self.now), "\(name) check")
            for (event, item) in zip(alerts.events, items) {
                #expect(event.colour == item.colour)
                #expect(event.issuedAt.map(formatter.string(from:)) == item.issuedAt)
                #expect(event.endsAt.map(formatter.string(from:)) == item.endsAt)
                #expect(event.expiresAt.map(formatter.string(from:)) == item.expiresAt)
            }
        }
    }

    @Test func everyWordIsAsIssued() throws {
        for name in Self.replies {
            let alerts = try UsWarnings.read(Self.fixture(name), checkedAt: Self.now)
            for sent in try Self.properties(name) {
                let event = try #require(alerts.events.first { $0.id == sent["id"] as? String })
                #expect(event.description == sent["event"] as? String)
                #expect(event.text == sent["description"] as? String)
                #expect(event.area == sent["areaDesc"] as? String)
                #expect(event.us?.headline == sent["headline"] as? String)
                #expect(event.us?.instruction == sent["instruction"] as? String)
                #expect(event.us?.office == sent["senderName"] as? String)
                #expect(event.us?.severity == sent["severity"] as? String)
            }
        }
    }

    @Test func cardNamesTheOfficeAndIssueTimeAndNoEndItWasNotGiven() throws {
        let erie = try #require(try UsWarnings.read(Self.fixture("southern-erie-ny"), checkedAt: Self.now).events.first)
        #expect(erie.level == .red)
        #expect(AlertText.usSource(erie, now: Self.now, timeZone: Self.newYork) == "NWS Buffalo NY, issued 4:32\u{202F}AM")
        let phoenix = try #require(try UsWarnings.read(Self.fixture("phoenix-az"), checkedAt: Self.now).events.first)
        #expect(phoenix.level == .other)
        #expect(phoenix.endsAt == nil && phoenix.expiresAt != nil)
        #expect(!AlertText.spoken(erie, now: Self.now, timeZone: Self.newYork).contains("Environment Canada"))
    }

    @Test func anOldFailedOrPartCheckNeverReadsAsAllClear() throws {
        let good = try UsWarnings.read(Self.fixture("none-new-york"), checkedAt: Self.now)
        #expect(good.isCheckGood(now: Self.now.addingTimeInterval(30 * 60)))
        let later = Self.now.addingTimeInterval(31 * 60)
        #expect(!good.isCheckGood(now: later))
        #expect(AlertText.notChecked(good, now: later, timeZone: Self.newYork).hasPrefix("Could not check US warnings since"))

        for bad in [UsWarnings.pending, UsWarnings.failed(keeping: nil), UsWarnings.failed(keeping: good)] {
            #expect(!bad.isCheckGood(now: Self.now))
        }
        #expect(AlertText.notChecked(UsWarnings.pending, now: Self.now, timeZone: Self.newYork) == "Checking US warnings")
        #expect(AlertText.notChecked(UsWarnings.failed(keeping: nil), now: Self.now, timeZone: Self.newYork)
                == "Could not check US warnings")

        // The body the service sends for a point outside the US, and an answer that is not a list.
        #expect(throws: (any Error).self) { try UsWarnings.read(Self.fixture("refused-outside-us"), checkedAt: Self.now) }
        #expect(throws: (any Error).self) { try UsWarnings.read(Data("{\"title\":\"no list\"}".utf8), checkedAt: Self.now) }

        // A list with no time of its own, or an old one.
        let noTime = try UsWarnings.read(Data("{\"features\":[]}".utf8), checkedAt: Self.now)
        #expect(!noTime.isCheckGood(now: Self.now))
        let oldList = try UsWarnings.read(Data("{\"features\":[],\"updated\":\"2026-12-25T12:00:00+00:00\"}".utf8), checkedAt: Self.now)
        #expect(!oldList.isCheckGood(now: Self.now))
    }

    @Test func aFailedCheckKeepsTheWarningsAlreadyRead() throws {
        let read = try UsWarnings.read(Self.fixture("southern-erie-ny"), checkedAt: Self.now)
        let failed = UsWarnings.failed(keeping: read)
        #expect(failed.active(now: Self.now) == read.active(now: Self.now))
        #expect(!failed.isCheckGood(now: Self.now))
    }

    @Test func oneDamagedWarningKeepsTheOthers() throws {
        var object = try #require(try JSONSerialization.jsonObject(with: Self.fixture("southern-erie-ny")) as? [String: Any])
        var features = try #require(object["features"] as? [Any])
        features[1] = ["properties": "damaged"]
        object["features"] = features
        let alerts = try UsWarnings.read(JSONSerialization.data(withJSONObject: object), checkedAt: Self.now)
        #expect(alerts.events.count == 1)
        #expect(!alerts.isCheckGood(now: Self.now))
        #expect(AlertText.notChecked(alerts, now: Self.now, timeZone: Self.newYork) == "Some US warnings could not be read")
    }

    @Test func testsAndCancellationsAreNotWarnings() throws {
        let json = """
        {"updated": "2026-12-25T17:59:00+00:00", "features": [
          {"properties": {"id": "a", "status": "Test", "event": "SAMPLE", "sent": "2026-12-25T17:00:00+00:00", "expires": "2026-12-25T19:00:00+00:00"}},
          {"properties": {"id": "b", "status": "Actual", "messageType": "Cancel", "event": "SAMPLE", "sent": "2026-12-25T17:00:00+00:00", "expires": "2026-12-25T19:00:00+00:00"}}
        ]}
        """
        let alerts = try UsWarnings.read(Data(json.utf8), checkedAt: Self.now)
        #expect(alerts.events.isEmpty && alerts.isCheckGood(now: Self.now))
    }

    @Test func requestSendsOnlyThePoint() {
        #expect(UsWarnings.url(latitude: 32.6927, longitude: -114.6277).absoluteString
                == "https://api.weather.gov/alerts/active?point=32.6927,-114.6277&status=actual")
    }

    // MARK: The screen

    /// The saved Kitimat file as a SAMPLE place in another time zone, with no alerts of its own.
    private static func sample(zone: String) throws -> PlaceForecast {
        var object = try Fixture.jsonObject()
        var place = try #require(object["place"] as? [String: Any])
        place["timezone"] = zone
        object["place"] = place
        object["alerts"] = nil
        return try ForecastDecoder.decode(Fixture.encode(object))
    }

    @MainActor
    private static func model(zone: String, answer: @escaping ForecastScreenModel.WarningsLoader) throws -> ForecastScreenModel {
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "UsWarnings-\(UUID().uuidString)"))
        return ForecastScreenModel(placeID: "kitimat", forecast: try sample(zone: zone),
                                   loader: ForecastLoader(store: store) { _ in throw URLError(.notConnectedToInternet) },
                                   clock: { now }, warningsLoader: answer)
    }

    @MainActor
    @Test func aUSPlaceSaysCheckingThenShowsTheAnswer() async throws {
        let data = try Self.fixture("southern-erie-ny")
        let model = try Self.model(zone: "America/New_York") { _, _ in data }
        #expect(model.alerts == UsWarnings.pending)
        await model.checkUsWarnings()
        #expect(model.alerts?.events.count == 2)
        #expect(model.alerts?.isCheckGood(now: Self.now) == true)
    }

    @MainActor
    @Test func aUSPlaceWhoseCheckFailsSaysSo() async throws {
        let model = try Self.model(zone: "America/New_York") { _, _ in throw URLError(.timedOut) }
        await model.checkUsWarnings()
        let alerts = try #require(model.alerts)
        #expect(!alerts.isCheckGood(now: Self.now))
        #expect(AlertText.notChecked(alerts, now: Self.now, timeZone: Self.newYork) == "Could not check US warnings")
    }

    @MainActor
    @Test func aPlaceElsewhereIsNotCoveredAndAsksNothing() async throws {
        for zone in ["Europe/London", "America/Halifax", "America/Vancouver"] {
            let model = try Self.model(zone: zone) { _, _ in
                Issue.record("asked the US service for \(zone)")
                return Data()
            }
            await model.checkUsWarnings()
            #expect(model.alerts == nil)   // the screen then shows `AlertText.notCovered`
        }
        #expect(AlertText.notCovered == "Warnings are not covered here yet")
    }

    /// Widgets have no US warnings, so they point to the app.
    @Test func widgetsPointToTheAppForAUSPlace() throws {
        let us = try Self.sample(zone: "America/Phoenix")
        #expect(WidgetForecast.usNote(us, layout: .small)?.full == "Open the app for warnings")
        let canada = try Self.sample(zone: "America/Vancouver")
        #expect(WidgetForecast.usNote(canada, layout: .small) == nil)
    }
}
