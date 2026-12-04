import Foundation
import Testing
@testable import WeatherConsensus

/// Next 24 hours windows: the water line and the amount pill must read on every sky (to-do #69, owner 3 Dec 2026).
/// The colours are fixed per part of the day and do not change between light and dark mode, so one check covers both.
struct NextDayLookTests {
    /// Light to heavy: 0.05 mm (thinnest fill, 8 pt) up to past full (6 mm and more).
    private let amounts = [0.05, 0.1, 0.3, 0.5, 1, 1.6, 2.5, 4, 6, 10, 30]

    @Test(arguments: 0..<4) func waterEdgeStandsApartFromTheSky(slot: Int) {
        for snow in [false, true] {
            for mm in amounts {
                let c = DayPartLook.edgeContrast(slot, total: mm, snow: snow)
                #expect(c >= 3, "slot \(slot) \(snow ? "snow" : "rain") \(mm) mm: \(c)")
            }
        }
    }

    @Test(arguments: 0..<4) func amountPillTextReads(slot: Int) {
        for snow in [false, true] {
            let c = DayPartLook.pillTextContrast(slot, snow: snow)
            #expect(c >= 4.5, "slot \(slot) \(snow ? "snow" : "rain"): \(c)")
        }
    }

    /// The pill shares the temperature pill's navy.
    @Test func pillIsTheTemperaturePillNavy() {
        #expect(DayPartLook.pill == RGB(0x13264A))
        #expect(DayPartLook.pillAlpha >= 0.8 && DayPartLook.pillAlpha < 1)
    }

    /// The old light water on the day skies fails, so this check would have caught the bug.
    @Test func oldDayWaterFailedTheEdgeCheck() {
        let sky = DayPartLook.skyAtEdge(2, total: 1.6)
        let old = RGB(0x6FC1FF).over(sky, alpha: 0.9)
        #expect(old.contrast(with: sky) < 1.5)
    }
}
