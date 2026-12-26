import CoreText
import SwiftUI

/// The Certainty tile's picture (owner, 26 Dec 2026, look H3.1): the sources circle the live globe and feed it, a bigger
/// dot for more weight. The number stands inside the globe, tinted by the sources as they pass, with the near links
/// crossing it. "Certainty" sits on a glass tag at the globe's foot, its rim in the same light.
/// Same picture as web/js/orbit.js; keep the two in step. Core Animation moves all of it, as in `MindScene`.
struct OrbitScene: LayerScene {
    struct Source: Equatable {
        let color: RGB
        let weight: Double
    }

    /// The picture's own size; `zoom` makes it bigger for large type.
    static let size = CGSize(width: 230, height: 206)
    private static let middle = CGPoint(x: 115, y: 118), globe = 54.0, ring = 76.0, digits = 41.0, cap = 0.727
    /// Seconds for the sources to go once round, for their data to reach the globe, and for the number to count up.
    private static let round = 2 * Double.pi / 0.14, feed = 1 / 0.55, fill = 0.95

    let sources: [Source]
    /// Whole percent. Nil where nothing was measured.
    let share: Int?
    let word: String
    /// Count up from 0, the first time a place's Certainty is shown.
    let counts: Bool
    let zoom: CGFloat

    var bleed: CGFloat { 0 }

    /// Where source `i` of `count` sits round the ring, in turns: far from its neighbours in weight, evenly spaced.
    static func seat(_ i: Int, of count: Int) -> Double {
        func divisor(_ a: Int, _ b: Int) -> Int { b == 0 ? a : divisor(b, a % b) }
        var step = max(1, (count - 1) / 2)
        while divisor(count, step) != 1 { step -= 1 }
        return Double(i * step % count) / Double(count)
    }

    func build(in root: CALayer, moving: Bool) {
        guard !sources.isEmpty else { return }
        let stage = CALayer()
        stage.transform = CATransform3DMakeScale(zoom, zoom, 1)
        root.addSublayer(stage)
        let total = sources.reduce(0) { $0 + $1.weight }
        let weights = sources.map { total > 0 ? $0.weight / total : 1 / Double(sources.count) }
        let seats = sources.indices.map { Self.seat($0, of: sources.count) * 2 * .pi }
        let loops = LoopStage(stage: stage, moving: moving), full = CGRect(origin: .zero, size: Self.size)

        // The number stands at depth 0; the globe's links pass behind it and in front of it.
        let glow = picture(full) { g in
            Self.disc(g, Self.middle, Self.globe * 1.5, [(RGB(0x4C8DFF), 0.42, 0), (RGB(0x4C8DFF), 0, 1)])
            g.setStrokeColor(Self.paint(RGB(red: 160 / 255, green: 195 / 255, blue: 1), 0.28))
            g.setLineWidth(1)
            g.strokeEllipse(in: Self.square(Self.middle, Self.ring))
        }
        add(glow, to: stage, depth: -9)
        let shade = picture(full) { Self.disc($0, Self.middle, Self.globe * 0.8, [(RGB(0x0A2050), 0.9, 0), (RGB(0x0A2050), 0, 1)]) }
        add(shade, to: stage, depth: 0)
        let wires = wheel(loops, depth: -8), riders = wheel(loops, depth: 5)

        let own = CGRect(x: -115, y: -115, width: 230, height: 230) // the turning layers, measured from the globe's middle
        add(picture(own) { g in
            for (i, source) in sources.enumerated() {
                g.setStrokeColor(Self.paint(source.color, 0.45))
                g.setLineWidth(1)
                g.setLineCap(.round)
                g.addLines(between: (0...10).map { Self.path(seats[i], Double($0) / 10) })
                g.strokePath()
            }
        }, to: wires, depth: 0)
        add(picture(own) { g in // the trail behind each source
            for (i, source) in sources.enumerated() {
                let r = Self.dot(weights[i])
                for j in 1..<9 {
                    let size = r * 1.5 * (1 - Double(j) * 0.08)
                    g.setAlpha(0.3 * (1 - Double(j) / 9))
                    if let spark = MindSprites.spark(source.color) {
                        g.draw(spark, in: Self.square(Self.at(seats[i] - Double(j) * 0.045, Self.ring), size))
                    }
                }
            }
        }, to: riders, depth: 0)

        var look = GlobeLook(shape: .fine, center: Self.middle, radius: Self.globe)
        look.line = (1.9, 0.84)
        look.spark = 5.2
        look.point = (5.6, 2.2)
        look.swell = 0.4
        look.colourEvery = 3
        look.glow = (0.78, 0.22)
        look.veil = { 1 - 0.66 * min(1, max(0, $0 / 0.25)) } // near links stay faint, so the number is easy to read
        // The web adds light to light; here a little white in each colour gives the same glow.
        loops.globe(look) { sources[ThinkingMind.sourceShare($0, weights)].color.mixed(with: RGB(0xFFFFFF), 0.2) }
        number(in: stage, seats: seats, weights: weights, loops)

        let feeds = LoopStage(stage: riders, moving: moving)
        for (i, source) in sources.enumerated() {
            for j in (0..<5).reversed() { // the data it feeds in, with a short tail
                let late = Double(j) * 0.05, size = (3.4 + weights[i].squareRoot() * 9) * (1 - Double(j) * 0.13)
                let dot = feeds.spark(size, source.color), start = LoopStage.noise(i + 3), jumps = j == 0 ? [] : [late]
                feeds.loop(dot, "position", every: Self.feed, from: start, steps: 16, jumps: jumps) { Self.path(seats[i], max(0, $0 - late)) }
                feeds.loop(dot, "opacity", every: Self.feed, from: start, steps: 16, jumps: jumps) { f in
                    f < late ? 0 : (j == 0 ? 1 : 0.4 * (1 - Double(j) / 5)) * min(1, (1 - f) * 6 + 0.25)
                }
            }
            let r = Self.dot(weights[i]), ball = CALayer(), box = Self.square(.zero, r * 2.8)
            ball.contents = image(box) { g in
                Self.disc(g, .zero, r * 2.8, [(source.color, 0.48, 0), (source.color, 0, 1)])
                g.setFillColor(Self.paint(source.color, 1))
                g.fillEllipse(in: Self.square(.zero, r))
                g.setFillColor(Self.paint(RGB(0xFFFFFF), 0.55))
                g.fillEllipse(in: Self.square(CGPoint(x: -r * 0.22, y: -r * 0.24), r * 0.34))
            }
            ball.bounds = box
            ball.position = Self.at(seats[i], Self.ring)
            riders.addSublayer(ball)
            feeds.loop(ball, "transform.rotation.z", every: Self.round, steps: 4) { -$0 * 2 * .pi } // its highlight stays on top
        }
        tag(in: stage, seats: seats, loops)

        if counts, moving {
            for layer in [wires, riders] {
                let arrive = CABasicAnimation(keyPath: "opacity")
                arrive.fromValue = 0
                arrive.duration = Self.fill
                arrive.beginTime = CACurrentMediaTime()
                arrive.fillMode = .backwards
                layer.add(arrive, forKey: "arrive")
            }
        }
    }

    // MARK: The number

    /// White, with each side tinted by the sources passing there. The % is left out of the centring.
    private func number(in stage: CALayer, seats: [Double], weights: [Double], _ loops: LoopStage) {
        let box = CGRect(x: 45, y: 80, width: 140, height: 72), y = Self.middle.y - 2
        let halo = picture(box) { g in
            g.setShadow(offset: .zero, blur: 13 * scale, color: Self.paint(RGB(0x7DB4FF), 1))
            digits(g, share)
        }
        add(halo, to: stage, depth: 0.0001)
        let ink = CALayer(), mask = picture(box) { digits($0, share) }
        ink.frame = box
        ink.bounds = box
        ink.backgroundColor = Self.paint(RGB(0xFFFFFF), 1)
        ink.zPosition = 0.0002
        ink.mask = mask
        stage.addSublayer(ink)
        for (i, source) in sources.enumerated() {
            let r = 17 + 30 * weights[i].squareRoot(), color = source.color.mixed(with: RGB(0xFFFFFF), 0.3), tint = CALayer()
            tint.contents = image(Self.square(.zero, r)) {
                Self.disc($0, .zero, r, [(color, 0.9, 0), (color, 0.56, 0.5), (color, 0, 1)])
            }
            tint.bounds = Self.square(.zero, r)
            ink.addSublayer(tint)
            loops.loop(tint, "position", every: Self.round) { f in
                let a = seats[i] + f * 2 * .pi
                return CGPoint(x: Self.middle.x + 4 + cos(a) * 42, y: y + sin(a) * 25)
            }
        }
        guard counts, loops.moving, let share, share > 0 else { return }
        let steps = min(24, share)
        let count = CAKeyframeAnimation(keyPath: "contents")
        count.values = (0...steps).compactMap { step in
            image(box) { digits($0, Int((Double(share) * (1 - pow(1 - Double(step) / Double(steps), 3))).rounded())) }
        }
        count.calculationMode = .discrete
        count.duration = Self.fill
        count.beginTime = CACurrentMediaTime()
        count.fillMode = .backwards
        mask.add(count, forKey: "count")
        let warm = CABasicAnimation(keyPath: "opacity")
        warm.fromValue = 0
        warm.duration = Self.fill
        warm.beginTime = count.beginTime
        warm.fillMode = .backwards
        halo.add(warm, forKey: "warm")
    }

    private func digits(_ g: CGContext, _ value: Int?) {
        let base = Self.middle.y - 2 + Self.cap * Self.digits / 2, white = Self.paint(RGB(0xFFFFFF), 1)
        let big = Self.line(value.map(String.init) ?? ValueText.missing, .extraBold, Self.digits, white, spacing: -0.035)
        let reach = Self.centred(g, big, CGPoint(x: Self.middle.x, y: base))
        guard value != nil else { return }
        let small = Self.digits * 0.46
        Self.put(g, Self.line("%", .extraBold, small, white),
                 CGPoint(x: Self.middle.x + reach + Self.digits * 0.045, y: base - Self.cap * (Self.digits - small)))
    }

    // MARK: The tag

    /// Its rim takes the colour of whichever source is passing on that side.
    private func tag(in stage: CALayer, seats: [Double], _ loops: LoopStage) {
        let centre = CGPoint(x: Self.middle.x, y: Self.middle.y + Self.globe - 1)
        let pill = CGRect(x: centre.x - 41, y: centre.y - 11.5, width: 82, height: 23), box = pill.insetBy(dx: -16, dy: -16)
        let shape = CGPath(roundedRect: pill, cornerWidth: 11.5, cornerHeight: 11.5, transform: nil)
        let blue = Self.paint(RGB(0x7DB4FF), 1)
        add(picture(box) { g in
            g.saveGState()
            g.setShadow(offset: .zero, blur: 7 * scale, color: blue)
            g.addPath(shape)
            g.setStrokeColor(blue)
            g.setLineWidth(1.5)
            g.strokePath()
            g.restoreGState()
            g.addPath(shape)
            g.setFillColor(Self.paint(RGB(0x0D265C), 0.93))
            g.fillPath()
        }, to: stage, depth: 8)

        let rim = CALayer(), edge = CAShapeLayer(), light = CALayer(), around = Self.square(.zero, 46)
        rim.frame = box
        rim.bounds = box
        rim.zPosition = 9
        edge.path = shape.copy(strokingWithWidth: 1.5, lineCap: .butt, lineJoin: .round, miterLimit: 1)
        rim.mask = edge
        light.contents = image(around) { g in
            let order = zip(seats, sources).map { ($0 / (2 * .pi), $1.color) }.sorted { $0.0 < $1.0 }
            guard let turn = MindSprites.gradient(order.map { ($0.1, 1, $0.0) } + [(order[0].1, 1, 1)]) else { return }
            CGContextDrawConicGradient(g, turn, .zero, 0)
        }
        light.bounds = around
        light.position = centre
        rim.addSublayer(light)
        stage.addSublayer(rim)
        loops.loop(light, "transform.rotation.z", every: Self.round, steps: 4) { $0 * 2 * .pi }

        add(picture(box) { g in
            g.setShadow(offset: .zero, blur: 6 * scale, color: blue)
            Self.centred(g, Self.line(word, .semibold, 13, Self.paint(RGB(0xE4EFFF), 1)), CGPoint(x: centre.x, y: centre.y + 4.7))
        }, to: stage, depth: 10)
    }

    // MARK: Drawing

    /// A layer turning with the sources.
    private func wheel(_ loops: LoopStage, depth: CGFloat) -> CALayer {
        let wheel = CALayer()
        wheel.position = Self.middle
        wheel.zPosition = depth
        loops.stage.addSublayer(wheel)
        loops.loop(wheel, "transform.rotation.z", every: Self.round, steps: 4) { $0 * 2 * .pi }
        return wheel
    }

    private func add(_ layer: CALayer, to stage: CALayer, depth: CGFloat) {
        layer.zPosition = depth
        stage.addSublayer(layer)
    }

    private var scale: CGFloat { 3 * zoom }

    private func picture(_ box: CGRect, _ draw: (CGContext) -> Void) -> CALayer {
        let layer = CALayer()
        layer.frame = box
        layer.contents = image(box, draw)
        return layer
    }

    /// Draws in the picture's own coordinates, y down.
    private func image(_ box: CGRect, _ draw: (CGContext) -> Void) -> CGImage? {
        let width = Int((box.width * scale).rounded(.up)), height = Int((box.height * scale).rounded(.up))
        guard let g = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0, space: MindSprites.space,
                                bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
        g.translateBy(x: 0, y: CGFloat(height))
        g.scaleBy(x: CGFloat(width) / box.width, y: -CGFloat(height) / box.height)
        g.translateBy(x: -box.minX, y: -box.minY)
        draw(g)
        return g.makeImage()
    }

    private static func dot(_ weight: Double) -> Double { 2.3 + weight.squareRoot() * 6.2 }
    private static func at(_ angle: Double, _ radius: Double) -> CGPoint { CGPoint(x: cos(angle) * radius, y: sin(angle) * radius) }
    /// The way from a source's seat into the globe.
    private static func path(_ seat: Double, _ f: Double) -> CGPoint { at(seat - 0.35 * f, ring - (ring - globe + 2) * f) }
    private static func square(_ middle: CGPoint, _ r: Double) -> CGRect { CGRect(x: middle.x - r, y: middle.y - r, width: 2 * r, height: 2 * r) }
    private static func paint(_ c: RGB, _ alpha: Double) -> CGColor { CGColor(srgbRed: c.red, green: c.green, blue: c.blue, alpha: alpha) }

    private static func disc(_ g: CGContext, _ middle: CGPoint, _ r: Double, _ stops: [(RGB, Double, Double)]) {
        guard let fill = MindSprites.gradient(stops) else { return }
        g.drawRadialGradient(fill, startCenter: middle, startRadius: 0, endCenter: middle, endRadius: r, options: [])
    }

    private static func line(_ text: String, _ weight: AppFont.Weight, _ size: Double, _ color: CGColor, spacing: Double = 0) -> CTLine {
        _ = AppFont.registered
        let font = CTFontCreateWithName(weight.rawValue as CFString, size, nil)
        return CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: [
            NSAttributedString.Key(kCTFontAttributeName as String): font,
            NSAttributedString.Key(kCTForegroundColorAttributeName as String): color,
            NSAttributedString.Key(kCTKernAttributeName as String): spacing * size,
        ]))
    }

    private static func put(_ g: CGContext, _ line: CTLine, _ point: CGPoint) {
        g.textMatrix = CGAffineTransform(scaleX: 1, y: -1)
        g.textPosition = point
        CTLineDraw(line, g)
    }

    /// Text with its ink centred on the point. Returns how far the ink reaches to the right of it.
    @discardableResult
    private static func centred(_ g: CGContext, _ line: CTLine, _ point: CGPoint) -> CGFloat {
        let ink = CTLineGetBoundsWithOptions(line, .useGlyphPathBounds)
        put(g, line, CGPoint(x: point.x - ink.midX, y: point.y))
        return ink.width / 2
    }
}
