import Combine
import SwiftUI

/// The thinking mind (owner, 23 Dec 2026): a small turning globe where the source lines meet. Pulses run in along
/// every line, faster for a source with more weight, and each source's colour fills a share of the links and points
/// equal to its real weight for that day. Same drawing as web/js/mind.js; keep the two in step.
struct ThinkingMind: View {
    struct Wave {
        let points: [CGPoint] // start, two controls, end
        let color: Color
        let weight: Double
    }

    /// Room around the lines, so the glow never shows an edge.
    static let bleed: CGFloat = 30
    /// The frame shown when nothing should move.
    static let still = 4.5

    let waves: [Wave]
    let center: CGPoint
    let radius: CGFloat
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var visible = true
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled

    var body: some View {
        Group {
            if reduceMotion || lowPower {
                canvas(at: Self.still)
            } else {
                TimelineView(.animation(minimumInterval: 1 / 30, paused: !visible)) { clock in
                    canvas(at: clock.date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: 86_400))
                }
            }
        }
        .padding(-Self.bleed)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .onScrollVisibilityChange(threshold: 0.05) { visible = $0 }
        .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)
            .receive(on: RunLoop.main)) { _ in
            lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
        }
    }

    private func canvas(at time: Double) -> some View {
        Canvas { context, _ in
            context.translateBy(x: Self.bleed, y: Self.bleed)
            draw(&context, time)
        }
    }

    private func draw(_ g: inout GraphicsContext, _ t: Double) {
        guard !waves.isEmpty else { return }
        let R = Double(radius), k = max(0.72, R / 42)
        let weights = waves.map(\.weight)
        func color(_ i: Int) -> Color { waves[Self.sourceShare(i, weights)].color }
        func at(_ x: Double, _ y: Double) -> CGPoint { CGPoint(x: center.x + x * R, y: center.y + y * R) }
        func spark(_ p: CGPoint, _ r: Double, _ color: Color, _ alpha: Double) {
            g.opacity = min(1, max(0, alpha))
            g.fill(Path(ellipseIn: CGRect(x: p.x - r, y: p.y - r, width: r * 2, height: r * 2)),
                   with: .radialGradient(Gradient(stops: [
                       .init(color: .white, location: 0), .init(color: color, location: 0.14),
                       .init(color: color.opacity(0.33), location: 0.4), .init(color: color.opacity(0), location: 1),
                   ]), center: p, startRadius: 0, endRadius: r))
        }

        let glow = Color(RGB(0x4C8DFF)), halo = R * 1.6
        g.fill(Path(ellipseIn: CGRect(x: center.x - halo, y: center.y - halo, width: halo * 2, height: halo * 2)),
               with: .radialGradient(Gradient(colors: [glow.opacity(0.4), glow.opacity(0)]),
                                     center: center, startRadius: 0, endRadius: halo))

        // Deep navy behind the globe, so it reads over bright cloud.
        let navy = Color(RGB(0x081C50)), edge = R * 1.35
        g.fill(Path(ellipseIn: CGRect(x: center.x - edge, y: center.y - edge, width: edge * 2, height: edge * 2)),
               with: .radialGradient(Gradient(stops: [
                   .init(color: navy.opacity(0.86), location: 0), .init(color: navy.opacity(0.74), location: 0.68),
                   .init(color: navy.opacity(0), location: 1),
               ]), center: center, startRadius: 0, endRadius: edge))

        g.blendMode = .plusLighter
        for (i, wave) in waves.enumerated() {
            for j in 0..<2 {
                let f = (t * (0.16 + wave.weight * 1.1) + Double(j) / 2 + Self.noise(i)).truncatingRemainder(dividingBy: 1)
                let m = 1 - f, p = wave.points
                let parts = [m * m * m, 3 * m * m * f, 3 * m * f * f, f * f * f]
                let spot = CGPoint(x: zip(parts, p).reduce(0) { $0 + $1.0 * $1.1.x },
                                   y: zip(parts, p).reduce(0) { $0 + $1.0 * $1.1.y })
                spark(spot, (7 + wave.weight * 22) * k, wave.color, f * 8)
            }
        }

        let a = t * 0.35, tilt = 0.35
        let points = Self.nodes.map { n in
            let x = n.x * cos(a) + n.z * sin(a), z = -n.x * sin(a) + n.z * cos(a)
            return SIMD3(x, n.y * cos(tilt) - z * sin(tilt), n.y * sin(tilt) + z * cos(tilt))
        }
        for (i, link) in Self.links.enumerated() {
            let from = points[link.0], to = points[link.1], z = (from.z + to.z) / 2
            let on = 0.5 + 0.5 * sin(t * 1.1 + Double(i) * 1.7)
            g.opacity = (0.3 + 0.7 * on) * (0.62 + 0.38 * z)
            g.stroke(Path { $0.move(to: at(from.x, from.y)); $0.addLine(to: at(to.x, to.y)) },
                     with: .color(color(i)), style: StrokeStyle(lineWidth: (1 + 2.2 * on) * k, lineCap: .round))
            if i.isMultiple(of: 3) {
                let f = (t * 0.8 + Self.noise(i)).truncatingRemainder(dividingBy: 1)
                let spot = from + (to - from) * f
                spark(at(spot.x, spot.y), 6 * k, color(i), 0.9 * (0.6 + 0.4 * z))
            }
        }
        let white = Color(RGB(0xEAF3FF))
        for (i, v) in points.enumerated() {
            let pulse = 1 + 0.5 * max(0, sin(t * 1.9 + Double(i) * 2.4))
            spark(at(v.x, v.y), (7 + 3.5 * v.z) * pulse * k, i.isMultiple(of: 4) ? color(i) : white, 0.7 + 0.3 * v.z)
        }
        spark(center, R * (0.42 + 0.06 * sin(t * 2.4)), white, 0.75)
    }

    /// Which source colours item `i`: spread evenly, so each source's share of the items follows its weight.
    nonisolated static func sourceShare(_ i: Int, _ weights: [Double]) -> Int {
        let total = weights.reduce(0, +)
        guard total > 0 else { return weights.isEmpty ? 0 : i % weights.count }
        var left = ((Double(i) + 0.5) * 0.618034).truncatingRemainder(dividingBy: 1) * total
        for (k, weight) in weights.enumerated() {
            left -= weight
            if left < 0 { return k }
        }
        return weights.count - 1
    }

    nonisolated private static func noise(_ i: Int) -> Double {
        let x = sin(Double(i) * 127.1 + 311.7) * 43758.5453
        return x - x.rounded(.down)
    }

    nonisolated static let nodes: [SIMD3<Double>] = (0..<30).map { i in
        let y = 1 - 2 * (Double(i) + 0.5) / 30, r = (1 - y * y).squareRoot(), a = Double(i) * 2.39996
        return SIMD3(cos(a) * r, y, sin(a) * r)
    }

    nonisolated static let links: [(Int, Int)] = nodes.indices.flatMap { i in
        nodes.indices.compactMap { j in
            let gap = nodes[i] - nodes[j]
            return j > i && (gap * gap).sum() < 0.42 ? (i, j) : nil
        }
    }
}
