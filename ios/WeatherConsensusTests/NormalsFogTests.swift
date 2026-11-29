import Foundation
import Testing
@testable import WeatherConsensus

/// A real place file with the fields added 29 Nov 2026: each day's 1991 to 2020 `normal`, the `normals` block and
/// the `fog` block (Environment Canada's public forecast for Kitimat, issued 29 Nov 2026 12:00 UTC: no fog or mist
/// named, no alerts). Published by the backend at 29 Nov 2026 16:16 UTC from a copy of the `data` branch (commit
/// 783692e) and the live ECCC city page file. Real data, not sample data.
/// File: `Fixtures/fixture-kitimat-normals-fog-2026-11-29T1616Z.json`.
enum NormalsFogFixture {
    static let name = "fixture-kitimat-normals-fog-2026-11-29T1616Z"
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
struct NormalsFogFileTests {
    /// Every field the app read before 29 Nov 2026 still decodes from the new file.
    @Test func fileWithNormalsAndFogDecodes() throws {
        let forecast = try NormalsFogFixture.forecast()
        #expect(forecast.days.count == 14)
        #expect(forecast.days[0].high == 2.5 && forecast.days[0].low == -1.1)
        #expect(forecast.now?.station?.name == "Kitimat Forest Ave")
        #expect(forecast.today != nil && forecast.hourly != nil)
        #expect(forecast.trackRecord != nil)
    }

    /// The first file, from before any of the additive fields, still decodes.
    @Test func oldFileStillDecodes() throws {
        let forecast = try Fixture.forecast()
        #expect(forecast.days.count == 14)
    }
}
