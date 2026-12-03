import SwiftUI

// The rain ribbon under the hour-by-hour strip (owner, 28 Nov 2026): a smooth
// area that rises with each hour's amount and changes colour along its length by intensity, with streaks inside
// and a dot at the peak. Dry stretches show a dotted baseline with a quiet "Dry" mark on each stretch.
// Beta, like the strip it sits in: no accuracy claim.

nonisolated enum RibbonText {
    /// mm per hour that fills the ribbon's height. The height uses a square-root scale so drizzle still shows
    /// and a downpour does not flatten the rest.
    static let fullAt = 6.0

    /// Height share for an hour's rate, 0 to 1.
    static func level(_ rate: Double) -> Double {
        guard rate >= 0.05 else { return 0 }
        return (min(rate, fullAt) / fullAt).squareRoot()
    }

    /// Where the "Dry" marks go, as tile positions (2.5 is halfway between tiles 2 and 3): one per dry stretch of
    /// 2+ entries (or on a group that is all dry), repeated every `every` entries or fewer on long stretches so one
    /// is always on screen. The `keepClear` tile (the current hour, which holds the now stem) breaks a stretch.
    static func dryMarks(_ bands: [Band], keepClear: Int? = nil, every: Int = 5) -> [Double] {
        let allDry = !bands.isEmpty && bands.allSatisfy { $0 == .none }
        let dry = bands.indices.map { bands[$0] == .none && $0 != keepClear }
        var out: [Double] = []
        var i = 0
        while i < dry.count {
            guard dry[i] else { i += 1; continue }
            var j = i
            while j + 1 < dry.count, dry[j + 1] { j += 1 }
            let length = j - i + 1
            if length >= 2 || (allDry && keepClear == nil) {
                let chunks = (length + every - 1) / every
                let size = Double(length) / Double(chunks)
                for c in 0..<chunks { out.append(Double(i) + size * (Double(c) + 0.5) - 0.5) }
            }
            i = j + 1
        }
        return out
    }

    /// `unknown`: the file has no amount for the hour. Drawn like nothing falling but never marked "Dry" (to-do #58).
    enum Band: Equatable { case none, light, moderate, heavy, snow, mixed, unknown }

    /// The colour band for an hour: snow and mixed by type; rain by ECCC's rate bands (`SkyLook`).
    static func band(_ entry: ForecastHour) -> Band {
        guard let rate = HourlyText.rate(entry) else { return .unknown }
        guard rate >= 0.05 else { return .none }
        switch entry.condition {
        case .snow: return .snow
        case .mixed: return .mixed
        default:
            if rate >= SkyLook.heavyRainMin { return .heavy }
            if rate > SkyLook.lightRainMax { return .moderate }
            return .light
        }
    }

    /// One line under the strip for the shown hours: "11 PM to 10 AM · about 1.4 mm, light rain", or "Dry"
    /// (the card shows this line only when something falls).
    static func spell(_ entries: [ForecastHour], unit: RainUnit, timeZone: TimeZone) -> String {
        let wet = entries.filter { ($0.precipMM ?? 0) >= 0.05 }
        guard let first = wet.first, let last = wet.last else {
            // "Dry" only when every hour has an amount (to-do #58).
            guard entries.allSatisfy({ $0.precipMM != nil }) else { return ValueText.missing }
            return String(localized: "Dry", comment: "Rain ribbon: no precipitation in the shown hours")
        }
        let total = wet.compactMap(\.precipMM).reduce(0, +)
        let peak = wet.compactMap { HourlyText.rate($0) }.max() ?? 0
        let snow = wet.allSatisfy { $0.condition == .snow }
        let kind: String
        if snow {
            kind = String(localized: "snow", comment: "Rain ribbon summary: kind")
        } else if peak >= SkyLook.heavyRainMin {
            kind = String(localized: "heavy at times", comment: "Rain ribbon summary: kind")
        } else if peak > SkyLook.lightRainMax {
            kind = String(localized: "moderate at times", comment: "Rain ribbon summary: kind")
        } else {
            kind = String(localized: "light", comment: "Rain ribbon summary: kind")
        }
        let amount = ValueText.precipitation(total, in: unit)
        return String(localized: "\(HourlyText.time(first, timeZone: timeZone)) to \(HourlyText.time(last, timeZone: timeZone)) · about \(amount), \(kind)",
                      comment: "Rain ribbon summary: start, end, total amount, kind")
    }
}

extension RibbonText.Band {
    var colour: Color {
        switch self {
        case .none, .unknown: .clear
        case .light: Color(RGB(0x8CD3FF))      // sky blue
        case .moderate: Color(RGB(0x4E9BFF))   // deep blue
        case .heavy: Color(RGB(0xB794FF))      // violet
        case .snow: .white
        case .mixed: Color(RGB(0xD3D8FF))      // pale lavender
        }
    }
}

/// The ribbon for one day's group of tiles. `step` is a tile's width plus the spacing between tiles.
/// Dry stretches of 2+ entries get a "Dry" mark on the baseline, repeated so one is always on screen (owner,
/// 29 Nov 2026: dry hours must not read as empty space). `now` puts the now stem under the current tile.
struct HourRibbon: View {
    let entries: [ForecastHour]
    let tile: CGFloat
    let step: CGFloat
    var height: CGFloat = HourRibbon.height
    var now: HourlyText.NowSpot? = nil
    static let height: CGFloat = 46
    /// When nothing falls anywhere in the strip, the lane only needs room for its "Dry" marks.
    static let dryHeight: CGFloat = 24

    var body: some View {
        let rates = entries.map { HourlyText.rate($0) ?? 0 }
        let bands = entries.map(RibbonText.band)
        let width = CGFloat(entries.count) * step - (step - tile)
        let wet = bands.contains { $0 != .none && $0 != .unknown }
        ZStack(alignment: .topLeading) {
            Canvas { ctx, size in
                // Dotted baseline under everything: dry hours read as nothing falling.
                var base = Path()
                base.move(to: CGPoint(x: 2, y: size.height - 1))
                base.addLine(to: CGPoint(x: size.width - 2, y: size.height - 1))
                ctx.stroke(base, with: .color(.white.opacity(0.28)),
                           style: StrokeStyle(lineWidth: 1.5, lineCap: .round, dash: [1, 5]))
                guard wet else { return }
                let pts = rates.enumerated().map { i, r in
                    CGPoint(x: CGFloat(i) * step + tile / 2,
                            y: size.height - CGFloat(RibbonText.level(r)) * (size.height - 6))
                }
                let stops = pts.enumerated().map { i, pt in
                    Gradient.Stop(color: bands[i].colour, location: min(max(pt.x / size.width, 0), 1))
                }
                let along = GraphicsContext.Shading.linearGradient(Gradient(stops: stops), startPoint: .zero,
                                                                  endPoint: CGPoint(x: size.width, y: 0))
                let area = Self.curve(pts, closeTo: size.height, width: size.width)
                ctx.drawLayer { layer in
                    layer.clip(to: area)
                    layer.fill(Path(CGRect(origin: .zero, size: size)), with: along)
                    layer.fill(Path(CGRect(origin: .zero, size: size)),
                               with: .linearGradient(Gradient(colors: [.clear, Color(Palette.card).opacity(0.75)]),
                                                     startPoint: .zero, endPoint: CGPoint(x: 0, y: size.height)))
                    // Streaks: more where it is wetter.
                    for (i, r) in rates.enumerated() where r >= 0.1 {
                        let n = min(1 + Int(r), 5)
                        for k in 0..<n {
                            let x = CGFloat(i) * step + tile / 2 + CGFloat(k - n / 2) * 7 + CGFloat((i * 13 + k * 7) % 5) - 2
                            let y = size.height - 8 - CGFloat((i * 11 + k * 17) % 22)
                            var s = Path()
                            s.move(to: CGPoint(x: x + 2, y: y - 6))
                            s.addLine(to: CGPoint(x: x, y: y))
                            layer.stroke(s, with: .color(.white.opacity(0.45)), style: StrokeStyle(lineWidth: 1.4, lineCap: .round))
                        }
                    }
                }
                // Crest with a soft glow, then a dot at the peak.
                let crest = Self.curve(pts, closeTo: nil, width: size.width)
                ctx.stroke(crest, with: .color(.white.opacity(0.22)), style: StrokeStyle(lineWidth: 5, lineCap: .round))
                ctx.stroke(crest, with: along, style: StrokeStyle(lineWidth: 2, lineCap: .round))
                if let i = rates.indices.max(by: { rates[$0] < rates[$1] }), rates[i] >= 0.5 {
                    ctx.fill(Path(ellipseIn: CGRect(x: pts[i].x - 4, y: pts[i].y - 4, width: 8, height: 8)), with: .color(.white))
                }
            }
            ForEach(RibbonText.dryMarks(bands, keepClear: now?.index), id: \.self) { centre in
                RibbonDryMark()
                    .position(x: CGFloat(centre) * step + tile / 2, y: height - 12)
            }
            if let now {
                RibbonNowStem(height: height)
                    .offset(x: now.x - RibbonNowStem.width / 2)
            }
        }
        .frame(width: width, height: height)
        .accessibilityHidden(true) // each tile reads its own amount, and the current tile says it is now
    }

    /// A smooth curve through the points (Catmull-Rom), extended flat to both edges.
    static func curve(_ pts: [CGPoint], closeTo bottom: CGFloat?, width: CGFloat) -> Path {
        var p = Path()
        guard let first = pts.first, let last = pts.last else { return p }
        let all = [CGPoint(x: 0, y: first.y)] + pts + [CGPoint(x: width, y: last.y)]
        if let bottom { p.move(to: CGPoint(x: 0, y: bottom)); p.addLine(to: all[0]) } else { p.move(to: all[0]) }
        for i in 0..<(all.count - 1) {
            let p0 = all[max(i - 1, 0)], p1 = all[i], p2 = all[i + 1], p3 = all[min(i + 2, all.count - 1)]
            p.addCurve(to: p2,
                       control1: CGPoint(x: p1.x + (p2.x - p0.x) / 6, y: p1.y + (p2.y - p0.y) / 6),
                       control2: CGPoint(x: p2.x - (p3.x - p1.x) / 6, y: p2.y - (p3.y - p1.y) / 6))
        }
        if let bottom { p.addLine(to: CGPoint(x: width, y: bottom)); p.closeSubpath() }
        return p
    }
}

/// The small "Dry" mark that sits on the baseline over a dry stretch. Text only: a drop beside "Dry" reads as
/// rain (owner, 29 Nov 2026).
struct RibbonDryMark: View {
    var body: some View {
        Text("Dry", comment: "Rain ribbon: a stretch of hours with no precipitation")
            .font(.inter(10.5, .bold, relativeTo: .caption2))
            .foregroundStyle(Color(Palette.textSecondary))
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(Capsule().fill(Color(Palette.card)))
            .fixedSize()
    }
}

/// Now (owner, 29 Nov 2026, option G): a thin stem that rises from the ribbon's baseline and stops short of
/// the tiles, with a dot on the baseline, so now lines up with whether anything is falling.
struct RibbonNowStem: View {
    let height: CGFloat
    static let width: CGFloat = 9

    var body: some View {
        ZStack(alignment: .top) {
            Capsule().fill(Color(Palette.nowMarker))
                .frame(width: 2, height: max(height - 4, 0))
            Circle().fill(Color(Palette.nowMarker))
                .overlay(Circle().stroke(Color(Palette.card), lineWidth: 1.5))
                .frame(width: Self.width, height: Self.width)
                .offset(y: height - Self.width)
        }
        .frame(width: Self.width, height: height, alignment: .top)
    }
}

/// The key under the strip: what the ribbon's colours mean.
struct RibbonKey: View {
    var body: some View {
        HStack(spacing: 10) {
            key(.light, String(localized: "Light", comment: "Rain ribbon key"))
            key(.moderate, String(localized: "Moderate", comment: "Rain ribbon key"))
            key(.heavy, String(localized: "Heavy", comment: "Rain ribbon key"))
            key(.snow, String(localized: "Snow", comment: "Rain ribbon key"))
        }
        .accessibilityHidden(true)
    }

    private func key(_ band: RibbonText.Band, _ name: String) -> some View {
        HStack(spacing: 4) {
            Capsule().fill(band.colour).frame(width: 14, height: 6)
            Text(verbatim: name).font(.inter(11, .semibold, relativeTo: .caption2))
                .foregroundStyle(Color(Palette.textSecondary))
        }
    }
}
