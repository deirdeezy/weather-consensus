import Combine
import SwiftUI

/// The thinking mind (owner, 23 Dec 2026): a small turning globe where the source lines meet. Pulses run in along
/// every line, faster for a source with more weight, and each source's colour fills a share of the links and points
/// equal to its real weight for that day. Same drawing as web/js/mind.js; keep the two in step.
struct ThinkingMind: View {
    nonisolated struct Wave: Equatable {
        let points: [CGPoint] // start, two controls, end
        let color: RGB
        let weight: Double
    }

    /// Room around the lines, so the glow never shows an edge.
    static let bleed: CGFloat = 30

    let waves: [Wave]
    let center: CGPoint
    let radius: CGFloat
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var visible = true
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled

    var body: some View {
        MindSurface(scene: MindScene(waves: waves, center: center, radius: radius),
                    still: reduceMotion || lowPower, visible: visible)
            .padding(-Self.bleed)
            .background {
                // The glow, then deep blue behind the globe so it reads over bright cloud. Neither moves, so they are drawn once.
                disc(RGB(0x4C8DFF), radius * 1.6, [(0.4, 0), (0, 1)])
                disc(RGB(0x081C50), radius * 1.35, [(0.86, 0), (0.74, 0.68), (0, 1)])
            }
            .allowsHitTesting(false)
            .accessibilityHidden(true)
            .onScrollVisibilityChange(threshold: 0.05) { visible = $0 }
            .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)
                .receive(on: RunLoop.main)) { _ in
                lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
            }
    }

    private func disc(_ color: RGB, _ size: CGFloat, _ stops: [(Double, CGFloat)]) -> some View {
        Circle().fill(RadialGradient(stops: stops.map { .init(color: color.color.opacity($0.0), location: $0.1) },
                                     center: .center, startRadius: 0, endRadius: size))
            .frame(width: size * 2, height: size * 2).position(center)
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
}

/// What one frame needs, and how to draw it.
private struct MindScene: Equatable {
    /// The frame shown when nothing should move.
    static let still = 4.5
    static let white = RGB(0xEAF3FF)

    let waves: [ThinkingMind.Wave]
    let center: CGPoint
    let radius: CGFloat
    /// The colour of each link, then of each point, in shares that follow the weights.
    private let colors: [RGB]

    init(waves: [ThinkingMind.Wave], center: CGPoint, radius: CGFloat) {
        self.waves = waves
        self.center = center
        self.radius = radius
        let weights = waves.map(\.weight)
        colors = waves.isEmpty ? [] : Self.links.indices.map { waves[ThinkingMind.sourceShare($0, weights)].color }
    }

    func draw(_ g: CGContext, at t: Double) {
        guard !waves.isEmpty else { return }
        let R = Double(radius), k = max(0.72, R / 42)
        func at(_ x: Double, _ y: Double) -> CGPoint { CGPoint(x: center.x + x * R, y: center.y + y * R) }
        func spark(_ p: CGPoint, _ r: Double, _ color: RGB, _ alpha: Double) {
            guard let image = MindSprites.spark(color) else { return }
            g.setAlpha(min(1, max(0, alpha)))
            g.draw(image, in: CGRect(x: p.x - r, y: p.y - r, width: r * 2, height: r * 2))
        }

        g.interpolationQuality = .low // half the work of the default, and no visible difference on soft sparks
        g.setBlendMode(.plusLighter)
        g.setLineCap(.round)
        for (i, wave) in waves.enumerated() {
            for j in 0..<2 {
                let f = (t * (0.16 + wave.weight * 1.1) + Double(j) / 2 + Self.noise(i)).truncatingRemainder(dividingBy: 1)
                let m = 1 - f, p = wave.points
                let a = m * m * m, b = 3 * m * m * f, c = 3 * m * f * f, d = f * f * f
                let spot = CGPoint(x: a * p[0].x + b * p[1].x + c * p[2].x + d * p[3].x,
                                   y: a * p[0].y + b * p[1].y + c * p[2].y + d * p[3].y)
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
            let c = colors[i]
            g.setAlpha((0.3 + 0.7 * on) * (0.62 + 0.38 * z))
            g.setStrokeColor(red: c.red, green: c.green, blue: c.blue, alpha: 1)
            g.setLineWidth((1 + 2.2 * on) * k)
            g.move(to: at(from.x, from.y))
            g.addLine(to: at(to.x, to.y))
            g.strokePath()
            if i.isMultiple(of: 3) {
                let f = (t * 0.8 + Self.noise(i)).truncatingRemainder(dividingBy: 1)
                let spot = from + (to - from) * f
                spark(at(spot.x, spot.y), 6 * k, c, 0.9 * (0.6 + 0.4 * z))
            }
        }
        for (i, v) in points.enumerated() {
            let pulse = 1 + 0.5 * max(0, sin(t * 1.9 + Double(i) * 2.4))
            spark(at(v.x, v.y), (7 + 3.5 * v.z) * pulse * k, i.isMultiple(of: 4) ? colors[i] : Self.white, 0.7 + 0.3 * v.z)
        }
        spark(center, R * (0.42 + 0.06 * sin(t * 2.4)), Self.white, 0.75)
    }

    private static func noise(_ i: Int) -> Double {
        let x = sin(Double(i) * 127.1 + 311.7) * 43758.5453
        return x - x.rounded(.down)
    }

    private static let nodes: [SIMD3<Double>] = (0..<30).map { i in
        let y = 1 - 2 * (Double(i) + 0.5) / 30, r = (1 - y * y).squareRoot(), a = Double(i) * 2.39996
        return SIMD3(cos(a) * r, y, sin(a) * r)
    }

    private static let links: [(Int, Int)] = nodes.indices.flatMap { i in
        nodes.indices.compactMap { j in
            let gap = nodes[i] - nodes[j]
            return j > i && (gap * gap).sum() < 0.42 ? (i, j) : nil
        }
    }
}

/// Each colour's soft spark, painted once and reused every frame.
private enum MindSprites {
    private static var sparks = [RGB: CGImage]()
    private static let space = CGColorSpace(name: CGColorSpace.sRGB)!

    static func gradient(_ stops: [(RGB, Double, Double)]) -> CGGradient? {
        CGGradient(colorSpace: space, colorComponents: stops.flatMap { [$0.0.red, $0.0.green, $0.0.blue, $0.1].map { CGFloat($0) } },
                   locations: stops.map { CGFloat($0.2) }, count: stops.count)
    }

    static func spark(_ color: RGB) -> CGImage? {
        if let made = sparks[color] { return made }
        guard let g = CGContext(data: nil, width: 64, height: 64, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                                bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
              let glow = gradient([(RGB(0xFFFFFF), 1, 0), (color, 1, 0.14), (color, 0.33, 0.4), (color, 0, 1)])
        else { return nil }
        let middle = CGPoint(x: 32, y: 32)
        g.drawRadialGradient(glow, startCenter: middle, startRadius: 0, endCenter: middle, endRadius: 32, options: [])
        sparks[color] = g.makeImage()
        return sparks[color]
    }
}

/// A plain drawing view with its own frame clock. A SwiftUI timeline here made the whole Weather page lay itself out
/// again on every frame (`ForecastIdleLayoutTests`); this redraws the globe alone.
#if os(iOS)
private typealias PlatformView = UIView
#else
private typealias PlatformView = NSView
#endif

private final class MindView: PlatformView {
    var scene: MindScene? { didSet { if scene != oldValue { redraw() } } }
    var still = false { didSet { if still != oldValue { redraw(); run() } } }
    var visible = true { didSet { if visible != oldValue { run() } } }
    private var link: CADisplayLink?

    private func paint(_ g: CGContext) {
        g.translateBy(x: ThinkingMind.bleed, y: ThinkingMind.bleed)
        let clock = Date.now.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: 86_400)
        scene?.draw(g, at: still ? MindScene.still : clock)
    }

    /// The clock runs only while the globe is on screen and allowed to move; the link holds this view until then.
    private func run() {
        let moving = window != nil && visible && !still
        if moving, link == nil {
            #if os(iOS)
            let made = CADisplayLink(target: self, selector: #selector(tick))
            #else
            let made = displayLink(target: self, selector: #selector(tick))
            #endif
            made.preferredFrameRateRange = CAFrameRateRange(minimum: 20, maximum: 30, preferred: 30)
            made.add(to: .main, forMode: .common)
            link = made
        } else if !moving {
            link?.invalidate()
            link = nil
        }
    }

    @objc private func tick() { redraw() }

    #if os(iOS)
    override init(frame: CGRect) {
        super.init(frame: frame)
        isOpaque = false
        backgroundColor = .clear
        isUserInteractionEnabled = false
        contentMode = .redraw
        contentScaleFactor = 2 // soft light needs no more, and 3 costs twice the work
    }

    required init?(coder: NSCoder) { nil }
    private func redraw() { setNeedsDisplay() }
    override func didMoveToWindow() { super.didMoveToWindow(); contentScaleFactor = 2; run() }
    override func draw(_ rect: CGRect) { if let g = UIGraphicsGetCurrentContext() { paint(g) } }
    #else
    override var isFlipped: Bool { true }
    private func redraw() { needsDisplay = true }
    override func viewDidMoveToWindow() { super.viewDidMoveToWindow(); run() }
    override func draw(_ dirtyRect: NSRect) { if let g = NSGraphicsContext.current?.cgContext { paint(g) } }
    override func hitTest(_ point: NSPoint) -> NSView? { nil }
    #endif
}

private struct MindSurface {
    let scene: MindScene
    let still: Bool
    let visible: Bool

    func update(_ view: MindView) {
        view.scene = scene
        view.still = still
        view.visible = visible
    }
}

#if os(iOS)
extension MindSurface: UIViewRepresentable {
    func makeUIView(context: Context) -> MindView { MindView() }
    func updateUIView(_ view: MindView, context: Context) { update(view) }
    func sizeThatFits(_ proposal: ProposedViewSize, uiView: MindView, context: Context) -> CGSize? {
        proposal.replacingUnspecifiedDimensions()
    }
}
#else
extension MindSurface: NSViewRepresentable {
    func makeNSView(context: Context) -> MindView { MindView() }
    func updateNSView(_ view: MindView, context: Context) { update(view) }
    func sizeThatFits(_ proposal: ProposedViewSize, nsView: MindView, context: Context) -> CGSize? {
        proposal.replacingUnspecifiedDimensions()
    }
}
#endif
