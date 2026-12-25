import SwiftUI

/// The wave under Next 24 hours, Hour by hour and the 14 days (owner, 23 and 24 Dec 2026): when rain or snow falls and
/// how hard, in one line across every column. Blue is rain, white is snow lying on it. Same numbers as web/js/outlook.js; keep the two in step.
nonisolated struct PrecipDrift: Equatable, Sendable {
    /// Millimetres of water. Snow is 10 to 1, so its millimetres are also its centimetres.
    struct Water: Equatable, Sendable {
        var rain = 0.0, snow = 0.0
        var total: Double { rain + snow }
        static func + (a: Water, b: Water) -> Water { Water(rain: a.rain + b.rain, snow: a.snow + b.snow) }
    }

    /// A height at `x`, counted in columns from the leading edge; both are shares of the full height.
    struct Mark: Equatable, Sendable { let x, top, rain: Double }

    /// An hour, or a day, with this much water fills the wave to the top.
    static let full = 6.0, fullDay = 60.0
    static let trace = 0.05

    let marks: [Mark]
    let columns: Int
    private let topSlopes, rainSlopes: [Double]

    /// The published snow depth is the snow and the rest is rain. An older file goes by the word, then the temperature
    /// rule the backend uses (0 °C or colder snow, 2 °C or warmer rain).
    static func water(_ hour: ForecastHour) -> Water {
        split(hour.precipMM, share(hour.condition, hour.temp), hour.snowCM)
    }

    /// A day's water: the published split, or the word, or the middle of its high and low.
    static func water(_ day: PlaceForecast.Day) -> Water {
        let middle = day.high.flatMap { high in day.low.map { (high + $0) / 2 } }
        let published = day.snowShare.flatMap { (0...1).contains($0) ? $0 : nil }
        return split(day.precipMM, published ?? share(day.condition, middle), day.snowCM)
    }

    private static func share(_ condition: WeatherCondition?, _ temp: Double?) -> Double? {
        switch condition {
        case .snow: 1
        case .rain: 0
        case .mixed: 0.5
        default: temp.map { $0 <= 0 ? 1 : $0 >= 2 ? 0 : 0.5 }
        }
    }

    private static func split(_ mm: Double?, _ share: Double?, _ snowCM: Double?) -> Water {
        guard let mm, mm >= trace else { return Water() }
        func cut(_ v: Double) -> Double { v < trace ? 0 : v }
        if let snow = snowCM {
            let rain = mm - snow // on a snow hour or day a little melting is not worth calling rain
            return Water(rain: (share ?? 0) >= 0.8 && rain < 0.15 * mm ? 0 : cut(rain), snow: cut(snow))
        }
        guard let share else { return Water() }
        return Water(rain: cut(mm * (1 - share)), snow: cut(mm * share))
    }

    /// Square root, so light snow still shows and a storm still stands out.
    static func level(_ mm: Double, full: Double = full) -> Double { mm > 0 ? min(1, (mm / full).squareRoot()) : 0 }

    /// One mark at the middle of each hour. A column holds the hours its part of the day has left, or one hour or day.
    init(_ parts: [[Water]], full: Double = full) {
        columns = parts.count
        let marks = parts.enumerated().flatMap { i, hours in
            hours.enumerated().map { j, water in
                let top = Self.level(water.total, full: full)
                return Mark(x: Double(i) + (Double(j) + 0.5) / Double(hours.count), top: top,
                            rain: water.total > 0 ? top * water.rain / water.total : 0)
            }
        }
        self.marks = marks
        topSlopes = Self.slopes(marks.map(\.x), marks.map(\.top))
        rainSlopes = Self.slopes(marks.map(\.x), marks.map(\.rain))
    }

    /// Slopes for a smooth curve through the hours that never passes above or below them (monotone cubic).
    static func slopes(_ x: [Double], _ y: [Double]) -> [Double] {
        guard x.count > 1 else { return x.map { _ in 0 } }
        let steep = (1..<x.count).map { (y[$0] - y[$0 - 1]) / (x[$0] - x[$0 - 1]) }
        return x.indices.map { i in
            guard i > 0, i < x.count - 1, steep[i - 1] * steep[i] > 0 else { return 0 }
            return 2 * steep[i - 1] * steep[i] / (steep[i - 1] + steep[i])
        }
    }

    var isDry: Bool { marks.allSatisfy { $0.top == 0 } }

    /// Heights at `x`, curved between the hours and level past the first and the last.
    func heights(at x: Double) -> (top: Double, rain: Double) {
        guard let first = marks.first, let last = marks.last else { return (0, 0) }
        guard x > first.x else { return (first.top, first.rain) }
        guard x < last.x, let j = marks.firstIndex(where: { $0.x >= x }) else { return (last.top, last.rain) }
        let a = marks[j - 1], b = marks[j], gap = b.x - a.x, t = (x - a.x) / gap, u = 1 - t
        func curve(_ from: Double, _ to: Double, _ slope: [Double]) -> Double {
            from * u * u * (1 + 2 * t) + to * t * t * (3 - 2 * t) + gap * (slope[j - 1] * u * u * t - slope[j] * t * t * u)
        }
        let top = curve(a.top, b.top, topSlopes)
        return (top, min(top, curve(a.rain, b.rain, rainSlopes)))
    }
}

/// Draws the wave. It stands still, so it costs nothing after the first draw.
struct PrecipDriftView: View {
    let drift: PrecipDrift
    static let rainTop = RGB(0x5AA9FF), rainFoot = RGB(0x1D55B8), snowTop = RGB(0xFFFFFF), snowFoot = RGB(0xA9C4EE)

    var body: some View {
        Canvas { context, size in
            guard drift.columns > 0, !drift.isDry else { return }
            let steps = max(24, Int(size.width / 3)), roof = size.height - 5
            func line(_ height: (Double) -> Double) -> [CGPoint] {
                (0...steps).map { k in
                    let share = Double(k) / Double(steps)
                    return CGPoint(x: size.width * share, y: size.height - height(share * Double(drift.columns)) * roof)
                }
            }
            func body(_ points: [CGPoint]) -> Path {
                Path { path in
                    path.addLines([CGPoint(x: 0, y: size.height)] + points + [CGPoint(x: size.width, y: size.height)])
                    path.closeSubpath()
                }
            }
            let top = line { drift.heights(at: $0).top }, rain = line { drift.heights(at: $0).rain }
            let peak = CGPoint(x: 0, y: top.map(\.y).min() ?? 0), foot = CGPoint(x: 0, y: size.height)
            // Snow: a bright crest, blue shade in its depth, and a few glints.
            var snow = context
            snow.clip(to: body(top))
            snow.fill(body(top), with: .linearGradient(Gradient(colors: [Self.snowTop.color, Self.snowFoot.color]), startPoint: peak, endPoint: foot))
            for i in 0..<Int(size.width / 5) {
                let x = (Double(i) * 0.618034).truncatingRemainder(dividingBy: 1) * size.width
                let y = (Double(i) * 0.754878).truncatingRemainder(dividingBy: 1) * size.height
                let r = i.isMultiple(of: 3) ? 1.1 : 0.7
                snow.fill(Path(ellipseIn: CGRect(x: x - r, y: y - r, width: 2 * r, height: 2 * r)),
                          with: .color(i.isMultiple(of: 2) ? .white : RGB(0x7FA3DC).color.opacity(0.55)))
            }
            // Rain: deep water with a bright surface.
            context.fill(body(rain), with: .linearGradient(Gradient(colors: [Self.rainTop.color, Self.rainFoot.color]),
                                                           startPoint: CGPoint(x: 0, y: rain.map(\.y).min() ?? 0), endPoint: foot))
            func edge(_ points: [CGPoint], _ color: Color, _ width: Double) {
                var path = Path()
                for (a, b) in zip(points, points.dropFirst()) where min(a.y, b.y) < size.height - 0.5 {
                    path.move(to: a)
                    path.addLine(to: b)
                }
                context.stroke(path, with: .color(color), style: StrokeStyle(lineWidth: width, lineCap: .round))
            }
            edge(rain, RGB(0xBFE0FF).color.opacity(0.9), 1.2)
        }
        .accessibilityHidden(true)
        .allowsHitTesting(false)
    }
}
