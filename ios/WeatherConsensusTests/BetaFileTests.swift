import Foundation
import Testing
@testable import WeatherConsensus

/// A real place file with the beta fields (today, hourly, blocks, days[].condition, verification), published by the
/// backend on 28 Nov 2026 05:57 UTC from a copy of the `data` branch with commit 569f3ee. Real data, not sample data.
/// File: `Fixtures/fixture-kitimat-beta-2026-11-28T0557Z.json`.
enum BetaFixture {
    static let name = "fixture-kitimat-beta-2026-11-28T0557Z"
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
struct BetaFileTests {
    /// The app as it was before the beta UI reads the new file: every existing field decodes.
    @Test func fileWithTheBetaFieldsDecodes() throws {
        let forecast = try BetaFixture.forecast()
        #expect(forecast.days.count == 14)
        #expect(forecast.now != nil)
        #expect(forecast.trackRecord != nil)
        #expect(forecast.days.first?.high != nil)
    }
}

@MainActor
struct BetaDecodingTests {
    @Test func everyDayHasItsCondition() throws {
        let days = try BetaFixture.forecast().days
        #expect(days.allSatisfy { $0.condition != nil })
        #expect(days.first?.condition == .rain)
    }

    @Test func hourlyIs48HoursThen16BlocksOf3Hours() throws {
        let f = try BetaFixture.forecast()
        let hours = try #require(f.hourly).entries
        let blocks = try #require(f.blocks).entries
        #expect(hours.count == 48 && blocks.count == 16)
        #expect(hours.allSatisfy { $0.hours == 1 } && blocks.allSatisfy { $0.hours == 3 })
        #expect(blocks.first?.time == hours.last?.time.addingTimeInterval(3600))
        #expect(f.hourlyStrip.count == 64)
        #expect(hours.first?.condition == .cloudy)
    }

    @Test func todayAndNowConditionDecode() throws {
        let f = try BetaFixture.forecast()
        let today = try #require(f.today)
        #expect(today.high == 8.4 && today.low == 4.8 && today.verified == false)
        #expect(f.now?.condition?.condition == .cloudy)
        #expect(f.now?.condition?.falling == false)
    }

    @Test func nothingIsMarkedVerified() throws {
        let v = try #require(try BetaFixture.forecast().verification)
        #expect(v.verified == [] && v.conditionsVerified == [])
        #expect(!v.isVerified("hourly") && !v.isVerified("days.condition"))
    }

    @Test func unknownConditionShowsNoneAndABrokenBlockNeverTouchesTheForecast() throws {
        var object = try JSONSerialization.jsonObject(with: BetaFixture.data()) as! [String: Any]
        var days = object["days"] as! [[String: Any]]
        days[0]["condition"] = "thunder"
        object["days"] = days
        object["hourly"] = ["time": "not a list"]
        object["today"] = 42
        let f = try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
        #expect(f.days[0].condition == nil && f.days.count == 14)
        #expect(f.hourly == nil && f.today == nil && f.blocks != nil)
    }

    @Test func shortColumnsGiveNilsNotCrashes() {
        let t = Date(timeIntervalSince1970: 1_800_000_000)
        let s = ForecastSeries(stepH: 1, time: [t, t.addingTimeInterval(3600)], condition: ["rain"], temp: [])
        #expect(s.entries.count == 2)
        #expect(s.entries[1].condition == nil && s.entries[0].temp == nil)
    }
}

@MainActor
struct BetaDisplayTests {
    @Test func dayAndMomentWords() {
        // The app's six condition words, the same everywhere, day or night (owner, 29 Nov 2026).
        let all: [WeatherCondition] = [.clear, .partly, .cloudy, .rain, .snow, .mixed]
        let words = ["Clear", "Partly cloudy", "Cloudy", "Rain", "Snow", "Rain and snow"]
        #expect(all.map(ConditionText.day) == words)
        for night in [false, true] {
            #expect(all.map { ConditionText.moment($0, night: night) } == words)
            #expect(all.map { ConditionText.now($0, night: night) } == words)
        }
    }

    @Test func dayRowReadsItsCondition() throws {
        let day = try #require(try BetaFixture.forecast().days.first)
        let label = DayRowText.label(day)
        #expect(label.contains(". Rain. "))
        // A file without conditions reads as before.
        let old = try #require(try Fixture.forecast().days.first)
        #expect(!DayRowText.label(old).contains("Rain."))
    }

    @Test func sunnyBreaksDayWordAndRowLabel() throws {
        #expect(ConditionText.day(.cloudy, sunnyBreaks: true) == "Cloudy with sunny breaks")
        #expect(ConditionText.day(.cloudy, sunnyBreaks: false) == "Cloudy")
        #expect(ConditionText.day(.rain, sunnyBreaks: true) == "Rain")

        let base = try #require(try BetaFixture.forecast().days.first)
        let day = PlaceForecast.Day(day: base.day, date: base.date, high: base.high, low: base.low,
                                    precipMM: base.precipMM, precipChance: base.precipChance,
                                    certainty: base.certainty, tier: base.tier, weights: base.weights,
                                    conditionRaw: "cloudy", normal: base.normal, snowShare: base.snowShare,
                                    scored: base.scored, bySource: base.bySource, skyBreaks: true)
        #expect(day.hasSunnyBreaks)
        #expect(DayRowText.label(day).contains(". Cloudy with sunny breaks. "))
        #expect(DayRowText.issueDateLabel(day, heading: "Today", units: .metric, beta: false)
            .contains("Cloudy with sunny breaks"))
    }

    /// The readings panel shows the forecast's wind, with its direction, when the station sends none.
    @Test func hourKeepsTheForecastWindDirection() throws {
        let json = #"{"step_h":1,"time":["2026-12-23T06:00:00Z","2026-12-23T07:00:00Z"],"temp":[1,2],"wind_kmh":[3,4],"wind_dir_deg":[45,null]}"#
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let hours = try decoder.decode(ForecastSeries.self, from: Data(json.utf8)).entries
        #expect(hours.map(\.windDirDeg) == [45, nil])
    }

    @Test func hourTileReadsTimeConditionTemperatureAndChance() throws {
        let entry = ForecastHour(time: Date(timeIntervalSince1970: 1_800_000_000), hours: 1, condition: .rain,
                                 temp: 4.6, feelsLike: 4.6, precipChance: 60, precipMM: 0.4, windKMH: 10)
        let spoken = HourlyText.spoken(entry, night: false, unit: .celsius, timeZone: .gmt)
        #expect(spoken.contains("rain") || spoken.contains("Rain"))
        #expect(spoken.contains("5°") && spoken.contains("60%"))
        #expect(HourlyText.chance(entry) == "60%")
        let dry = ForecastHour(time: entry.time, hours: 1, condition: .cloudy, temp: 4, feelsLike: 4,
                               precipChance: 22, precipMM: 0, windKMH: 5)
        #expect(HourlyText.chance(dry) == "22%")  // every tile shows its chance (owner, 29 Nov 2026)
        #expect(HourlyText.chanceStands(entry) && !HourlyText.chanceStands(dry))  // muted below 30%
    }

    @Test func passedHoursDropAndDaysAndBlocksGroupApart() throws {
        let f = try BetaFixture.forecast()
        let start = try #require(f.hourly?.time.first)
        let upcoming = HourlyText.upcoming(f.hourlyStrip, now: start.addingTimeInterval(90 * 60))
        #expect(upcoming.first?.time == start.addingTimeInterval(3600))
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "America/Vancouver")!
        let groups = HourlyText.groups(upcoming, place: f.place, calendar: calendar)
        #expect(groups.map(\.entries.count).reduce(0, +) == upcoming.count)
        let blockGroups = groups.filter { $0.entries.first?.hours == 3 }
        #expect(!blockGroups.isEmpty && blockGroups.allSatisfy { $0.entries.allSatisfy { $0.hours == 3 } })
        #expect(blockGroups.allSatisfy { $0.title.contains("3-hour steps") })
    }

    @Test func todayHighAndLowLineForTheNowCard() throws {
        let line = try #require(NowText.today(try BetaFixture.forecast().today, unit: .celsius))
        #expect(line.high == "High 8°" && line.low == "Low 5°")
        #expect(NowText.today(nil, unit: .celsius) == nil)
    }

    @Test func iconLookFollowsCloudAndRainRate() {
        // Cloud only refines within the condition's class, so the icon never disagrees with the word.
        #expect(SkyLook.from(.clear) == .sunny)
        #expect(SkyLook.from(.clear, cloudPct: 5) == .sunny)
        #expect(SkyLook.from(.clear, cloudPct: 25) == .mostlySunny)
        #expect(SkyLook.from(.partly, cloudPct: 60) == .partly)
        // Cloudy is the cloud alone everywhere, as on the day rows: never a sun or moon (owner, 29 Nov 2026).
        #expect(SkyLook.from(.cloudy) == .overcast)
        #expect(SkyLook.from(.cloudy, cloudPct: 75) == .overcast)
        #expect(SkyLook.from(.cloudy, cloudPct: 95) == .overcast)
        // MANOBS 6.6.2.5.2: light 2.5 mm/h or less, moderate 2.6 to 7.5, heavy 7.6 or more.
        #expect(SkyLook.from(.rain, cloudPct: 100, rate: 2.5) == .lightRain)
        #expect(SkyLook.from(.rain, cloudPct: 100, rate: 2.6) == .rain)
        #expect(SkyLook.from(.rain, cloudPct: 100, rate: 7.5) == .rain)
        #expect(SkyLook.from(.rain, cloudPct: 100, rate: 7.6) == .heavyRain)
        #expect(SkyLook.from(.rain) == .rain)
        // Rain is the rain cloud alone, never a sun or moon, whatever the cloud (owner, 29 Nov 2026).
        #expect(SkyLook.from(.rain, cloudPct: 50, rate: 1) == .lightRain)
        #expect(SkyLook.from(.rain, cloudPct: 20) == .rain)
        #expect(SkyLook.from(.snow, cloudPct: 100, rate: 9) == .snow)
        #expect(SkyLook.from(.mixed) == .mixed)
    }

    @Test func hourShowsTypeAndRoughAmountWhenWet() {
        let t = Date(timeIntervalSince1970: 1_800_000_000)
        func hour(_ c: WeatherCondition?, mm: Double?, chance: Int? = 80, hours: Int = 1) -> ForecastHour {
            ForecastHour(time: t, hours: hours, condition: c, temp: 2, feelsLike: nil, precipChance: chance,
                         precipMM: mm, windKMH: nil)
        }
        #expect(HourlyText.amount(hour(.rain, mm: 1.24), unit: .millimetres)?.text == "1.2\u{00A0}mm")
        #expect(HourlyText.amount(hour(.rain, mm: 1.24), unit: .millimetres)?.kind == .rain)
        #expect(HourlyText.amount(hour(.snow, mm: 2.2), unit: .millimetres)?.text == "≈2\u{00A0}cm")
        #expect(HourlyText.amount(hour(.snow, mm: 0.3), unit: .millimetres)?.text == "≈<1\u{00A0}cm")
        #expect(HourlyText.amount(hour(.snow, mm: 2.54), unit: .inches)?.text == "≈1.0\u{00A0}in")
        #expect(HourlyText.amount(hour(.mixed, mm: 0.8), unit: .millimetres)?.kind == .mixed)
        // Dry or trace hours show nothing.
        #expect(HourlyText.amount(hour(.cloudy, mm: 0.4, chance: 10), unit: .millimetres) == nil)
        #expect(HourlyText.amount(hour(.rain, mm: 0.01), unit: .millimetres) == nil)
        #expect(HourlyText.amount(hour(.rain, mm: nil), unit: .millimetres) == nil)
        // A 3-hour block's rate is per hour.
        #expect(HourlyText.rate(hour(.rain, mm: 9, hours: 3)) == 3)
    }

    @Test func hoursDecodeCloudCover() throws {
        let f = try BetaFixture.forecast()
        let hours = f.hourly?.entries ?? []
        #expect(!hours.isEmpty && hours.allSatisfy { $0.cloudPct.map { (0...100).contains($0) } ?? true })
        #expect(hours.contains { $0.cloudPct != nil })
    }

    @Test func openedDayGetsItsOwnHoursAndStrongestWind() throws {
        let f = try BetaFixture.forecast()
        let vancouver = try #require(TimeZone(identifier: "America/Vancouver"))
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = vancouver
        for day in f.days.prefix(4) {
            let hours = DayRowText.hours(for: day.date, in: f.hourlyStrip, timeZone: vancouver)
            for h in hours {
                let p = calendar.dateComponents([.year, .month, .day], from: h.time)
                #expect(p.year == day.date.year && p.month == day.date.month && p.day == day.date.day)
            }
        }
        // Day 14 is past the hour-by-hour data: no hours, so no "Through the day" and no wind tile.
        let last = try #require(f.days.last)
        #expect(DayRowText.hours(for: last.date, in: f.hourlyStrip, timeZone: vancouver).isEmpty)
        #expect(DayRowText.strongestWind([]) == nil)
        let first = DayRowText.hours(for: f.days[0].date, in: f.hourlyStrip, timeZone: vancouver)
        #expect(DayRowText.strongestWind(first) == first.compactMap(\.windKMH).max())
    }

    @Test func openedDayCertaintyWordsAndDayLabels() throws {
        let f = try BetaFixture.forecast()
        let day = try #require(f.days.first(where: { $0.certainty != nil }))
        #expect(DayRowText.certaintyHead(day) == "\(ValueText.percent(day.certainty)) Certainty · \(ValueText.tier(day.certaintyTier))")
        #expect(DayRowText.certaintyNote(.celsius) == "Chance the high lands within 2\u{00A0}°C of our number"
                || DayRowText.certaintyNote(.celsius).hasPrefix("Chance the high lands within 2"))
        let claim = try Regex(#"(?i)accura|verified|tested|checked against|reliable|precise"#)
        #expect(DayRowText.certaintyNote(.celsius).firstMatch(of: claim) == nil)
        // Short labels over the strip; blocks say so.
        let groups = HourlyText.groups(f.hourlyStrip, place: f.place, now: f.hourlyStrip[0].time)
        #expect(HourlyText.shortTitle(groups[0], place: f.place, now: f.hourlyStrip[0].time) == "Today")
        let block = try #require(groups.first { $0.entries.first?.hours == 3 })
        #expect(HourlyText.shortTitle(block, place: f.place, now: f.hourlyStrip[0].time).hasSuffix("· 3 h steps"))
    }

    @Test func infoPopupNamesTheStationAndExplainsTheHighAndLow() throws {
        let f = try BetaFixture.forecast()
        let obs = try #require(f.now)
        let observed = try #require(obs.cardAsOf)
        let now = observed.addingTimeInterval(30 * 60)
        let age = ObservationAge(observedAt: observed, now: now)
        let vancouver = try #require(TimeZone(identifier: "America/Vancouver"))
        let lines = NowText.infoLines(obs, now: now, age: age, hasTodayForecast: true,
                                      timeZone: vancouver, locale: Locale(identifier: "en_CA"))
        #expect(lines.first?.hasPrefix("Observed at ") == true)
        let highLow = try #require(lines.first { $0.hasPrefix("Today's high and low mix what the station has measured since ") })
        #expect(!highLow.contains("midnight"))   // the station's day starts at 06 UTC, not midnight
        #expect(!lines.contains(UnverifiedInfoText.note))
        let claim = try Regex(#"(?i)accura|verified|tested|checked against|reliable|precise"#)
        for line in lines + [NowText.infoTitle] {
            #expect(line.firstMatch(of: claim) == nil, "\(line)")
        }
        #expect(UnverifiedInfoText.section(hasNextDay: true, hasHourly: true) == .nextDay)
        #expect(UnverifiedInfoText.section(hasNextDay: false, hasHourly: true) == .hourly)
        #expect(UnverifiedInfoText.section(hasNextDay: false, hasHourly: false) == .forecast)
    }

    @Test func noAccuracyClaimInTheBetaText() {
        let texts = [HourlyText.infoBody, ConditionText.day(.rain),
                     String(localized: "Today, observed so far and forecast")]
        let claim = try! Regex(#"(?i)accura|verified|tested|checked against|reliable|precise"#)
        for t in texts { #expect(t.firstMatch(of: claim) == nil, "\(t)") }
    }
}

@MainActor
struct LivingSkyConditionTests {
    @Test func skyFollowsTheMeasuredNowWhileItIsFresh() throws {
        let f = try BetaFixture.forecast()
        let observed = try #require(f.now?.observedAt)
        #expect(SkyWeather.from(f, now: observed.addingTimeInterval(600)) == .cloudy)
    }

    @Test func oldObservationHandsTheSkyToTheHourlyForecast() throws {
        let f = try BetaFixture.forecast()
        let hour = try #require(f.hourly?.entries[10])
        let sky = SkyWeather.from(f, now: hour.time.addingTimeInterval(60))
        #expect(sky == hour.condition.map(SkyWeather.from))
    }

    @Test func conditionMapsToTheSixSkies() {
        #expect(SkyWeather.from(.clear) == .clear && SkyWeather.from(.partly) == .partly)
        #expect(SkyWeather.from(.cloudy) == .cloudy && SkyWeather.from(.rain) == .rain)
        #expect(SkyWeather.from(.snow) == .snow && SkyWeather.from(.mixed) == .snow)
    }

    @Test func noConditionAnywhereMeansTimeOfDayOnly() throws {
        #expect(SkyWeather.from(try Fixture.forecast()) == nil)
    }
}
