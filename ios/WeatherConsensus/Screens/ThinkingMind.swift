import SwiftUI

/// The thinking mind (owner, 23 Dec 2026): a small turning globe where the source lines meet. Pulses run in along
/// every line, faster for a source with more weight, and each source's colour fills a share of the links and points
/// equal to its real weight for that day. Same picture as web/js/mind.js; keep the two in step.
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

    var body: some View {
        FrameClock(make: { MindView() }) { $0.scene = MindScene(waves: waves, center: center, radius: radius) }
            .padding(-Self.bleed)
            .background {
                // The glow, then deep blue behind the globe so it reads over bright cloud. Neither moves, so they are drawn once.
                disc(RGB(0x4C8DFF), radius * 1.6, [(0.4, 0), (0, 1)])
                disc(RGB(0x081C50), radius * 1.35, [(0.86, 0), (0.74, 0.68), (0, 1)])
            }
            .allowsHitTesting(false)
            .accessibilityHidden(true)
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

/// The lines and the globe as layers with looping animations. Core Animation runs those outside the app, at the
/// screen's own pace, so the dots and the globe stay smooth while the page is busy (owner, 23 Dec 2026: the Mac lagged).
struct MindScene: LayerScene {
    let waves: [ThinkingMind.Wave]
    let center: CGPoint
    let radius: CGFloat
    /// The globe alone, small, with fewer points so it reads at icon size.
    var icon = false

    var bleed: CGFloat { icon ? 0 : ThinkingMind.bleed }

    func build(in stage: CALayer, moving: Bool) {
        guard !waves.isEmpty else { return }
        let R = Double(radius), k = icon ? R / 23 : max(0.72, R / 42), weights = waves.map(\.weight)
        let loops = LoopStage(stage: stage, moving: moving)
        for (i, wave) in waves.enumerated() where wave.points.count == 4 {
            let p = wave.points
            for j in 0..<2 {
                let dot = loops.spark((7 + wave.weight * 22) * k, wave.color)
                let seconds = 1 / (0.16 + wave.weight * 1.1)
                let start = (Double(j) / 2 + LoopStage.noise(i)).truncatingRemainder(dividingBy: 1)
                loops.loop(dot, "position", every: seconds, from: start) { f in
                    let m = 1 - f, a = m * m * m, b = 3 * m * m * f, c = 3 * m * f * f, d = f * f * f
                    return CGPoint(x: a * p[0].x + b * p[1].x + c * p[2].x + d * p[3].x,
                                   y: a * p[0].y + b * p[1].y + c * p[2].y + d * p[3].y)
                }
                loops.loop(dot, "opacity", every: seconds, from: start, steps: 8) { min(1, $0 * 8) }
            }
        }
        var look = GlobeLook(shape: icon ? .icon : .globe, center: center, radius: R)
        look.line = (2.1 * k * (icon ? 1.5 : 1), 1.1 * k * (icon ? 1.5 : 1))
        look.cap = k
        look.spark = 6 * k
        look.point = (7 * k, 3.5 * k)
        look.colourEvery = icon ? 2 : 4
        loops.globe(look) { waves[ThinkingMind.sourceShare($0, weights)].color }
        let core = loops.spark(R * 0.42, LoopStage.white)
        core.position = center
        core.opacity = 0.9
        loops.loop(core, "transform.scale", every: LoopStage.beat(2.4), steps: 24) { 1 + 0.143 * sin($0 * 2 * .pi) }
    }
}

/// A picture made of layers.
protocol LayerScene: Equatable {
    /// Room round the picture, so a glow never shows an edge.
    var bleed: CGFloat { get }
    /// Fills an empty `stage`. With `moving` false every layer rests in one good pose.
    func build(in stage: CALayer, moving: Bool)
}

/// How one globe is drawn.
struct GlobeLook {
    let shape: MindShape
    let center: CGPoint
    let radius: Double
    /// Middle and swing of the line width, and the round end of a line.
    var line = (2.1, 1.1), cap = 1.0
    var spark = 6.0
    /// Size of a point, how much bigger it is when near, and how far it swells.
    var point = (7.0, 3.5), swell = 0.5
    var colourEvery = 4
    /// Middle and swing of a link's glow.
    var glow = (0.76, 0.24)
    /// For something standing inside the globe: near links pass in front of it, faded by this (points a little less).
    var veil: ((Double) -> Double)?
}

/// Sparks and endless movements on one layer.
struct LoopStage {
    static let white = RGB(0xEAF3FF)
    /// Seconds for one turn of the globe, how far it leans, and the poses the layers move between.
    static let turn = 2 * Double.pi / 0.35, tilt = 0.35, poses = 48
    /// The moment shown when nothing should move, in seconds.
    static let still = 4.5

    let stage: CALayer
    let moving: Bool

    func spark(_ size: Double, _ color: RGB) -> CALayer {
        let layer = CALayer()
        layer.contents = MindSprites.spark(color)
        layer.bounds = CGRect(x: 0, y: 0, width: size * 2, height: size * 2)
        stage.addSublayer(layer)
        return layer
    }

    /// Loops `value` (of the share of the period gone by) for ever, or sets the resting pose.
    func loop(_ layer: CALayer, _ key: String, every seconds: Double, from start: Double = 0, steps: Int = Self.poses,
              jumps: [Double] = [], _ value: (Double) -> Any) {
        layer.setValue(value((start + Self.still / seconds).truncatingRemainder(dividingBy: 1)), forKeyPath: key)
        guard moving else { return }
        let move = CAKeyframeAnimation(keyPath: key)
        // At a jump (a spark leaving one end of its link for the other) the poses just before and after share one time.
        let times = ((0...steps).map { Double($0) / Double(steps) } + jumps.flatMap { [$0 - 1e-6, $0 + 1e-6] }).sorted()
        move.values = times.map { value(min(max($0, 0), $0 == 1 ? 1 - 1e-9 : $0)) }
        move.keyTimes = times.map { NSNumber(value: min(1, max(0, $0))) }
        move.duration = seconds
        move.timeOffset = start * seconds
        move.beginTime = 1e-3 // one start for all, however often the page is drawn again
        move.repeatCount = .infinity
        move.isRemovedOnCompletion = false
        move.preferredFrameRateRange = CAFrameRateRange(minimum: 30, maximum: 60, preferred: 60)
        layer.add(move, forKey: key)
    }

    func globe(_ look: GlobeLook, color: (Int) -> RGB) {
        let shape = look.shape, center = look.center, R = look.radius
        /// Where point `i` is at this share of a turn, on the straight path between two poses, as Core Animation moves it.
        func node(_ i: Int, _ share: Double) -> SIMD3<Double> {
            let at = share * Double(Self.poses), pose = min(Self.poses - 1, Int(at)), rest = at - Double(pose)
            return shape.path[i][pose] * (1 - rest) + shape.path[i][pose + 1] * rest
        }
        func spot(_ v: SIMD3<Double>) -> CGPoint { CGPoint(x: center.x + v.x * R, y: center.y + v.y * R) }
        func faded(_ z: Double) -> Double { look.veil?(z) ?? 1 }
        /// The far half behind what stands at depth 0, the near half in front of it.
        func depth(_ layer: CALayer, _ z: (Double) -> Double) {
            if look.veil != nil { loop(layer, "zPosition", every: Self.turn, z) }
        }

        for (i, link) in shape.links.enumerated() {
            let c = color(i), glow = Self.beat(1.1), start = (Double(i) * 1.7 / (2 * .pi)).truncatingRemainder(dividingBy: 1)
            func ends(_ share: Double) -> (SIMD3<Double>, SIMD3<Double>) { (node(link.0, share), node(link.1, share)) }
            func middle(_ share: Double) -> Double { let (a, b) = ends(share); return (a.z + b.z) / 2 }
            // The holder fades with depth and the bar inside it glows on its own beat, so the two multiply.
            let holder = CALayer(), bar = CALayer()
            // One layer inside, so nothing overlaps: the plain product is the same picture without an extra drawing pass
            // for every link on every frame.
            holder.allowsGroupOpacity = false
            stage.addSublayer(holder)
            holder.addSublayer(bar)
            bar.backgroundColor = CGColor(srgbRed: c.red, green: c.green, blue: c.blue, alpha: 1)
            bar.cornerRadius = 0.5 * look.cap
            bar.bounds.size.height = look.cap
            depth(holder, middle)
            loop(holder, "opacity", every: Self.turn) { let z = middle($0); return min(1, 0.8 + 0.28 * z) * faded(z) }
            loop(bar, "position", every: Self.turn) { let (a, b) = ends($0); return spot((a + b) / 2) }
            loop(bar, "bounds.size.width", every: Self.turn) { let (a, b) = ends($0); return hypot(b.x - a.x, b.y - a.y) * R + look.cap }
            var last = 0.0
            loop(bar, "transform.rotation.z", every: Self.turn) {
                let (a, b) = ends($0), angle = atan2(b.y - a.y, b.x - a.x)
                last += remainder(angle - last, .pi) // a bar looks the same turned half round, so never spin it further
                return last
            }
            loop(bar, "opacity", every: glow, from: start, steps: 24) { look.glow.0 + look.glow.1 * sin($0 * 2 * .pi) }
            loop(bar, "bounds.size.height", every: glow, from: start, steps: 24) { look.line.0 + look.line.1 * sin($0 * 2 * .pi) }
            if i.isMultiple(of: 3) {
                let dot = spark(look.spark, c), trips = 14.0, first = Self.noise(i)
                loop(dot, "position", every: Self.turn, steps: 96, jumps: (1...14).map { (Double($0) - first) / trips }) { share in
                    let (a, b) = ends(share)
                    return spot(a + (b - a) * (share * trips + first).truncatingRemainder(dividingBy: 1))
                }
                depth(dot, middle)
                loop(dot, "opacity", every: Self.turn) { let z = middle($0); return 0.9 * (0.6 + 0.4 * z) * faded(z) }
            }
        }
        for i in shape.nodes.indices {
            let dot = spark(look.point.0, i.isMultiple(of: look.colourEvery) ? color(i) : Self.white)
            let start = (Double(i) * 2.4 / (2 * .pi)).truncatingRemainder(dividingBy: 1)
            depth(dot) { node(i, $0).z }
            loop(dot, "position", every: Self.turn) { spot(node(i, $0)) }
            loop(dot, "opacity", every: Self.turn) { let z = node(i, $0).z; return min(1, 0.86 + 0.2 * z) * max(0.75, faded(z)) }
            loop(dot, "bounds.size", every: Self.turn) {
                let size = 2 * (look.point.0 + look.point.1 * node(i, $0).z)
                return CGSize(width: size, height: size)
            }
            loop(dot, "transform.scale", every: Self.beat(1.9), from: start, steps: 24) { 1 + look.swell * max(0, sin($0 * 2 * .pi)) }
        }
    }

    /// Seconds for one beat at this speed.
    static func beat(_ speed: Double) -> Double { 2 * .pi / speed }

    static func noise(_ i: Int) -> Double {
        let x = sin(Double(i) * 127.1 + 311.7) * 43758.5453
        return x - x.rounded(.down)
    }
}

/// The globe's points and links. The icon has 14 points; `ICON` in web/js/mind.js is the same shape. `fine` is the globe
/// inside the ring of sources, as in web/js/orbit.js.
struct MindShape {
    static let globe = MindShape(count: 30, reach: 0.42), icon = MindShape(count: 14, reach: 0.95), fine = MindShape(count: 52, reach: 0.33)

    let nodes: [SIMD3<Double>]
    /// Every point at every pose of one turn, worked out once.
    let path: [[SIMD3<Double>]]
    let links: [(Int, Int)]

    init(count: Int, reach: Double) {
        let nodes = (0..<count).map { i in
            let y = 1 - 2 * (Double(i) + 0.5) / Double(count), r = (1 - y * y).squareRoot(), a = Double(i) * 2.39996
            return SIMD3(cos(a) * r, y, sin(a) * r)
        }
        let poses = LoopStage.poses, tilt = LoopStage.tilt
        self.nodes = nodes
        path = nodes.map { n in
            (0...poses).map { pose in
                let a = Double(pose) / Double(poses) * 2 * .pi
                let x = n.x * cos(a) + n.z * sin(a), z = -n.x * sin(a) + n.z * cos(a)
                return SIMD3(x, n.y * cos(tilt) - z * sin(tilt), n.y * sin(tilt) + z * cos(tilt))
            }
        }
        links = nodes.indices.flatMap { i in
            nodes.indices.compactMap { j in
                let gap = nodes[i] - nodes[j]
                return j > i && (gap * gap).sum() < reach ? (i, j) : nil
            }
        }
    }
}

/// Each colour's soft spark, painted once and reused every frame.
enum MindSprites {
    private static var sparks = [RGB: CGImage]()
    static let space = CGColorSpace(name: CGColorSpace.sRGB)!

    static func gradient(_ stops: [(RGB, Double, Double)]) -> CGGradient? {
        CGGradient(colorSpace: space, colorComponents: stops.flatMap { [$0.0.red, $0.0.green, $0.0.blue, $0.1].map { CGFloat($0) } },
                   locations: stops.map { CGFloat($0.2) }, count: stops.count)
    }

    static func spark(_ color: RGB) -> CGImage? {
        if let made = sparks[color] { return made }
        guard let g = CGContext(data: nil, width: 64, height: 64, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                                bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue),
              let glow = gradient([(RGB(0xFFFFFF), 1, 0), (RGB(0xFFFFFF), 1, 0.1), (color, 1, 0.24), (color, 0.36, 0.42), (color, 0, 1)])
        else { return nil }
        let middle = CGPoint(x: 32, y: 32)
        g.drawRadialGradient(glow, startCenter: middle, startRadius: 0, endCenter: middle, endRadius: 32, options: [])
        sparks[color] = g.makeImage()
        return sparks[color]
    }
}

typealias MindView = LayerSceneView<MindScene>

final class LayerSceneView<Scene: LayerScene>: FrameClockView {
    var scene: Scene? { didSet { if scene != oldValue { redraw() } } }
    private let stage = CALayer()
    private var built: (scene: Scene, still: Bool)?

    override var pace: Float { 0 }
    override func moves(_ moving: Bool) { stage.speed = moving ? 1 : 0 } // no work while off screen

    /// Builds the layers again, only for a new picture or when motion is switched on or off.
    override func redraw() {
        #if os(iOS)
        let host: CALayer? = layer
        #else
        wantsLayer = true
        let host = layer
        #endif
        guard let host, let scene, built?.scene != scene || built?.still != still else { return }
        built = (scene, still)
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        if stage.superlayer !== host { host.addSublayer(stage) }
        stage.position = CGPoint(x: scene.bleed, y: scene.bleed)
        stage.sublayers = nil
        scene.build(in: stage, moving: !still)
        CATransaction.commit()
    }
}
