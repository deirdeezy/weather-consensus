import CoreGraphics
import Foundation
import Testing
@testable import WeatherConsensus

struct CardColumnsTests {
    @Test func aWideWindowPutsNextDayBesideTheHours() {
        let widths = CardColumns.widths(1140, count: 2)
        #expect(widths[1] > 2 * widths[0] && widths[0] >= 312)
        #expect(widths.reduce(CardColumns.gap, +) == 1140)
        #expect(CardColumns.widths(756, count: 2) == [312, 422])
        #expect(CardColumns.widths(810, count: 1) == [810])
        #expect(CardColumns.widths(810, count: 0).isEmpty)
    }

    @Test func hourlyWindowKeepsTheCurrentHourAndDoesNotFillGapsWithLaterHours() {
        let start = Date(timeIntervalSince1970: 1_798_000_000)
        let entries = (-1...30).map { offset in
            ForecastHour(time: start + Double(offset * 3600), hours: 1, condition: nil, temp: nil,
                         feelsLike: nil, precipChance: nil, precipMM: nil, windKMH: nil)
        }
        #expect(HourlyText.nextDay(entries, now: start + 600) == Array(entries[1...24]))
        let gap = entries.filter { $0.time != start + 3600 }
        #expect(HourlyText.nextDay(gap, now: start + 600).count == 23)
    }
}
