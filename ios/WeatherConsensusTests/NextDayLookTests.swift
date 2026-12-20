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

    /// Softer line (owner, 3 Dec 2026): wherever the line alone falls short of 3:1, the water itself holds it.
    @Test(arguments: 0..<4) func waterBodyHoldsTheEdgeWhereTheLineCannot(slot: Int) {
        let w = DayPartLook.water(slot)
        let m = DayPartLook.meniscus(slot, snow: false)
        for mm in amounts {
            let sky = DayPartLook.skyAtEdge(slot, total: mm)
            let line = m.color.over(sky, alpha: m.alpha).contrast(with: sky)
            let water = w.top.over(sky, alpha: w.topAlpha).contrast(with: sky)
            if line < 3 { #expect(water >= 3, "slot \(slot) \(mm) mm: line \(line), water \(water)") }
        }
    }

    /// Owner, 10 Dec 2026: square-root scale, full at 40 mm, so 16 and 30 mm look clearly different.
    @Test func scaleHitsTheOwnersPoints() {
        let points: [(Double, Double)] = [(1, (1.0 / 40).squareRoot()), (10, 0.5), (40, 1), (80, 1)]
        for (mm, f) in points { #expect(abs(DayPartLook.fillFraction(mm) - f) < 1e-9, "\(mm) mm") }
        #expect(DayPartLook.fillFraction(0) == 0)
        // the owner's screenshot amounts: each heavier block clearly taller (at least 10 pt apart from 13 to 30 mm)
        let h = [13.0, 16.1, 30.1].map { DayPartLook.waterHeight($0) }
        #expect(h[1] > h[0] && h[2] - h[1] >= 10)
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
        // square-root scale (owner, 10 Dec 2026): 1 to 5 mm about 19 pt, 5 to 20 mm about 34 pt
        #expect(steps[1] - steps[0] >= 15 && steps[2] - steps[1] >= 20, "\(steps)")
        #expect(DayPartLook.waterHeight(0.2) > 0 && DayPartLook.waterHeight(0.2) <= 8)   // a thin line
    }

    /// The tallest water stays clear of the lowest temperature pill (about 26 pt tall at the largest non-accessibility
    /// text size, so 13 from its centre), with 4 pt to spare.
    @Test func waterNeverReachesTheTemperaturePill() {
        for fog in [false, true] {
            let pillBottom = DayPartLook.tempBottom(fog: fog) + DayPartLook.tempPillHalf
            let waterTop = DayPartLook.windowHeight(fog: fog) - DayPartLook.waterHeight(1000) - DayPartLook.surfaceInset(snow: false)
            #expect(waterTop - pillBottom >= 4, "fog \(fog) gap \(waterTop - pillBottom)")
            #expect(DayPartLook.tempTop(fog: fog) - DayPartLook.tempPillHalf > 62 + DayPartLook.wordBand + (fog ? DayPartLook.fogBand : 0))   // below the icon, its word and any fog pill
        }
    }

    /// Fog pill band (to-do #82): with fog, the warmest temperature pill starts at or below the fog band's bottom,
    /// the window grows by `fogBand`, and without fog the layout keeps today's numbers.
    @Test func fogBandClearsTheTemperaturePill() {
        let fogBottom = DayPartLook.wordTop + DayPartLook.wordBand + DayPartLook.fogBand
        let pillTopWithFog = DayPartLook.tempTop(fog: true) - DayPartLook.tempPillHalf
        #expect(pillTopWithFog >= fogBottom, "pill top \(pillTopWithFog) vs fog bottom \(fogBottom)")
        #expect(DayPartLook.tempTop(fog: false) == 76 + DayPartLook.wordBand)
        #expect(DayPartLook.tempBottom(fog: true) - DayPartLook.tempBottom(fog: false) == DayPartLook.fogBand)
        #expect(DayPartLook.windowHeight(fog: true) - DayPartLook.windowHeight(fog: false) == DayPartLook.fogBand)
        #expect(PrecipLook.top(fog: true) - PrecipLook.top(fog: false) == DayPartLook.fogBand)
    }

    /// A real gauge (lead audit, 3 Dec 2026): the fullest water is 45 to 50% of the window, not counting the bands
    /// added for the condition word (to-do #98) and any fog pill (to-do #82), which grew the window without changing the gauge.
    @Test func gaugeIsTall() {
        for fog in [false, true] {
            let extra = DayPartLook.wordBand + (fog ? DayPartLook.fogBand : 0)
            let full = DayPartLook.waterHeight(1000) / (DayPartLook.windowHeight(fog: fog) - extra)
            #expect(full >= 0.45 && full <= 0.5, "fog \(fog): \(full)")
        }
    }

    /// The water line is never under the amount pill, from a trace to a downpour, rain or snow.
    @Test func amountPillNeverCoversTheWaterLine() {
        for i in 5...4000 {
            let mm = Double(i) / 100
            let water = DayPartLook.waterHeight(mm)
            let line = water + DayPartLook.meniscusWidthIncreased / 2   // top of the line, from the bottom
            let lineLow = water - DayPartLook.meniscusWidthIncreased / 2
            let bottom = DayPartLook.amountPillBottom(water: water), top = bottom + DayPartLook.amountPillHeight
            #expect(lineLow >= top + 2 || line <= bottom - 2, "\(mm) mm: line \(lineLow)...\(line), pill \(bottom)...\(top)")
            // ...and the amount pill stays clear of the temperature pills.
            for fog in [false, true] {
                let fromTop = DayPartLook.windowHeight(fog: fog) - top
                #expect(fromTop >= DayPartLook.tempBottom(fog: fog) + DayPartLook.tempPillHalf + 2, "\(mm) mm fog \(fog): pill top \(fromTop)")
            }
        }
        #expect(DayPartLook.amountPillBottom(water: 0) == DayPartLook.amountPillInset)
    }

    /// Every temperature pill reads as a pill on its sky: its fill or its border at least 3:1 against the sky behind
    /// it, anywhere in the pill band (the Night pill used to read as an outline only).
    @Test(arguments: 0..<4, [false, true]) func temperaturePillStandsApartFromTheSky(slot: Int, fog: Bool) {
        let s = DayPartLook.sky(slot)
        let fill = DayPartLook.pill
        let border = Palette.white.over(fill, alpha: DayPartLook.tempBorderAlpha(slot))
        var y = DayPartLook.tempTop(fog: fog) - DayPartLook.tempPillHalf
        while y <= DayPartLook.tempBottom(fog: fog) + DayPartLook.tempPillHalf {
            let sky = s.top.mixed(with: s.bottom, y / DayPartLook.windowHeight(fog: fog))
            let c = max(fill.contrast(with: sky), border.contrast(with: sky))
            #expect(c >= 3, "slot \(slot) fog \(fog) y \(y): \(c)")
            y += 1
        }
    }

    /// The condition word (to-do #98) reads at 4.5:1 or better on its backing, on every part's sky.
    @Test(arguments: 0..<4) func conditionWordReads(slot: Int) {
        #expect(DayPartLook.wordContrast(slot) >= 4.5, "slot \(slot): \(DayPartLook.wordContrast(slot))")
    }

    /// The pill shares the temperature pill's cedar green.
    @Test func pillIsTheTemperaturePillCedar() {
        #expect(DayPartLook.pill == RGB(0x0E3132))
        #expect(DayPartLook.pillAlpha >= 0.8 && DayPartLook.pillAlpha < 1)
    }

    /// The old light water on the day skies fails, so this check would have caught the bug.
    @Test func oldDayWaterFailedTheEdgeCheck() {
        let sky = DayPartLook.skyAtEdge(2, total: 1.6)
        let old = RGB(0x6FC1FF).over(sky, alpha: 0.9)
        #expect(old.contrast(with: sky) < 1.5)
    }
}
