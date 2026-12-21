import CoreLocation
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

    @Test func legacyChoiceWithoutTimeZoneKeyStillDecodes() throws {
        let pointJSON = Data(#"{"name":"Smithers","latitude":54.78,"longitude":-127.17}"#.utf8)
        let decodedPoint = try JSONDecoder().decode(ForecastChoice.self, from: pointJSON)
        #expect(decodedPoint.name == "Smithers")
        #expect(decodedPoint.placeID == nil)
        #expect(decodedPoint.latitude == 54.78)
        #expect(decodedPoint.longitude == -127.17)
        #expect(decodedPoint.timeZoneID == nil)

        let namedJSON = Data(#"{"name":"Kitimat","placeID":"kitimat","latitude":54.0536,"longitude":-128.6336}"#.utf8)
        let decodedNamed = try JSONDecoder().decode(ForecastChoice.self, from: namedJSON)
        #expect(decodedNamed == .kitimat)
        #expect(decodedNamed.timeZoneID == nil)
    }

    @Test func pointDocumentBuiltWithAmericaEdmontonDecodesWithThatZone() throws {
        let reply = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        let issuedAt = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!
        let doc = try PointDocument.build(
            replyData: reply,
            name: "Dawson Creek",
            latitude: 55.76,
            longitude: -120.24,
            timezone: "America/Edmonton",
            issuedAt: issuedAt
        )
        let forecast = try ForecastDecoder.decode(doc)
        #expect(forecast.place.timezone == "America/Edmonton")
        #expect(forecast.place.timeZone == TimeZone(identifier: "America/Edmonton"))

        let nilZoneDoc = try PointDocument.build(
            replyData: reply,
            name: "Dawson Creek",
            latitude: 55.76,
            longitude: -120.24,
            timezone: nil,
            issuedAt: issuedAt
        )
        let nilZoneForecast = try ForecastDecoder.decode(nilZoneDoc)
        #expect(nilZoneForecast.place.timezone == nil)
        #expect(nilZoneForecast.place.timeZone == .current)
    }

    @MainActor @Test func dawsonCreekChoiceKeepsTimeZoneThroughCellAndPersistence() throws {
        let suite = "place-tz-tests-" + UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }

        let dawson = try #require(ForecastChoice.cell(
            name: "Dawson Creek, BC",
            latitude: 55.7596,
            longitude: -120.2377,
            timeZoneID: "America/Dawson_Creek"
        ))
        #expect(dawson.latitude == 55.76)
        #expect(dawson.longitude == -120.24)
        #expect(dawson.timeZoneID == "America/Dawson_Creek")

        let now = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!
        let (cell, _) = try PointForecast.requestURL(for: dawson, now: now)
        #expect(cell.timeZoneID == "America/Dawson_Creek")

        let selection = PlaceSelection(defaults: defaults)
        selection.select(dawson)
        let reloaded = PlaceSelection(defaults: defaults).choice
        #expect(reloaded == dawson)
        #expect(reloaded.timeZoneID == "America/Dawson_Creek")
    }

    @MainActor @Test func followMeTimeZoneLookupSendsOnlyRoundedCellAndFallsBackOnFailure() async throws {
        actor CoordRecorder {
            var last: (lat: Double, lon: Double)?
            func record(_ location: CLLocation) {
                last = (location.coordinate.latitude, location.coordinate.longitude)
            }
        }

        let suite = "place-follow-tz-" + UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }

        let recorder = CoordRecorder()
        let selection = PlaceSelection(defaults: defaults) { location in
            await recorder.record(location)
            return "America/Dawson_Creek"
        }

        let expectedCell = try #require(ForecastChoice.cell(
            name: String(localized: "Current location"),
            latitude: 55.759612,
            longitude: -120.237745,
            timeZoneID: "America/Dawson_Creek"
        ))
        let resolved = try #require(await selection.resolveLocationFix(latitude: 55.759612, longitude: -120.237745))
        let sent = try #require(await recorder.last)
        #expect(sent.lat == expectedCell.latitude)
        #expect(sent.lon == expectedCell.longitude)
        #expect(resolved == expectedCell)
        #expect(PlaceSelection(defaults: defaults).choice.timeZoneID == "America/Dawson_Creek")

        let fallbackSelection = PlaceSelection(defaults: defaults) { _ in nil }
        let fallback = try #require(await fallbackSelection.resolveLocationFix(latitude: 55.759612, longitude: -120.237745))
        #expect(fallback.timeZoneID == nil)
    }

    /// Follow me inside Kitimat shows Kitimat, with its station and name, not an unscored point (owner, 20 Dec 2026).
    @Test func locationFixInsideANamedPlaceUsesThatPlace() async throws {
        let suite = "place-follow-named-" + UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let selection = PlaceSelection(defaults: defaults) { _ in
            Issue.record("No time zone lookup for a named place")
            return nil
        }
        // About 3 km from the Kitimat place point, as from a house in town.
        let resolved = try #require(await selection.resolveLocationFix(
            latitude: ForecastChoice.kitimat.latitude + 0.02, longitude: ForecastChoice.kitimat.longitude + 0.03))
        #expect(resolved == .kitimat)
        #expect(selection.locationNote == "Nearest forecast: Kitimat.")
        #expect(PlaceSelection(defaults: defaults).choice == .kitimat)
    }
}
