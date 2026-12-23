import Foundation
import Testing
@testable import WeatherConsensus

/// The rain ribbon, the next-24-hours windows, the summary line and the typed day amounts (owner, 28 Nov 2026).
struct NextDayTests {
    private let utc = TimeZone(identifier: "UTC")!
    private let start = ISO8601DateFormatter().date(from: "2026-12-01T00:00:00Z")!

    private func hours(_ mm: [Double], condition: WeatherCondition = .rain, chance: Int = 80, cloud: Int = 90) -> [ForecastHour] {
        mm.enumerated().map { i, v in
            ForecastHour(time: start.addingTimeInterval(Double(i) * 3600), hours: 1,
                         condition: v >= 0.05 ? condition : .cloudy, temp: Double(i % 6),
                         feelsLike: nil, precipChance: v >= 0.05 ? chance : 10, precipMM: v, windKMH: nil, cloudPct: cloud)
        }
    }

    private let claim = try! Regex(#"(?i)accura|verified|tested|checked against|reliable|precise"#)
    private let promise = try! Regex(#"(?i)\bevery (hour|night|morning|evening|week)\b|\bhourly\b|\bnightly\b|\bdaily\b"#)

    // MARK: Day parts

    @Test func partsSplitAtLocalSixHourMarks() {
        let parts = DayPart.split(hours(Array(repeating: 0, count: 30)), timeZone: utc)
        #expect(parts.count == 4)
        #expect(parts.map(\.slot) == [0, 1, 2, 3])
        #expect(parts.map(\.name) == ["Night", "Morning", "Afternoon", "Evening"])
        #expect(parts.allSatisfy { $0.hours.count == 6 })
        #expect(parts[0].temp == 2.5)   // mean of 0...5
    }

    @Test func partTakesItsWettestConditionAndTotal() {
        var mm = Array(repeating: 0.0, count: 24)
        mm[7] = 1.2; mm[8] = 0.6
        let morning = DayPart.split(hours(mm), timeZone: utc)[1]
        #expect(morning.condition == .rain)
        #expect(abs((morning.total ?? -1) - 1.8) < 0.001)
        #expect(morning.chance == 80)
        let night = DayPart.split(hours(mm), timeZone: utc)[0]
        #expect(night.condition == .cloudy && night.total == 0)
    }

    // MARK: Summary line

    @Test func dryDaySaysDryAndTheSky() {
        let s = DaySummary.sentence(hours(Array(repeating: 0, count: 12)), unit: .millimetres, timeZone: utc)
        #expect(s == "Dry for the next 12 hours, cloudy.")
        #expect(DaySummary.sentence(hours(Array(repeating: 0, count: 12), cloud: 50), unit: .millimetres, timeZone: utc)
                == "Dry for the next 12 hours, partly cloudy.")
    }

    @Test func wetSpellNamesKindTimeAmountAndAfter() throws {
        let s = try #require(DaySummary.sentence(hours([0, 0, 0.4, 0.6, 0.3, 0, 0, 0, 0, 0, 0, 0]), unit: .millimetres, timeZone: utc))
        #expect(s.hasPrefix("Light rain from "))
        #expect(s.contains("about 1\u{00A0}mm"))            // 0.4 + 0.6 + 0.3 = 1.3 mm
        let small = try #require(DaySummary.sentence(hours([0, 0.2, 0.3, 0, 0, 0, 0, 0, 0, 0, 0, 0]), unit: .millimetres, timeZone: utc))
        #expect(small.contains("under 1\u{00A0}mm"))
        #expect(s.hasSuffix("Then dry, cloudy."))
        let broken = try #require(DaySummary.sentence(hours([0.4, 0, 0.6, 0, 0, 0, 0, 0, 0, 0, 0, 0]), unit: .millimetres, timeZone: utc))
        #expect(broken.contains("on and off from"))
    }

    @Test func summaryKindsFollowTheRateBandsAndType() {
        #expect(DaySummary.kindWords(hours([3.0])) == "Rain")
        #expect(DaySummary.kindWords(hours([8.0])) == "Heavy rain at times")
        #expect(DaySummary.kindWords(hours([1.0], condition: .snow)) == "Snow")
        #expect(DaySummary.kindWords(hours([1.0], condition: .mixed)) == "Rain and snow")
        #expect(DaySummary.amountWords(3.4, snow: true, unit: .millimetres) == "about 3\u{00A0}cm")
        #expect(DaySummary.amountWords(4.4, snow: false, unit: .millimetres) == "about 4\u{00A0}mm")
    }

    @Test func summaryMakesNoClaimAndNoPromise() throws {
        for s in [DaySummary.sentence(hours([0, 2, 3, 9, 0, 0, 0, 0, 0, 0, 0, 0]), unit: .millimetres, timeZone: utc),
                  DaySummary.sentence(hours(Array(repeating: 0, count: 12)), unit: .inches, timeZone: utc)].compactMap({ $0 }) {
            #expect(s.firstMatch(of: claim) == nil, "\(s)")
            #expect(s.firstMatch(of: promise) == nil, "\(s)")
        }
    }

    // MARK: Rain ribbon

    @Test func ribbonBandsFollowECCCRateBandsAndType() {
        let h = hours([0, 1, 2.5, 2.6, 7.6])
        #expect(h.map(RibbonText.band) == [.none, .light, .light, .moderate, .heavy])
        #expect(RibbonText.band(hours([1], condition: .snow)[0]) == .snow)
        #expect(RibbonText.band(hours([1], condition: .mixed)[0]) == .mixed)
    }

    @Test func ribbonHeightIsSquareRootAndCapped() {
        #expect(RibbonText.level(0) == 0)
        #expect(RibbonText.level(0.01) == 0)
        #expect(abs(RibbonText.level(1.5) - 0.5) < 0.001)
        #expect(RibbonText.level(20) == 1)
    }

    @Test func ribbonSummaryLine() {
        #expect(RibbonText.spell(hours([0, 0, 0]), unit: .millimetres, timeZone: utc) == "Dry")
        let s = RibbonText.spell(hours([0, 1.0, 3.0, 0]), unit: .millimetres, timeZone: utc)
        #expect(s.contains("about 4.0\u{00A0}mm, moderate at times"))
    }

    // MARK: Day amounts

    private func day(_ mm: Double?, _ condition: WeatherCondition?) throws -> PlaceForecast.Day {
        var d = try #require(try Fixture.forecast().days.first)
        d = PlaceForecast.Day(day: d.day, date: d.date, high: d.high, low: d.low, precipMM: mm, precipChance: d.precipChance,
                              certainty: d.certainty, tier: d.tier, weights: d.weights, conditionRaw: condition?.rawValue)
        return d
    }

    @Test func dayAmountsByType() throws {
        #expect(DayRowText.amount(try day(0, .cloudy), unit: .millimetres) == .init(kind: .dry, text: "Dry"))
        #expect(DayRowText.amount(try day(0.3, .cloudy), unit: .millimetres) == .init(kind: .rain, text: "<1\u{00A0}mm"))
        #expect(DayRowText.amount(try day(6.4, .rain), unit: .millimetres) == .init(kind: .rain, text: "6\u{00A0}mm"))
        #expect(DayRowText.amount(try day(11.3, .snow), unit: .millimetres) == .init(kind: .snow, text: "≈11\u{00A0}cm"))
        #expect(DayRowText.amount(try day(0.3, .snow), unit: .millimetres) == .init(kind: .snow, text: "<1\u{00A0}cm"))
        #expect(DayRowText.amount(try day(10.1, .mixed), unit: .millimetres) == .init(kind: .mixed, text: "10\u{00A0}mm"))
        #expect(DayRowText.amount(try day(25.4, .snow), unit: .inches) == .init(kind: .snow, text: "≈10.0\u{00A0}in"))
    }

    /// 11 Dec 2026 as published on 29 Nov: 9.5 mm, 0.35 of it snow: rain 6 mm, snow ≈3 cm (10 to 1).
    @Test func rainAndSnowDaySplitsWithTheSnowShare() throws {
        var mixed = try day(9.5, .mixed)
        mixed.snowShare = 0.35
        #expect(DayRowText.amount(mixed, unit: .millimetres) == .init(kind: .mixed, text: "6\u{00A0}mm", snowText: "≈3\u{00A0}cm"))
        #expect(DayRowText.amount(mixed, unit: .inches).snowText == "≈1.3\u{00A0}in")
        let label = DayRowText.label(mixed)
        #expect(label.contains("Rain 6\u{00A0}mm, snow about 3\u{00A0}cm"), "\(label)")
        // Snow days and rain days ignore the share; a share outside 0 to 1 is not used.
        var snow = try day(11.3, .snow)
        snow.snowShare = 0.9
        #expect(DayRowText.amount(snow, unit: .millimetres) == .init(kind: .snow, text: "≈11\u{00A0}cm"))
        mixed.snowShare = 1.4
        #expect(DayRowText.amount(mixed, unit: .millimetres) == .init(kind: .mixed, text: "10\u{00A0}mm"))
    }

    @Test func publishedSnowDepthReplacesTheTenToOneGuess() throws {
        var storm = try day(47.2, .snow)
        storm.snowShare = 0.83
        storm.snowCM = 34.6
        #expect(DayRowText.amount(storm, unit: .millimetres) == .init(kind: .snow, text: "≈35\u{00A0}cm"))
        var mixed = try day(10, .mixed)
        mixed.snowShare = 0.78
        mixed.snowCM = 2.7
        #expect(DayRowText.amount(mixed, unit: .millimetres) == .init(kind: .mixed, text: "7\u{00A0}mm", snowText: "≈3\u{00A0}cm"))
        #expect(DayRowText.showsAmount(mixed))
        storm.snowCM = 0.4
        #expect(!DayRowText.showsAmount(storm))
    }

    @Test func snowDepthDecodesAndIsOptional() throws {
        var object = try Fixture.jsonObject()
        var days = object["days"] as! [[String: Any]]
        days[0]["snow_cm"] = 34.6
        object["days"] = days
        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(forecast.days[0].snowCM == 34.6)
        #expect(forecast.days[1].snowCM == nil)
    }

    @Test func snowShareDecodesAndIsOptional() throws {
        var object = try Fixture.jsonObject()
        var days = object["days"] as! [[String: Any]]
        days[0]["snow_share"] = 0.35
        object["days"] = days
        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(forecast.days[0].snowShare == 0.35)
        #expect(forecast.days[1].snowShare == nil)
    }

    @Test func skyBreaksDecodesAndIsOptional() throws {
        var object = try Fixture.jsonObject()
        var days = try #require(object["days"] as? [[String: Any]])
        days[0]["condition"] = "cloudy"
        days[0]["sky_breaks"] = true
        days[1]["condition"] = "cloudy"
        days[1].removeValue(forKey: "sky_breaks")
        days[2]["condition"] = "partly"
        days[2]["sky_breaks"] = true
        days[3]["condition"] = "cloudy"
        days[3]["sky_breaks"] = "yes"
        object["days"] = days
        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(forecast.days[0].skyBreaks == true)
        #expect(forecast.days[0].hasSunnyBreaks)
        #expect(forecast.days[1].skyBreaks == nil)
        #expect(!forecast.days[1].hasSunnyBreaks)
        #expect(forecast.days[2].skyBreaks == true)
        #expect(!forecast.days[2].hasSunnyBreaks)
        #expect(forecast.days[3].skyBreaks == nil)
        #expect(!forecast.days[3].hasSunnyBreaks)
    }
}
