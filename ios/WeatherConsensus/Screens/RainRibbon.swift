import SwiftUI

// The rain ribbon under the hour-by-hour strip (owner, 28 Nov 2026): a smooth
// area that rises with each hour's amount and changes colour along its length by intensity, with streaks inside
// and a dot at the peak. Dry stretches show a dotted baseline; a fully dry day shows a quiet "Dry" mark.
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

    enum Band: Equatable { case none, light, moderate, heavy, snow, mixed }

    /// The colour band for an hour: snow and mixed by type; rain by ECCC's rate bands (`SkyLook`).
    static func band(_ entry: ForecastHour) -> Band {
        let rate = HourlyText.rate(entry) ?? 0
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

    /// One line under the strip for the shown hours: "11 PM to 10 AM · about 1.4 mm, light rain", or "Dry".
    static func spell(_ entries: [ForecastHour], unit: RainUnit) -> String {
        let wet = entries.filter { ($0.precipMM ?? 0) >= 0.05 }
        guard let first = wet.first, let last = wet.last else {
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
        return String(localized: "\(HourlyText.time(first)) to \(HourlyText.time(last)) · about \(amount), \(kind)",
                      comment: "Rain ribbon summary: start, end, total amount, kind")
    }
}

extension RibbonText.Band {
    var colour: Color {
        switch self {
        case .none: .clear
        case .light: Color(RGB(0x8CD3FF))      // sky blue
        case .moderate: Color(RGB(0x4E9BFF))   // deep blue
        case .heavy: Color(RGB(0xB794FF))      // violet
        case .snow: .white
        case .mixed: Color(RGB(0xD3D8FF))      // pale lavender
        }
    }
}

/// The ribbon for one day's group of tiles. `step` is a tile's width plus the spacing between tiles.
struct HourRibbon: View {
    let entries: [ForecastHour]
    let tile: CGFloat
    let step: CGFloat
    static let height: CGFloat = 46

    var body: some View {
        let rates = entries.map { HourlyText.rate($0) ?? 0 }
        let bands = entries.map(RibbonText.band)
        let width = CGFloat(entries.count) * step - (step - tile)
        Group {
            if bands.allSatisfy({ $0 == .none }) {
                RibbonDryLane(width: width)
            } else {
                Canvas { ctx, size in
                    let pts = rates.enumerated().map { i, r in
                        CGPoint(x: CGFloat(i) * step + tile / 2,
                                y: size.height - CGFloat(RibbonText.level(r)) * (size.height - 6))
                    }
                    let stops = pts.enumerated().map { i, pt in
                        Gradient.Stop(color: bands[i].colour, location: min(max(pt.x / size.width, 0), 1))
                    }
                    let along = GraphicsContext.Shading.linearGradient(Gradient(stops: stops), startPoint: .zero,
                                                                      endPoint: CGPoint(x: size.width, y: 0))
                    // Dotted baseline under everything: dry hours read as nothing falling.
                    var base = Path()
                    base.move(to: CGPoint(x: 2, y: size.height - 1))
                    base.addLine(to: CGPoint(x: size.width - 2, y: size.height - 1))
                    ctx.stroke(base, with: .color(.white.opacity(0.28)),
                               style: StrokeStyle(lineWidth: 1.5, lineCap: .round, dash: [1, 5]))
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
                .frame(width: width, height: Self.height)
            }
        }
        .accessibilityHidden(true) // each tile reads its own amount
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

/// A dry stretch: the dotted baseline with a small "Dry" mark, the same height as the ribbon.
struct RibbonDryLane: View {
    let width: CGFloat

    var body: some View {
        ZStack(alignment: .bottom) {
            Path { p in
                p.move(to: CGPoint(x: 2, y: 0))
                p.addLine(to: CGPoint(x: max(width - 2, 2), y: 0))
            }
            .stroke(Color.white.opacity(0.28), style: StrokeStyle(lineWidth: 1.5, lineCap: .round, dash: [1, 5]))
            .frame(width: width, height: 1.5)
            .padding(.bottom, 0.5)
            HStack(spacing: 3) {
                Image(systemName: "drop").font(.system(size: 9, weight: .semibold))
                Text("Dry", comment: "Rain ribbon: a day group with no precipitation")
                    .font(.inter(10.5, .bold, relativeTo: .caption2))
            }
            .foregroundStyle(Color(Palette.textSecondary))
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(Capsule().fill(Color(Palette.card)))
            .padding(.bottom, 4)
        }
        .frame(width: max(width, 40), height: HourRibbon.height, alignment: .bottom)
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
