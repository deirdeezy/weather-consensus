import Foundation
import Testing
@testable import WeatherConsensus

/// The now stem and the "Dry" marks in the hour-by-hour strip (owner, 29 Nov 2026).
struct HourlyNowAndDryTests {
    private func hour(_ offset: Int, hours: Int = 1) -> ForecastHour {
        ForecastHour(time: Date(timeIntervalSince1970: 1_800_000_000 + Double(offset) * 3600), hours: hours,
                     condition: .cloudy, temp: 2, feelsLike: nil, precipChance: 0, precipMM: 0, windKMH: 5)
    }

    @Test func nowStemSlidesAcrossTheCurrentTile() throws {
        let entries = (0..<4).map { hour($0) }
        let start = entries[1].time
        let top = try #require(HourlyText.nowSpot(entries, now: start, tile: 56, step: 62))
        #expect(top.index == 1 && top.x == 62 + 3)
        let half = try #require(HourlyText.nowSpot(entries, now: start.addingTimeInterval(1800), tile: 56, step: 62))
        #expect(abs(half.x - (62 + 3 + 25)) < 0.01)  // Date math is not exact to the bit
        // Not in this group: no stem.
        #expect(HourlyText.nowSpot(entries, now: start.addingTimeInterval(-7200), tile: 56, step: 62) == nil)
        // A 3-hour block: an hour and a half in is halfway across.
        let block = [hour(0, hours: 3)]
        let mid = try #require(HourlyText.nowSpot(block, now: block[0].time.addingTimeInterval(5400), tile: 56, step: 62))
        #expect(abs(mid.x - (3 + 25)) < 0.01)
    }

    @Test func dryMarksSitOnEveryDryStretchAndRepeat() {
        let d = RibbonText.Band.none, r = RibbonText.Band.light
        // One stretch of 2+ gets a mark in its middle; a single dry hour between rain gets none.
        #expect(RibbonText.dryMarks([r, d, d, d, r, d, r]) == [2])
        // A long stretch repeats at most every 5 tiles so one is always on screen.
        #expect(RibbonText.dryMarks(Array(repeating: d, count: 12)) == [1.5, 5.5, 9.5])
        // The current tile (the now stem) breaks a stretch and stays clear.
        #expect(RibbonText.dryMarks([d, d, d], keepClear: 0) == [1.5])
        // A group of one dry tile still says Dry, unless the stem is there.
        #expect(RibbonText.dryMarks([d]) == [0])
        #expect(RibbonText.dryMarks([d], keepClear: 0).isEmpty)
    }
}
