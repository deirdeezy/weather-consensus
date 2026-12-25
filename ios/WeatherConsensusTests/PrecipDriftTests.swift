import Foundation
import Testing
@testable import WeatherConsensus

/// The wave under Next 24 hours. The same numbers are checked in tests/web/outlook.test.mjs.
struct PrecipDriftTests {
    private func hour(_ mm: Double?, _ condition: WeatherCondition, snow: Double? = nil, temp: Double = 1) -> ForecastHour {
        ForecastHour(time: .now, hours: 1, condition: condition, temp: temp, feelsLike: nil, precipChance: 90, precipMM: mm,
                     windKMH: nil, snowCM: snow)
    }

    @Test func snowDepthIsUsedAndTheRestIsRain() {
        #expect(PrecipDrift.water(hour(10, .mixed, snow: 2.5)) == .init(rain: 7.5, snow: 2.5))
        #expect(PrecipDrift.water(hour(1.4, .snow, snow: 1.3)) == .init(rain: 0, snow: 1.3))
        #expect(PrecipDrift.water(hour(10, .mixed)) == .init(rain: 5, snow: 5))
        #expect(PrecipDrift.water(hour(3, .rain)) == .init(rain: 3, snow: 0))
        #expect(PrecipDrift.water(hour(nil, .snow)) == .init())
    }

    @Test func theWaveFollowsTheHoursAndNeverPassesThem() {
        let drift = PrecipDrift([[.init(rain: 0, snow: 1.5), .init(rain: 1.5, snow: 4.5)], [.init(rain: 1.5, snow: 0), .init()]])
        #expect(drift.marks.map(\.x) == [0.25, 0.75, 1.25, 1.75])
        #expect(drift.marks.map(\.top) == [0.5, 1, 0.5, 0])
        #expect(drift.marks.map(\.rain) == [0, 0.25, 0.5, 0])
        #expect(drift.heights(at: 0).top == 0.5 && drift.heights(at: 2).top == 0)
        for k in 0...200 {
            let at = drift.heights(at: Double(k) / 100)
            #expect((0...1).contains(at.top) && at.rain >= 0 && at.rain <= at.top)
        }
        #expect(abs(drift.heights(at: 0.5).top - 0.75) < 1e-9)
        #expect(abs(drift.heights(at: 1.0).rain - 0.375) < 1e-9 || drift.heights(at: 1.0).rain > 0.25)
        #expect(PrecipDrift([[.init()], [.init()]]).isDry)
    }

    @Test func amountsReadPlainly() {
        func words(_ hours: [ForecastHour], _ unit: RainUnit = .millimetres) -> OutlookAmounts? {
            OutlookAmounts(total: DayPart(id: "x", slot: 0, hours: hours).total, hours.map(PrecipDrift.water).reduce(.init(), +), unit: unit)
        }
        #expect(words([hour(8, .snow, snow: 7.6), hour(4, .rain)]) .map { [$0.snow, $0.rain] } == ["≈8\u{00A0}cm", "4\u{00A0}mm"])
        #expect(words([hour(12, .snow, snow: 11.8), hour(0.4, .rain)])?.rain == nil)
        #expect(words([hour(0.3, .rain)])?.rain == "<1\u{00A0}mm")
        #expect(words([hour(0, .cloudy)]) == nil)
        #expect(words([hour(nil, .rain)]) == nil)
    }

    /// The same case as tests/web/outlook.test.mjs: half a millimetre each of snow and rain is not dry.
    @Test func aDaysWaterComesFromItsSplitItsWordOrItsTemperature() throws {
        func day(_ mm: Double?, _ word: String, share: Double? = nil, snow: Double? = nil, high: Double = 2.1, low: Double = -0.6) throws -> PlaceForecast.Day {
            let d = try #require(try Fixture.forecast().days.first)
            return PlaceForecast.Day(day: d.day, date: d.date, high: high, low: low, precipMM: mm, precipChance: d.precipChance, certainty: d.certainty,
                                     tier: d.tier, weights: d.weights, conditionRaw: word, snowShare: share, snowCM: snow)
        }
        let half = PrecipDrift.water(try day(1.1, "cloudy"))
        #expect(abs(half.rain - 0.55) < 1e-9 && abs(half.snow - 0.55) < 1e-9)
        let words = OutlookAmounts(total: 1.1, half, unit: .millimetres)
        #expect(words?.snow == "≈1\u{00A0}cm" && words?.rain == "<1\u{00A0}mm")
        #expect(PrecipDrift.water(try day(9, "snow", share: 0.88, snow: 6)) == .init(rain: 3, snow: 6))
        #expect(PrecipDrift.water(try day(8, "cloudy", high: -2, low: -7)) == .init(rain: 0, snow: 8))
        #expect(PrecipDrift.water(try day(nil, "rain")) == .init())
        #expect(PrecipDrift([[.init(rain: 15, snow: 0)]], full: PrecipDrift.fullDay).marks[0].top == 0.5)
    }

    @Test func anHourReadsInTenths() {
        let words = OutlookAmounts(hour: .init(rain: 0.4, snow: 1.26), unit: .millimetres)
        #expect(words?.snow == "1.3\u{00A0}cm" && words?.rain == "0.4\u{00A0}mm")
        #expect(OutlookAmounts(hour: .init(rain: 12.3, snow: 0), unit: .millimetres)?.rain == "12\u{00A0}mm")
        #expect(OutlookAmounts(hour: .init(rain: 0, snow: 0.05), unit: .inches)?.snow == "<0.1\u{00A0}in")
        #expect(OutlookAmounts(hour: .init(), unit: .millimetres) == nil)
    }
}
