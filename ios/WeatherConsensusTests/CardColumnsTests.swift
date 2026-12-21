import CoreGraphics
import Foundation
import Testing
@testable import WeatherConsensus

struct CardColumnsTests {
    @Test func threeColumnsGiveMostWidthToTheDays() {
        let widths = CardColumns.widths(800, parts: true, hours: true)
        #expect(widths.count == 3)
        #expect(widths[2] > widths[0] && widths[0] > widths[1])
        #expect(widths.reduce(0, +) == 800)
    }

    @Test func hourlyWindowKeepsTheCurrentHourAndDoesNotFillGapsWithLaterHours() {
        let start = Date(timeIntervalSince1970: 1_798_000_000)
        let entries = (-1...15).map { offset in
            ForecastHour(time: start + Double(offset * 3600), hours: 1, condition: nil, temp: nil,
                         feelsLike: nil, precipChance: nil, precipMM: nil, windKMH: nil)
        }
        #expect(HourlyText.nextTwelve(entries, now: start + 600) == Array(entries[1...12]))
        let gap = entries.filter { $0.time != start + 3600 }
        #expect(HourlyText.nextTwelve(gap, now: start + 600).count == 11)
    }

    @Test func absentSectionsLeaveNoGap() {
        #expect(CardColumns.widths(810, parts: false, hours: false) == [810])
        let widths = CardColumns.widths(810, parts: false, hours: true)
        #expect(widths.count == 2 && widths.reduce(0, +) == 810)
    }

    @Test func amountsUseUnroundedMetricThresholds() {
        #expect(!DayRowText.showsAmount(mm: nil))
        #expect(!DayRowText.showsAmount(mm: 0.99))
        #expect(DayRowText.showsAmount(mm: 1))
        #expect(!DayRowText.showsAmount(mm: 1.8, snowShare: 0.5))
        #expect(DayRowText.showsAmount(mm: 2, snowShare: 0.5))
        #expect(DayRowText.showsAmount(mm: 1.5, snowShare: 0.8))
    }
}
