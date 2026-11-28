import Foundation
import Testing
@testable import WeatherConsensus

/// A real place file with a blended "now" (`now.blend`, `now.station_values`, basis "blended", values_from "blend"),
/// published by the backend at 28 Nov 2026 20:10 UTC from a copy of the `data` branch (commit ea02102) and the
/// Province's live air station file. Real data, not sample data.
/// File: `Fixtures/fixture-kitimat-blend-2026-11-28T2010Z.json`.
enum BlendFixture {
    static let name = "fixture-kitimat-blend-2026-11-28T2010Z"
    private final class BundleToken {}

    static func data() throws -> Data {
        let bundle = Bundle(for: BundleToken.self)
        guard let url = bundle.url(forResource: name, withExtension: "json")
            ?? bundle.url(forResource: name, withExtension: "json", subdirectory: "Fixtures")
        else { throw Fixture.FixtureError.missing }
        return try Data(contentsOf: url)
    }

    static func forecast() throws -> PlaceForecast { try ForecastDecoder.decode(data()) }
}

@MainActor
struct BlendFileTests {
    /// Every field the app read before the blend still decodes from the new file.
    @Test func fileWithABlendedNowDecodes() throws {
        let forecast = try BlendFixture.forecast()
        #expect(forecast.days.count == 14)
        let now = try #require(forecast.now)
        #expect(now.temp == 5.5)
        #expect(now.windKMH != nil && now.pressureKPA != nil)
        #expect(now.station?.name == "Kitimat Forest Ave")
        #expect(forecast.today != nil && forecast.hourly != nil)
    }
}

@MainActor
struct BlendDisplayTests {
    private let nbsp = "\u{00A0}"

    @Test func blendDecodesWithItsCountAndAges() throws {
        let now = try #require(BlendFixture.forecast().now)
        let blend = try #require(now.blend)
        #expect(now.isBlended && blend.stationCount == 7)
        #expect(blend.oldestAt == ISO8601DateFormatter().date(from: "2026-11-28T19:00:00Z"))
        #expect(blend.newestAt == ISO8601DateFormatter().date(from: "2026-11-28T20:02:00Z"))
        #expect(now.cardAsOf == blend.oldestAt)  // the card ages by its oldest reading
    }

    @Test func cardSaysNearbyStationsWithCountAndHonestAges() throws {
        let f = try BlendFixture.forecast()
        let now = try #require(f.now)
        let at = try #require(ISO8601DateFormatter().date(from: "2026-11-28T20:12:00Z"))
        let age = ObservationAge(observedAt: now.cardAsOf, now: at)
        #expect(NowText.blendLine(now, now: at, age: age) == ["Temperature from 7 nearby stations, 10 to 72\(nbsp)min old"])
        let late = at.addingTimeInterval(60 * 60)
        #expect(NowText.blendLine(now, now: late, age: ObservationAge(observedAt: now.cardAsOf, now: late))
                == ["Temperature from 7 nearby stations, 70\(nbsp)min to 2\(nbsp)h old"])
        // Over 12 h: values and lines hidden.
        let gone = at.addingTimeInterval(13 * 3600)
        #expect(NowText.blendLine(now, now: gone, age: ObservationAge(observedAt: now.cardAsOf, now: gone)).isEmpty)
    }

    @Test func stationOnlyOrOldFilesShowNoBlendLine() throws {
        var now = try #require(BlendFixture.forecast().now)
        now.blend = .init(status: "station_only", stationCount: 0, oldestAt: nil, newestAt: nil)
        #expect(!now.isBlended && now.cardAsOf == now.shownAsOf)
        #expect(NowText.blendLine(now, now: now.observedAt, age: ObservationAge(observedAt: now.observedAt, now: now.observedAt)).isEmpty)
        let old = try #require(BetaFixture.forecast().now)
        #expect(old.blend == nil && !old.isBlended)
        now.blend = .init(status: "something new", stationCount: 3, oldestAt: nil, newestAt: nil)
        #expect(!now.isBlended)  // unknown status: treated as the station's own values
    }

    @Test func oneStationReadsSingular() throws {
        var now = try #require(BlendFixture.forecast().now)
        let t = now.observedAt
        now.blend = .init(status: "blended", stationCount: 1, oldestAt: t, newestAt: t)
        let at = t.addingTimeInterval(5 * 60)
        #expect(NowText.blendLine(now, now: at, age: ObservationAge(observedAt: now.cardAsOf, now: at))
                == ["Temperature from 1 nearby station, 5\(nbsp)min old"])
    }

    @Test func creditsCarryTheBCLicenceStatement() throws {
        let statement = "Contains information licensed under the Open Government Licence – British Columbia."
        #expect(AboutText.nearbyStations.contains(statement))
        #expect(AcknowledgementText.bcAir.contains(statement))
        #expect(AboutText.oglBCURL.host() == "www2.gov.bc.ca")
        let credits = try BlendFixture.forecast().credits
        #expect(credits.contains { $0.text == statement })
    }

    @Test func blendTextMakesNoAccuracyClaim() throws {
        let now = try #require(BlendFixture.forecast().now)
        let at = now.observedAt.addingTimeInterval(600)
        let text = (NowText.blendLine(now, now: at, age: ObservationAge(observedAt: now.cardAsOf, now: at))
                    + [AboutText.nearbyStations, AcknowledgementText.bcAir]).joined(separator: " ").lowercased()
        for word in ["accura", "%", "miss", "error", "better"] { #expect(!text.contains(word)) }
    }
}
