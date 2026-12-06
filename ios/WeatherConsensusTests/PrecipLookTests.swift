import Foundation
import Testing
@testable import WeatherConsensus

/// Falling rain and snow in the Next 24 hours windows (owner audit, 3 Dec 2026): spread over the whole width, no
/// columns, down to the water, more and longer with more precipitation, the same on every draw.
struct PrecipLookTests {
    private let width = 84.0
    private let amounts = [0.1, 0.8, 1.6, 3, 6.5, 12]

    private func marks(_ slot: Int, _ mm: Double, snow: Bool, fog: Bool = false) -> (marks: [PrecipLook.Mark], surface: Double) {
        let surface = DayPartLook.windowHeight(fog: fog) - DayPartLook.waterHeight(mm)
        return (PrecipLook.marks(slot: slot, total: mm, snow: snow, width: width, surface: surface, fog: fog), surface)
    }

    @Test func stepsFollowTheAmount() {
        #expect(PrecipLook.step(0.8) == .light)
        #expect(PrecipLook.step(3) == .moderate)
        #expect(PrecipLook.step(8.2) == .heavy)
        for snow in [false, true] {
            let counts = PrecipLook.Step.allCases.map { PrecipLook.count($0, snow: snow) }
            #expect(counts == counts.sorted() && Set(counts).count == 3)
        }
        let lengths = PrecipLook.Step.allCases.map(PrecipLook.length)
        #expect(lengths == lengths.sorted() && Set(lengths).count == 3)
    }

    @Test(arguments: 0..<4) func marksStayInsideAndAboveTheWater(slot: Int) {
        let tan = Foundation.tan(PrecipLook.slantDegrees * .pi / 180)
        for fog in [false, true] {
            for snow in [false, true] {
                for mm in amounts {
                    let (ms, surface) = marks(slot, mm, snow: snow, fog: fog)
                    #expect(!ms.isEmpty)
                    let crest = surface - DayPartLook.waveAmplitude - DayPartLook.meniscusWidthIncreased / 2
                    for m in ms {
                        let low = snow ? m.y + m.size / 2 : m.y + m.size
                        let left = snow ? m.x - m.size / 2 : m.x - m.size * tan
                        #expect(m.y >= PrecipLook.top(fog: fog) && low <= crest - PrecipLook.clearance + 1e-9, "slot \(slot) fog \(fog) \(mm) mm")
                        #expect(left >= 2 && m.x <= width - 2, "slot \(slot) fog \(fog) \(mm) mm x \(m.x)")
                    }
                }
            }
        }
    }

    /// No dead gap: the lowest marks reach close to the water.
    @Test(arguments: 0..<4) func marksReachTheWater(slot: Int) {
        for snow in [false, true] {
            for mm in amounts {
                let (ms, surface) = marks(slot, mm, snow: snow)
                let lowest = ms.map { snow ? $0.y + $0.size / 2 : $0.y + $0.size }.max() ?? 0
                #expect(surface - lowest < 22, "slot \(slot) \(mm) mm: gap \(surface - lowest)")
            }
        }
    }

    /// No columns: marks cover the width with no wide empty band, and no two marks stack into one another.
    @Test(arguments: 0..<4) func marksSpreadAcrossTheWidth(slot: Int) {
        for snow in [false, true] {
            for mm in amounts {
                let ms = marks(slot, mm, snow: snow).marks
                let xs = ms.map(\.x).sorted()
                for (i, a) in ms.enumerated() {
                    for b in ms[(i + 1)...] where abs(a.x - b.x) < 3 {
                        #expect(abs(a.y - b.y) > max(a.size, b.size) + 3, "slot \(slot) \(mm) mm: stacked at x \(a.x)")
                    }
                }
                let gaps = zip(xs.dropFirst(), xs).map { $0 - $1 }
                #expect((gaps.max() ?? 0) < width / 3, "slot \(slot) \(mm) mm: gap \(gaps.max() ?? 0)")
                #expect((xs.first ?? 99) < width / 3 && (xs.last ?? 0) > width * 2 / 3, "slot \(slot) \(mm) mm: edges \(xs.first ?? 0) \(xs.last ?? 0)")
            }
        }
    }

    @Test func sameEveryDrawAndDifferentPerSlot() {
        #expect(marks(2, 6.5, snow: false).marks == marks(2, 6.5, snow: false).marks)
        #expect(marks(1, 6.5, snow: false).marks != marks(2, 6.5, snow: false).marks)
    }

    @Test func increaseContrastIsStronger() {
        for step in PrecipLook.Step.allCases {
            #expect(PrecipLook.opacity(step, strong: true) > PrecipLook.opacity(step, strong: false))
            #expect(PrecipLook.width(step, strong: true) > PrecipLook.width(step, strong: false))
        }
    }
}
