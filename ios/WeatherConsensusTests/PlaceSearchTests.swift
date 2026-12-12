import Foundation
import Testing
@testable import WeatherConsensus

struct PlaceSearchTests {
    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    @Test func requestContainsOnlyRoundedCoordinatesAndPublicModels() throws {
        let p = try #require(ForecastChoice.cell(name: "Private label", latitude: 54.32168, longitude: -130.31292))
        let now = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!
        let (cell, url) = try PointForecast.requestURL(for: p, now: now)
        let q = try #require(URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems)
        #expect(cell == p)
        #expect(url.host() == "api.open-meteo.com")
        #expect(q.first { $0.name == "latitude" }?.value == "54.32")
        #expect(q.first { $0.name == "longitude" }?.value == "-130.32")
        #expect(q.first { $0.name == "start_hour" }?.value == "2026-12-11T06:00")
        #expect(q.first { $0.name == "end_hour" }?.value == "2026-12-26T06:00")
        #expect(q.first { $0.name == "timezone" }?.value == "GMT")
        #expect(!url.absoluteString.contains("Private"))
        #expect(ForecastChoice.cell(name: "bad", latitude: .nan, longitude: 4) == nil)
        #expect(throws: LoadProblem.self) { try PointForecast.requestURL(for: .kitimat, now: now) }
    }

    @Test func plainPointDocumentDecodesFullForecastAndHidesCertainty() throws {
        let reply = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        let p = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))
        let issuedAt = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!
        let doc = try PointDocument.build(
            replyData: reply,
            name: p.name,
            latitude: p.latitude,
            longitude: p.longitude,
            timezone: "America/Vancouver",
            issuedAt: issuedAt
        )
        let forecast = try ForecastDecoder.decode(doc)
        #expect(forecast.days.count == 14)
        #expect(forecast.days.first?.date.description == "2026-12-12")
        #expect(forecast.days.allSatisfy { $0.certainty == nil && $0.tier == nil })
        #expect(forecast.place.consensusOnly && forecast.trackRecord == nil)
        #expect(forecast.hourly?.time.count == 48)
        #expect(forecast.blocks?.time.count == 16)
        #expect(forecast.today != nil)
        #expect(forecast.now == nil && forecast.alerts == nil)
    }

    @Test func pointForecastFreshnessMarksPointDataTimeUnknown() throws {
        let reply = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        let p = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))
        let fetched = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!
        let doc = try PointDocument.build(
            replyData: reply,
            name: p.name,
            latitude: p.latitude,
            longitude: p.longitude,
            issuedAt: fetched,
            fetchedAt: fetched
        )
        let forecast = try ForecastDecoder.decode(doc)
        let freshness = Freshness(forecast: forecast, now: fetched.addingTimeInterval(600))
        #expect(!freshness.dataTimeKnown)
        #expect(freshness.updatedText != Freshness(forecast: try Fixture.forecast(), now: try Fixture.forecast().issuedAt).updatedText)
        #expect(!freshness.updatedText.hasPrefix("Updated"))
        #expect(freshness.headerText == freshness.updatedText)
        // Published files keep their own data time.
        #expect(Freshness(forecast: try Fixture.forecast(), now: .now).dataTimeKnown)
    }

    @MainActor @Test func manualChoicePersistsAndCanBeTurnedOff() throws {
        let suite = "place-tests-" + UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let selection = PlaceSelection(defaults: defaults)
        #expect(!selection.following && selection.choice == .kitimat)
        let point = try #require(ForecastChoice.cell(name: "Town", latitude: 62.1, longitude: -121.5))
        selection.select(point)
        #expect(PlaceSelection(defaults: defaults).choice == point)
        selection.disable()
        #expect(!selection.following && PlaceSelection(defaults: defaults).choice == .kitimat)
    }
}
