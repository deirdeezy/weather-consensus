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
                for increased in [false, true] {
                    let c = DayPartLook.edgeContrast(slot, total: mm, snow: snow, increased: increased)
                    #expect(c >= 3, "slot \(slot) \(snow ? "snow" : "rain") \(mm) mm, increased \(increased): \(c)")
                }
            }
        }
    }

    @Test(arguments: 0..<4) func amountPillTextReads(slot: Int) {
        for snow in [false, true] {
            let c = DayPartLook.pillTextContrast(slot, snow: snow)
            #expect(c >= 4.5, "slot \(slot) \(snow ? "snow" : "rain"): \(c)")
        }
    }

    /// The texture stays off the edge: plain water borders the surface line, and the texture is faint and static.
    @Test func textureKeepsClearOfTheEdge() {
        #expect(DayPartLook.plainBand >= 2)
        #expect(DayPartLook.causticTop > (DayPartLook.highlights.map(\.offset).max() ?? 0))
        #expect(DayPartLook.causticAlpha <= 0.1)
        #expect(DayPartLook.highlights.allSatisfy { $0.alpha <= 0.25 })
        #expect(DayPartLook.waveAmplitude == 0)   // flat surface (owner, 3 Dec 2026)
        #expect(DayPartLook.meniscusWidth <= 1 && DayPartLook.meniscusAlpha <= 0.75)
        #expect(DayPartLook.highlights.count == 1)
    }

    /// Softer line (owner, 3 Dec 2026): on the light skies the water itself holds 3:1, so the line can stay soft.
    @Test(arguments: 1..<4) func dayWaterBodyHoldsTheEdge(slot: Int) {
        let w = DayPartLook.water(slot)
        for mm in amounts {
            for lift in [-DayPartLook.waveAmplitude, DayPartLook.waveAmplitude] {
                let sky = DayPartLook.skyAtEdge(slot, total: mm, lift: lift)
                let c = w.top.over(sky, alpha: w.topAlpha).contrast(with: sky)
                #expect(c >= 3, "slot \(slot) \(mm) mm: \(c)")
            }
        }
    }

    // MARK: Amount scale (owner, 3 Dec 2026)

    @Test func scaleHitsTheOwnersPoints() {
        let points: [(Double, Double)] = [(0.2, 0.05), (1, 0.13), (2.5, 0.25), (5, 0.5), (10, 0.75), (20, 0.92), (40, 1), (80, 1)]
        for (mm, f) in points { #expect(abs(DayPartLook.fillFraction(mm) - f) < 1e-9, "\(mm) mm") }
        #expect(DayPartLook.fillFraction(0) == 0)
    }

    @Test func scaleRisesSteadily() {
        var last = -1.0
        for i in 0...4000 {
            let h = DayPartLook.waterHeight(Double(i) / 100)
            #expect(h >= last, "\(Double(i) / 100) mm")
            last = h
        }
    }

    /// The amounts that looked the same before (5.3, 6.5, 8.2 mm) now differ by at least 3 pt; light, moderate and
    /// heavy sit well apart.
    @Test func amountsLookDifferent() {
        let h = [5.3, 6.5, 8.2].map(DayPartLook.waterHeight)
        #expect(h[1] - h[0] >= 3 && h[2] - h[1] >= 3, "\(h)")
        let steps = [1.0, 5, 20].map(DayPartLook.waterHeight)
        #expect(steps[1] - steps[0] >= 20 && steps[2] - steps[1] >= 20, "\(steps)")
        #expect(DayPartLook.waterHeight(0.2) > 0 && DayPartLook.waterHeight(0.2) < 4)
    }

    /// The tallest water stays clear of the lowest temperature pill (about 26 pt tall at the largest non-accessibility
    /// text size, so 13 from its centre), with 4 pt to spare.
    @Test func waterNeverReachesTheTemperaturePill() {
        let pillBottom = DayPartLook.tempBottom + 13
        let waterTop = DayPartLook.windowHeight - DayPartLook.waterHeight(1000) - DayPartLook.surfaceInset(snow: false)
        #expect(waterTop - pillBottom >= 4, "gap \(waterTop - pillBottom)")
        #expect(DayPartLook.tempTop - 13 > 62)   // below the condition icon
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
