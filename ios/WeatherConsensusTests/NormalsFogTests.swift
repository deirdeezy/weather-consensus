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

/// SAMPLE: the real 29 Nov 2026 16:16 UTC file with its `fog` block replaced by one built from other places' real
/// ECCC text that day (Burns Lake BC fog patches, Sault Ste. Marie ON fog advisory), relabelled as Kitimat.
/// Not Kitimat's forecast. File: `Fixtures/fixture-sample-fog-kitimat-2026-11-29T1616Z.json`.
enum SampleFogFixture {
    static let name = "fixture-sample-fog-kitimat-2026-11-29T1616Z"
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

private func utc(_ text: String) -> Date { ISO8601DateFormatter().date(from: text)! }

@MainActor
struct NormalsTests {
    @Test func eachDayHasItsNormalAndTheSource() throws {
        let forecast = try NormalsFogFixture.forecast()
        #expect(forecast.days.allSatisfy { $0.normal != nil })
        #expect(forecast.days[0].normal == DayNormal(high: 2.0, low: -2.3))
        #expect(NormalText.source(forecast.normals) == "1991 to 2020 average from Environment Canada station records, Kitimat Townsite")
    }

    /// The stated difference is the difference of the two numbers the opened day shows (one decimal, chosen unit);
    /// under half a degree reads "near normal" (owner, 29 Nov 2026).
    @Test func comparisonMatchesTheNumbersShown() {
        #expect(NormalText.compare(5.6, normal: 2.0, unit: .celsius) == "3.6° above normal")
        #expect(NormalText.compare(-4.4, normal: -2.3, unit: .celsius) == "2.1° below normal")
        #expect(NormalText.compare(2.4, normal: 2.0, unit: .celsius) == "near normal")
        #expect(NormalText.compare(2.5, normal: 2.0, unit: .celsius) == "0.5° above normal")
        #expect(NormalText.compare(1.5, normal: 2.0, unit: .celsius) == "0.5° below normal")
        // Shown as 36.5 °F and 35.6 °F: 0.9° apart.
        #expect(NormalText.compare(2.5, normal: 2.0, unit: .fahrenheit) == "0.9° above normal")
        #expect(NormalText.compare(nil, normal: 2.0, unit: .celsius) == nil)
        // Every case agrees with the two values as ValueText.temperature prints them.
        for (v, n) in [(2.5, 2.0), (-1.1, -2.3), (0.04, -0.46), (7.25, 3.0)] {
            for unit in [TemperatureUnit.celsius, .fahrenheit] {
                let shown = { (c: Double) in Double(ValueText.temperature(c, in: unit).replacingOccurrences(of: "\u{2212}", with: "-")
                    .split(separator: "\u{00A0}")[0])! }
                let diff = ((shown(v) - shown(n)) * 10).rounded() / 10
                let text = NormalText.compare(v, normal: n, unit: unit)!
                if abs(diff) < 0.5 { #expect(text == "near normal") } else {
                    #expect(text.hasPrefix(abs(diff).formatted(.number.precision(.fractionLength(1))) + "°"))
                }
            }
        }
    }

    @Test func dayLine() throws {
        let day = try NormalsFogFixture.forecast().days[0]  // high 2.5, low -1.1; normal 2.0, -2.3
        #expect(NormalText.line(day, unit: .celsius) == "High 0.5° above normal · low 1.2° above normal")
    }

    @Test func noNormalNoLine() throws {
        let day = try Fixture.forecast().days[0]
        #expect(day.normal == nil && NormalText.line(day, unit: .celsius) == nil)
    }

    @Test func aBadNormalIsDroppedNotTheDay() throws {
        var object = try JSONSerialization.jsonObject(with: NormalsFogFixture.data()) as! [String: Any]
        var days = object["days"] as! [[String: Any]]
        days[0]["normal"] = "warm"
        object["days"] = days
        let forecast = try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
        #expect(forecast.days[0].normal == nil && forecast.days[0].high == 2.5)
    }
}

@MainActor
struct FogTests {
    @Test func realFileWithNoFogShowsNothing() throws {
        let fog = try #require(try NormalsFogFixture.forecast().fog)
        let now = utc("2026-11-29T16:30:00Z")
        #expect(fog.mentions.isEmpty && fog.activeAlerts(now: now).isEmpty)
        #expect(fog.credit == "Data Source: Environment and Climate Change Canada")
    }

    @Test func mentionsByDayAndPart() throws {
        let fog = try #require(try SampleFogFixture.forecast().fog)
        let now = utc("2026-11-29T16:30:00Z")
        let monday = LocalDate("2026-11-30")!, sunday = LocalDate("2026-11-29")!
        #expect(fog.mentions(on: monday, now: now).map(\.text) == ["Fog patches dissipating in the morning."])
        #expect(fog.mentions(date: sunday, slot: 1, now: now).map(\.periodName) == ["Today"])
        #expect(fog.mentions(date: monday, slot: 0, now: now).map(\.periodName) == ["Tonight"])
        #expect(fog.mentions(date: sunday, slot: 2, now: now).isEmpty)
        #expect(FogText.sentence(fog.mentions(on: monday, now: now)[0]) == "Monday: Fog patches dissipating in the morning.")
        #expect(FogText.short(fog.mentions) == "Fog")
    }

    @Test func pastMentionsAndExpiredAlertsAreHidden() throws {
        let fog = try #require(try SampleFogFixture.forecast().fog)
        let later = utc("2026-11-29T19:30:00Z")  // 12:30 PM in Kitimat
        #expect(fog.mentions(date: LocalDate("2026-11-29")!, slot: 1, now: later).isEmpty)
        #expect(fog.activeAlerts(now: utc("2026-11-29T16:30:00Z")).map(\.description) == ["YELLOW ADVISORY - FOG"])
        #expect(fog.activeAlerts(now: later).isEmpty)  // expired 19:01 UTC
    }

    @Test func aForecastOlderThanADayShowsNothing() throws {
        let fog = try #require(try SampleFogFixture.forecast().fog)  // issued 12:00 UTC
        let next = utc("2026-11-30T12:01:00Z")
        #expect(!fog.isCurrent(now: next))
        #expect(fog.mentions(on: LocalDate("2026-11-30")!, now: next).isEmpty)
    }

    @Test func missingOrBadBlockMeansNoFog() throws {
        #expect(try Fixture.forecast().fog == nil)
        var object = try JSONSerialization.jsonObject(with: SampleFogFixture.data()) as! [String: Any]
        object["fog"] = ["source": 1]
        let forecast = try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
        #expect(forecast.fog == nil && forecast.days.count == 14)
    }

    @Test func issuedLineIsShort() throws {
        let fog = try #require(try SampleFogFixture.forecast().fog)
        let tz = try #require(TimeZone(identifier: "America/Vancouver"))
        #expect(FogText.issued(fog, timeZone: tz).hasPrefix("Issued 5:00"))
    }

    @Test func mistAlone() {
        let m = FogForecast.Mention(date: LocalDate("2026-11-30")!, period: "day", periodName: "Monday", kind: "mist",
                                    text: "Mist.", parts: [], from: .now, to: .now)
        #expect(FogText.short([m]) == "Mist")
    }
}
