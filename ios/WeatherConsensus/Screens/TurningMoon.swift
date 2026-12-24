import SwiftUI

/// The turning moon (owner, 23 Dec 2026): the painted map (backend/scripts/draw_moon.py) wrapped round a ball that
/// turns once every 40 seconds, far side included, with tonight's real phase held still on it. Same drawing as web/js/moon.js;
/// keep the two in step.
struct TurningMoon: View {
    /// Seconds for one full turn.
    nonisolated static let turn = 40.0

    /// Moon minus Sun, 0 to 360 degrees (`MoonPhase.elongation`).
    let elongation: Double

    var body: some View {
        FrameClock(make: { MoonBallView() }) { $0.elongation = elongation }
            .background {
                let glow = Color(red: 0.84, green: 0.89, blue: 1)
                Circle().fill(RadialGradient(colors: [glow.opacity(0.28), glow.opacity(0.09), .clear], center: .center,
                                             startRadius: 34, endRadius: 50)).padding(-14)
            }
    }

    /// How brightly the sun lights a spot on the disc (x right, z towards us), 0 to 1, with a soft edge to the shadow.
    nonisolated static func sunlight(x: Double, z: Double, elongation: Double) -> Double {
        let e = elongation * .pi / 180
        return sunlight(x: x, z: z, sine: sin(e), cosine: cos(e))
    }

    /// The same with the angle's sine and cosine already worked out, for a loop over every spot.
    nonisolated static func sunlight(x: Double, z: Double, sine: Double, cosine: Double) -> Double {
        min(1, max(0, (x * sine - z * cosine) / 0.07 + 0.5))
    }
}

/// The painted map's brightness, read once.
struct MoonMap {
    let width: Int, height: Int
    let tone: [UInt8]

    static let painted: MoonMap? = {
        #if os(iOS)
        let image = UIImage(named: "moon-map")?.cgImage
        #else
        let image = NSImage(named: "moon-map")?.cgImage(forProposedRect: nil, context: nil, hints: nil)
        #endif
        guard let image else { return nil }
        let width = image.width, height = image.height
        var pixels = [UInt8](repeating: 0, count: width * height * 4)
        let drawn = pixels.withUnsafeMutableBytes { bytes in
            guard let g = CGContext(data: bytes.baseAddress, width: width, height: height, bitsPerComponent: 8,
                                    bytesPerRow: width * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                    bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return false }
            g.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
            return true
        }
        return drawn ? MoonMap(width: width, height: height, tone: stride(from: 0, to: pixels.count, by: 4).map { pixels[$0] }) : nil
    }()
}

/// The ball at one size and phase: everything about each pixel that does not change as it turns.
struct MoonBall {
    private struct Pixel {
        let at: Int, row: Int
        let column: Float, shade: Float, cover: Float
        var lit: Float
    }

    private static let tones: [Float] = (0...320).map { i in
        pow(min(1, max(0, (Float(i) / 256 - 0.5) * 1.18 + 0.5)), 1.05)
    }

    let size: Int
    private(set) var elongation: Double
    private let map: MoonMap
    private var pixels: [Pixel]
    /// Where each pixel sits on the ball (x right, z towards us), for the light.
    private let spots: [SIMD2<Double>]

    init(size: Int, elongation: Double, map: MoonMap) {
        self.size = size
        self.elongation = elongation
        self.map = map
        var made = [Pixel](), spots = [SIMD2<Double>]()
        for j in 0..<size {
            for i in 0..<size {
                let x = (Double(i) + 0.5) / Double(size) * 2 - 1, y = 1 - (Double(j) + 0.5) / Double(size) * 2
                let r = (x * x + y * y).squareRoot(), cover = min(1, (1 - r) * Double(size) / 2 + 0.5)
                guard cover > 0 else { continue }
                let z = max(0, 1 - r * r).squareRoot()
                let row = min(map.height - 1, Int((0.5 - asin(y) / .pi) * Double(map.height)))
                made.append(Pixel(at: (j * size + i) * 4, row: row * map.width,
                                  column: Float((atan2(x, z) / (2 * .pi) + 0.5) * Double(map.width)),
                                  shade: Float(0.6 + 0.4 * z.squareRoot()), cover: Float(cover), lit: 0))
                spots.append(SIMD2(x, z))
            }
        }
        pixels = made
        self.spots = spots
        light(elongation)
    }

    /// Moves the shadow to a new phase. The phase creeps on every minute, but the ball under it stays the same.
    mutating func light(_ elongation: Double) {
        self.elongation = elongation
        let e = elongation * .pi / 180, sine = sin(e), cosine = cos(e)
        for i in pixels.indices {
            pixels[i].lit = Float(0.16 + 0.84 * TurningMoon.sunlight(x: spots[i].x, z: spots[i].y, sine: sine, cosine: cosine))
        }
    }

    /// One frame. `turn` is 0 to 1; the ground moves from left to right, as it does on the real ball.
    func image(turn: Double) -> CGImage? {
        let shift = Float((1 - turn.truncatingRemainder(dividingBy: 1)) * Double(map.width)), width = map.width
        var out = Data(count: size * size * 4)
        out.withUnsafeMutableBytes { (out: UnsafeMutableRawBufferPointer) in
            map.tone.withUnsafeBufferPointer { ground in
                Self.tones.withUnsafeBufferPointer { tones in
                    pixels.withUnsafeBufferPointer { pixels in
                        for p in pixels {
                            let u = p.column + shift, whole = Int(u), part = u - Float(whole)
                            let a = Float(ground[p.row + whole % width]), b = Float(ground[p.row + (whole + 1) % width])
                            let tone = tones[Int((a + (b - a) * part) * 1.25 * p.shade + 0.5)]
                            // Unlit, then from dark ground to light; the same colours as web/js/moon.js.
                            out[p.at] = UInt8((18 + (44 + 208 * tone - 18) * p.lit) * p.cover)
                            out[p.at + 1] = UInt8((28 + (54 + 195 * tone - 28) * p.lit) * p.cover)
                            out[p.at + 2] = UInt8((56 + (82 + 158 * tone - 56) * p.lit) * p.cover)
                            out[p.at + 3] = UInt8(255 * p.cover)
                        }
                    }
                }
            }
        }
        guard let provider = CGDataProvider(data: out as CFData) else { return nil }
        return CGImage(width: size, height: size, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: size * 4,
                       space: CGColorSpace(name: CGColorSpace.sRGB)!,
                       bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue),
                       provider: provider, decode: nil, shouldInterpolate: true, intent: .defaultIntent)
    }
}

/// Hands each frame straight to the layer, so nothing else is drawn or laid out again.
private final class MoonBallView: FrameClockView {
    /// Every moon starts on the face we know and keeps turning when the page is drawn again.
    private static let start = CACurrentMediaTime()

    var elongation = 180.0 { didSet { if elongation != oldValue { redraw() } } }
    private var ball: MoonBall?

    override var pace: Float { 20 }

    override func redraw() {
        #if os(iOS)
        let scale = window?.screen.scale ?? 2, layer: CALayer? = layer
        #else
        let scale = window?.backingScaleFactor ?? 2
        wantsLayer = true
        #endif
        let size = Int((min(bounds.width, bounds.height) * min(scale, 3)).rounded())
        guard size > 0, let map = MoonMap.painted else { return }
        if ball?.size != size {
            ball = MoonBall(size: size, elongation: elongation, map: map)
        } else if ball?.elongation != elongation {
            ball?.light(elongation)
        }
        layer?.contents = ball?.image(turn: still ? 0 : (CACurrentMediaTime() - Self.start) / TurningMoon.turn)
    }

    #if os(iOS)
    override func layoutSubviews() { super.layoutSubviews(); redraw() }
    #else
    override func layout() { super.layout(); redraw() }
    #endif
}
