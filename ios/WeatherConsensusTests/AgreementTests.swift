import Foundation
import Testing
@testable import WeatherConsensus

/// SAMPLE data: the real Kitimat file of 28 Nov 2026 05:57 UTC with made-up model values and agreement added
/// (`Fixtures/fixture-sample-agreement-kitimat-2026-11-28T0557Z.json`). It tests that the app reads the new fields; it
/// says nothing about any forecast.
enum AgreementFixture {
    static let name = "fixture-sample-agreement-kitimat-2026-11-28T0557Z"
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

/// To-do #93: model agreement. How closely the models match each other; never an accuracy, never Certainty.
@MainActor
struct AgreementTests {
    // MARK: decoding

    @Test func fileWithTheFieldsDecodesAgreementAndEachModel() throws {
        let f = try AgreementFixture.forecast()
        let hours = try #require(f.hourly).entries
        let blocks = try #require(f.blocks).entries
        #expect(hours.count == 48 && blocks.count == 16)
        #expect(hours.allSatisfy { $0.agreement != nil } && blocks.allSatisfy { $0.agreement != nil })
        let first = hours[0]
        #expect(first.bySource.count == 9)
        #expect(first.bySource["ecmwf_ifs"]?.temp == 5.7)
        #expect(blocks[0].bySource["gfs_seamless"]?.precipMM != nil)
    }

    @Test func fileWithoutTheFieldsStillDecodesWithNoBadge() throws {
        let f = try BetaFixture.forecast()
        let entries = f.hourlyStrip
        #expect(entries.count == 64)
        #expect(entries.allSatisfy { $0.agreement == nil && $0.bySource.isEmpty })
        #expect(entries.allSatisfy { Agreement.detail($0, title: "x", sources: f.sources) == nil })
    }

    @Test func aBrokenFieldIsDroppedWithoutTouchingTheForecast() throws {
        var object = try JSONSerialization.jsonObject(with: AgreementFixture.data()) as! [String: Any]
        var hourly = object["hourly"] as! [String: Any]
        hourly["agreement"] = "not a list"
        hourly["by_source"] = ["ecmwf_ifs": 5]
        object["hourly"] = hourly
        let f = try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
        let hours = try #require(f.hourly).entries
        #expect(hours.count == 48 && hours[0].temp != nil)
        #expect(hours.allSatisfy { $0.agreement == nil && $0.bySource.isEmpty })
    }

    @Test func aShortColumnGivesNilNotACrash() throws {
        var object = try JSONSerialization.jsonObject(with: AgreementFixture.data()) as! [String: Any]
        var hourly = object["hourly"] as! [String: Any]
        hourly["agreement"] = [80, NSNull(), 250]
        object["hourly"] = hourly
        let hours = try #require(ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object)).hourly).entries
        #expect(hours[0].agreement == 80 && hours[1].agreement == nil)
        #expect(hours[2].agreement == nil)    // out of range
        #expect(hours[40].agreement == nil)   // past the end of the column
    }

    // MARK: the rule

    @Test(arguments: [(100, CertaintyTier.high), (75, .high), (74, .medium), (50, .medium), (49, .low), (0, .low)])
    func tiersReuseCertaintys(percent: Int, expected: CertaintyTier) {
        #expect(Agreement.tier(percent) == expected)
    }

    @Test func shareWithinTwoDegreesAsAWholePercent() {
        #expect(Agreement.percent(published: 5.0, temps: [5.0, 6.9, 3.1, 7.5]) == 75)
        #expect(Agreement.percent(published: 5.0, temps: [5.0, 5.0, 9.0]) == 67)
        #expect(Agreement.percent(published: 0.0, temps: [3.0, -3.0, 5.0]) == 0)
    }

    @Test func allModelsWithinTwoDegreesCapsAtNinetyNine() {
        #expect(Agreement.percent(published: 5.0, temps: [5.0, 5.0, 5.0]) == 99)
        #expect(Agreement.percent(published: 5.0, temps: [4.0, 5.0, 6.0, 5.5, 4.5]) == 99)
    }

    @Test func exactlyTwoDegreesIsWithinDespiteDecimals() {
        #expect(Agreement.percent(published: 19.1, temps: [21.1, 17.1, 19.1]) == 99)
        #expect(Agreement.percent(published: 20.0, temps: [22.0, 18.0, 20.0]) == 99)
        #expect(Agreement.isWithin(22.0, of: 20.0))
        #expect(!Agreement.isWithin(22.1, of: 20.0))
        #expect(Agreement.isWithin(18.0, of: 20.0))
        #expect(!Agreement.isWithin(17.9, of: 20.0))
    }

    @Test func fewerThanThreeModelsGivesNone() {
        #expect(Agreement.percent(published: 5.0, temps: [5.0, 5.0]) == nil)
        #expect(Agreement.percent(published: 5.0, temps: []) == nil)
        #expect(Agreement.percent(published: nil, temps: [5.0, 5.0, 5.0]) == nil)
    }

    @Test func theFilesNumberIsWhatTheListRecounts() throws {
        let f = try AgreementFixture.forecast()
        for entry in f.hourlyStrip {
            let detail = try #require(Agreement.detail(entry, title: "t", sources: f.sources))
            #expect(Agreement.percent(published: detail.published, temps: detail.models.compactMap(\.temp)) == entry.agreement,
                    "\(entry.time)")
        }
    }

    // MARK: the popup's text

    @Test func circleSpreadIsOverlappedAt99ApartAt50AndLinearInBetween() {
        #expect(Agreement.circleSpread(percent: 100) == 0)
        #expect(Agreement.circleSpread(percent: 99) == 0)
        #expect(Agreement.circleSpread(percent: 50) == 1)
        #expect(Agreement.circleSpread(percent: 49) == 1)
        #expect(Agreement.circleSpread(percent: 0) == 1)
        let mid = Agreement.circleSpread(percent: 75)
        #expect(abs(mid - Double(99 - 75) / 49.0) < 1e-12)
        // Strictly linear step between 50 and 99.
        let step = 1.0 / 49.0
        for p in 50..<99 {
            let diff = Agreement.circleSpread(percent: p) - Agreement.circleSpread(percent: p + 1)
            #expect(abs(diff - step) < 1e-12, "step at \(p)")
        }
    }

    @Test func theLineChoiceFollowsTheTier() {
        func line(_ percent: Int, within: Int, of total: Int, unit: TemperatureUnit = .celsius) -> String {
            let models = (0..<total).map {
                Agreement.Model(id: "m\($0)", label: "M\($0)", temp: 5, precipMM: 0, within: $0 < within)
            }
            return Agreement.line(.init(title: "t", percent: percent, published: 5, publishedPrecipMM: 0, models: models), unit: unit)
        }
        let high = line(78, within: 7, of: 9)
        #expect(high.contains("7 of 9 sources within 2\u{00A0}°C of our number."))
        #expect(high.hasSuffix("Sources agree closely."))
        #expect(line(56, within: 5, of: 9).hasSuffix("Sources agree in part, so some change is possible."))
        #expect(line(33, within: 3, of: 9).hasSuffix("Sources disagree, so expect changes."))
        #expect(line(78, within: 7, of: 9, unit: .fahrenheit).contains("within 3.6\u{00A0}°F"))
    }

    @Test func noListMeansNoCount() {
        let none = Agreement.Detail(title: "t", percent: 90, published: 5, publishedPrecipMM: nil, models: [])
        #expect(Agreement.line(none, unit: .celsius) == "Sources agree closely.")
    }

    @Test func theTextNeverSaysCertaintyOrAccuracyAsAClaim() {
        let none = Agreement.Detail(title: "t", percent: 90, published: 5, publishedPrecipMM: nil, models: [])
        for text in [Agreement.line(none, unit: .celsius), Agreement.spoken(90)] {
            #expect(!text.localizedCaseInsensitiveContains("certain"))
            #expect(!text.localizedCaseInsensitiveContains("accura"))
        }
        #expect(Agreement.spoken(78) == "Consensus strength 78 percent, high")
        #expect(Agreement.spoken(60) == "Consensus strength 60 percent, medium")
        #expect(Agreement.spoken(10) == "Consensus strength 10 percent, low")
    }

    // MARK: the list

    @Test func modelsKeepTheFilesOrderAndMarkTheOnesWithinTwoDegrees() throws {
        let f = try AgreementFixture.forecast()
        let hourly = try #require(f.hourly)
        let entry = try #require(hourly.entries.first)
        let detail = try #require(Agreement.detail(entry, title: "t", sources: f.sources))
        #expect(detail.models.map(\.id) == f.sources.map(\.id).filter { $0 != "normal" })
        #expect(detail.models.first?.label == "ECMWF IFS")
        for m in detail.models {
            #expect(m.within == m.temp.map { abs($0 - (detail.published ?? 0)) <= 2.000001 })
        }
        #expect(detail.within == detail.models.filter { $0.within == true }.count)
    }

    // MARK: a part of the day (Next 24 hours)

    private func hour(_ i: Int, temp: Double, models: [String: Double]) -> ForecastHour {
        ForecastHour(time: Date(timeIntervalSince1970: 1_800_000_000 + Double(i) * 3600), hours: 1, condition: .cloudy,
                     temp: temp, feelsLike: temp, precipChance: 0, precipMM: 0.1, windKMH: 5,
                     bySource: models.mapValues { SourceValue(temp: $0, precipMM: 0.1) })
    }

    @Test func aPartCountsEachModelsMeanOverItsHours() throws {
        // b is 4.5 degrees warm in one of three hours: its mean is 1.5 away, so it still counts as within 2.
        let hours = [hour(0, temp: 5, models: ["a": 5, "b": 9.5, "c": 5]),
                     hour(1, temp: 5, models: ["a": 5, "b": 5, "c": 5]),
                     hour(2, temp: 5, models: ["a": 5, "b": 5, "c": 5])]
        let d = try #require(Agreement.detail(hours, title: "Afternoon", sources: []))
        #expect(d.percent == 99)
        #expect(d.models.first { $0.id == "b" }?.temp == 6.5)
        #expect(d.models.first { $0.id == "b" }?.precipMM == 0.3)
        #expect(d.publishedPrecipMM == 0.3)
    }

    @Test func aPartNeedsAModelInEveryHourAndThreeModels() {
        var hours = [hour(0, temp: 5, models: ["a": 5, "b": 5, "c": 5]),
                     hour(1, temp: 5, models: ["a": 5, "b": 5, "c": 5])]
        #expect(Agreement.detail(hours, title: "t", sources: []) != nil)
        hours[1] = hour(1, temp: 5, models: ["a": 5, "b": 5])     // c has no second hour: only 2 models left
        #expect(Agreement.detail(hours, title: "t", sources: []) == nil)
        #expect(Agreement.detail([], title: "t", sources: []) == nil)
    }

    @Test func aWideSpreadLowersIt() throws {
        let hours = [hour(0, temp: 5, models: ["a": 5, "b": 8, "c": 2, "d": 5])]
        let d = try #require(Agreement.detail(hours, title: "t", sources: []))
        #expect(d.percent == 50 && d.tier == .medium)
    }
}
