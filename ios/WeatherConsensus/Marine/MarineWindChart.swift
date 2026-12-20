import SwiftUI

/// Wind by hour, readable in one look (to-do #74): one column per forecast hour with, from the top, the direction
/// arrow (pointing the way the wind blows), the mean wind in knots, the plot (wind as a filled line, gusts dashed,
/// ECCC's strong wind and gale lines when the scale reaches them), rain bars, then local times.
/// The plot always reaches 25 kt, so a calm day looks calm next to the 20 kt strong wind line.
/// Columns thin out on narrow widths and at large text; nothing clips at the edge.
struct MarineWindChart: View {
    let hours: [MarineForecast.Hour]
    let zone: TimeZone
    var markers: [Marker] = []

    struct Marker: Hashable {
        let date: Date
        let label: String
        var colour: RGB = Palette.white
    }

    @Environment(\.dynamicTypeSize) private var typeSize
    @ScaledMetric(relativeTo: .caption) private var textRow: CGFloat = 16
    @ScaledMetric(relativeTo: .caption) private var gutter: CGFloat = 30

    @ScaledMetric(relativeTo: .caption) private var scaledPlot: CGFloat = 116
    @ScaledMetric(relativeTo: .caption) private var arrowRow: CGFloat = 18
    private let rainRow: CGFloat = 16
    /// Grows with the text so the axis numbers keep their spacing, within reason.
    private var plotHeight: CGFloat { min(max(scaledPlot, 116), 220) }

    var body: some View {
        let height = arrowRow + textRow + 4 + plotHeight + 6 + rainRow + 4 + textRow
        GeometryReader { g in
            let n = max(hours.count, 1)
            let column = max((g.size.width - gutter) / CGFloat(n), 1)
            let step = Self.step(column: column, minimum: typeSize.isAccessibilitySize ? 36 : 22)
            VStack(spacing: 0) {
                row(height: arrowRow, column: column, label: nil) { i, h in
                    if i % step == 0, let degrees = MarineWind.arrow(from: h.direction, kmh: h.wind) {
                        Image(systemName: "arrow.up")
                            .font(.system(size: (arrowRow * 0.72).rounded(), weight: .bold))
                            .foregroundStyle(Color(Palette.windTint))
                            .rotationEffect(.degrees(degrees))
                    }
                }
                row(height: textRow, column: column, label: String(localized: "kt", comment: "Chart row label: knots")) { i, h in
                    if i % step == 0, let k = MarineWind.knots(h.wind) {
                        Text(verbatim: "\(k)")
                            .font(.inter(12, .bold, relativeTo: .caption))
                            .foregroundStyle(Color(MarineStrength(knots: k) > .lightToModerate ? MarineStrength(knots: k).fill : Palette.white))
                            .lineLimit(1).minimumScaleFactor(0.6)
                    }
                }
                .padding(.bottom, 4)
                plot(width: g.size.width, column: column)
                    .frame(height: plotHeight)
                    .padding(.bottom, 6)
                row(height: rainRow, column: column, label: String(localized: "Rain", comment: "Chart row label")) { _, h in
                    if let mm = h.rain, mm >= 0.1 {
                        VStack(spacing: 0) {
                            Spacer(minLength: 0)
                            RoundedRectangle(cornerRadius: 2)
                                .fill(Color(Palette.rain))
                                .frame(width: min(column * 0.55, 9), height: max(3, rainRow * min(mm, 4) / 4))
                        }
                    }
                }
                .padding(.bottom, 4)
                timeAxis(width: g.size.width, column: column)
                    .frame(height: textRow)
            }
        }
        .frame(height: height)
        .accessibilityElement(children: .contain)
        .accessibilityLabel(Text("Wind by hour"))
        .accessibilityChildren {
            ForEach(hours) { h in Text(verbatim: spoken(h)) }
        }
    }

    // MARK: Rows

    private func row(height: CGFloat, column: CGFloat, label: String?,
                     @ViewBuilder cell: @escaping (Int, MarineForecast.Hour) -> some View) -> some View {
        HStack(spacing: 0) {
            Text(verbatim: label ?? "")
                .font(.inter(10, .semibold, relativeTo: .caption2))
                .foregroundStyle(Color(Palette.textSecondary))
                .lineLimit(1).minimumScaleFactor(0.6)
                .frame(width: gutter, alignment: .leading)
            ForEach(Array(hours.enumerated()), id: \.element.id) { i, h in
                // Color.clear keeps an empty cell's width, so every column lines up with the plot.
                ZStack { Color.clear; cell(i, h) }.frame(width: column, height: height)
            }
        }
        .frame(height: height, alignment: .leading)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func timeAxis(width: CGFloat, column: CGFloat) -> some View {
        let labelWidth: CGFloat = typeSize.isAccessibilitySize ? 64 : 44
        let every = Self.labelEvery(column: column, labelWidth: labelWidth)
        return ZStack(alignment: .topLeading) {
            ForEach(Array(hours.enumerated()), id: \.element.id) { i, h in
                if Self.localHour(h.time, zone) % every == 0 {
                    let x = min(max(gutter + column * (CGFloat(i) + 0.5), gutter + labelWidth / 2), width - labelWidth / 2)
                    Text(verbatim: MarineFormat.hour(h.time, zone))
                        .font(.inter(11, .semibold, relativeTo: .caption2))
                        .foregroundStyle(Color(Palette.textBody))
                        .lineLimit(1).minimumScaleFactor(0.7)
                        .frame(width: labelWidth)
                        .position(x: x, y: textRow / 2)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityHidden(true)
    }

    // MARK: Plot

    private func plot(width: CGFloat, column: CGFloat) -> some View {
        let top = Self.scaleTop(hours)
        let grid = Self.gridStep(top)
        let start = hours.first?.time ?? .now
        return Canvas { ctx, size in
            // Inset so the top and bottom numbers are not cut off.
            let inset: CGFloat = 8
            func y(_ knots: Double) -> CGFloat { inset + (size.height - 2 * inset) * (1 - CGFloat(knots / Double(top))) }
            func x(_ i: Int) -> CGFloat { gutter + column * (CGFloat(i) + 0.5) }
            let right = size.width

            // Grid and its numbers.
            for k in stride(from: 0, through: top, by: grid) {
                var line = Path()
                line.move(to: CGPoint(x: gutter, y: y(Double(k))))
                line.addLine(to: CGPoint(x: right, y: y(Double(k))))
                ctx.stroke(line, with: .color(.white.opacity(k == 0 ? 0.35 : 0.12)), lineWidth: 1)
                ctx.draw(Text(verbatim: "\(k)").font(.inter(10, .semibold, relativeTo: .caption2))
                            .foregroundColor(Color(Palette.textSecondary)),
                         at: CGPoint(x: gutter - 6, y: y(Double(k))), anchor: .trailing)
            }

            // Marker label boxes first, so the level names can keep clear of them.
            let markerBoxes: [(CGFloat, CGRect, GraphicsContext.ResolvedText, RGB)] = markers.enumerated().map { m, marker in
                let mx = Self.markerX(marker.date, start: start, column: column, gutter: gutter, right: right)
                let toLeft = markers.count > 1 && m == markers.count - 1
                let resolved = ctx.resolve(Text(verbatim: marker.label).font(.inter(10.5, .extraBold, relativeTo: .caption2))
                    .foregroundColor(Color(Palette.cardInner)))
                let textSize = resolved.measure(in: CGSize(width: 200, height: 60))
                let w = textSize.width + 10
                let boxX = toLeft ? mx - w - 2 : mx + 2
                let box = CGRect(x: max(gutter, min(boxX, right - w)), y: y(Double(top)) + 2, width: w, height: textSize.height + 4)
                return (mx, box, resolved, marker.colour)
            }

            // ECCC's levels that the scale reaches: a light band above each line and its name on a cedar green chip. The
            // name goes at the right if it can, else the first spot right to left that keeps clear of the marker
            // labels and lines (and, if possible, of the data points). Chips are drawn over the data lines below.
            var chips: [(CGRect, GraphicsContext.ResolvedText)] = []
            let points: [CGRect] = hours.indices.flatMap { i in
                [hours[i].wind, hours[i].gust].compactMap { $0 }.map {
                    CGRect(x: x(i) - 4, y: y($0 / MarineWind.kmhPerKnot) - 4, width: 8, height: 8)
                }
            }
            let markerBlocks = markerBoxes.flatMap { [$0.1.insetBy(dx: -3, dy: -2), CGRect(x: $0.0 - 3, y: 0, width: 6, height: 10_000)] }
            for level in MarineStrength.allCases where level > .lightToModerate && level.lowerKnots < top {
                let ly = y(Double(level.lowerKnots))
                let next = MarineStrength(rawValue: level.rawValue + 1).map { min($0.lowerKnots, top) } ?? top
                let band = CGRect(x: gutter, y: y(Double(next)), width: right - gutter, height: ly - y(Double(next)))
                ctx.fill(Path(band), with: .color(Color(level.fill).opacity(0.10)))
                var line = Path()
                line.move(to: CGPoint(x: gutter, y: ly))
                line.addLine(to: CGPoint(x: right, y: ly))
                ctx.stroke(line, with: .color(Color(level.fill).opacity(0.9)), style: StrokeStyle(lineWidth: 1.2, dash: [4, 3]))
                let name = ctx.resolve(Text(verbatim: level.name).font(.inter(10, .bold, relativeTo: .caption2))
                    .foregroundColor(Color(level.fill)))
                let nameSize = name.measure(in: CGSize(width: 200, height: 60))
                let size = CGSize(width: nameSize.width + 8, height: nameSize.height + 2)
                let candidates = stride(from: right - size.width - 2, through: gutter + 4, by: -6)
                    .map { CGRect(origin: CGPoint(x: $0, y: ly + 2), size: size) }
                let taken = markerBlocks + chips.map { $0.0.insetBy(dx: -2, dy: -2) }
                let clear = candidates.filter { c in !taken.contains { $0.intersects(c) } }
                if let chip = clear.first(where: { c in !points.contains { $0.intersects(c) } }) ?? clear.first {
                    chips.append((chip, name))
                }
            }

            // Wind: filled area and line, broken where a value is missing.
            for run in Self.runs(hours.map(\.wind)) {
                var area = Path()
                var line = Path()
                for (j, i) in run.enumerated() {
                    let p = CGPoint(x: x(i), y: y(hours[i].wind! / MarineWind.kmhPerKnot))
                    if j == 0 { line.move(to: p); area.move(to: CGPoint(x: p.x, y: y(0))); area.addLine(to: p) }
                    else { line.addLine(to: p); area.addLine(to: p) }
                }
                area.addLine(to: CGPoint(x: x(run.last!), y: y(0)))
                area.closeSubpath()
                ctx.fill(area, with: .linearGradient(Gradient(colors: [Color(Palette.windTint).opacity(0.38), Color(Palette.windTint).opacity(0.06)]),
                                                    startPoint: CGPoint(x: 0, y: 0), endPoint: CGPoint(x: 0, y: size.height)))
                if run.count == 1 {
                    ctx.fill(Path(ellipseIn: CGRect(x: x(run[0]) - 3, y: y(hours[run[0]].wind! / MarineWind.kmhPerKnot) - 3, width: 6, height: 6)),
                             with: .color(Color(Palette.windTint)))
                } else {
                    ctx.stroke(line, with: .color(Color(Palette.windTint)), style: StrokeStyle(lineWidth: 2.5, lineCap: .round, lineJoin: .round))
                }
            }

            // Gusts: dashed, with small dots.
            for run in Self.runs(hours.map(\.gust)) {
                var line = Path()
                for (j, i) in run.enumerated() {
                    let p = CGPoint(x: x(i), y: y(hours[i].gust! / MarineWind.kmhPerKnot))
                    if j == 0 { line.move(to: p) } else { line.addLine(to: p) }
                    if column >= 10 {
                        ctx.fill(Path(ellipseIn: CGRect(x: p.x - 2, y: p.y - 2, width: 4, height: 4)), with: .color(Color(Palette.warm)))
                    }
                }
                ctx.stroke(line, with: .color(Color(Palette.warm)), style: StrokeStyle(lineWidth: 1.8, lineCap: .round, dash: [5, 3]))
            }

            // Level names, over the data lines.
            for (chip, name) in chips {
                ctx.fill(Path(roundedRect: chip, cornerRadius: 4), with: .color(Color(Palette.card).opacity(0.9)))
                ctx.draw(name, at: CGPoint(x: chip.midX, y: chip.midY))
            }

            // Markers: now, launch and return. The last of two reads to the left of its line, the others to the right.
            for (mx, box, resolved, colour) in markerBoxes {
                var line = Path()
                line.move(to: CGPoint(x: mx, y: y(Double(top))))
                line.addLine(to: CGPoint(x: mx, y: y(0)))
                ctx.stroke(line, with: .color(Color(colour)), lineWidth: 1.5)
                ctx.fill(Path(roundedRect: box, cornerRadius: box.height / 2), with: .color(Color(colour)))
                ctx.draw(resolved, at: CGPoint(x: box.midX, y: box.midY))
            }
        }
        .accessibilityHidden(true)
    }

    // MARK: Helpers (tested)

    /// The plot's top in knots: at least 25, so the strong wind line shows; rounded up to a clean number.
    /// Where a time sits on the plot. Hours are drawn at their column's centre, so a time is half a column in from
    /// its hour's left edge; kept inside the plot.
    static func markerX(_ date: Date, start: Date, column: CGFloat, gutter: CGFloat, right: CGFloat) -> CGFloat {
        min(max(gutter + column * (CGFloat(date.timeIntervalSince(start) / 3600) + 0.5), gutter), right)
    }

    static func scaleTop(_ hours: [MarineForecast.Hour]) -> Int {
        let peak = hours.flatMap { [$0.wind, $0.gust] }.compactMap { MarineWind.knots($0) }.max() ?? 0
        let wanted = peak + 3
        if wanted <= 25 { return 25 }
        if wanted <= 50 { return Int((Double(wanted) / 5).rounded(.up)) * 5 }
        return Int((Double(wanted) / 10).rounded(.up)) * 10
    }

    static func gridStep(_ top: Int) -> Int { top <= 30 ? 5 : top <= 60 ? 10 : 20 }

    /// Show every column's arrow and number when wide enough, else every 2nd, 3rd ...
    static func step(column: CGFloat, minimum: CGFloat) -> Int { max(1, Int((minimum / column).rounded(.up))) }

    /// Label hours divisible by this (1, 2, 3, 4, 6, 12 or 24), the smallest that leaves room for each label.
    static func labelEvery(column: CGFloat, labelWidth: CGFloat) -> Int {
        [1, 2, 3, 4, 6, 12, 24].first { CGFloat($0) * column >= labelWidth + 6 } ?? 24
    }

    static func localHour(_ date: Date, _ zone: TimeZone) -> Int {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        return calendar.component(.hour, from: date)
    }

    /// Index runs of present values, so a missing hour breaks the line instead of bridging it.
    static func runs(_ values: [Double?]) -> [[Int]] {
        var out: [[Int]] = []
        var current: [Int] = []
        for (i, v) in values.enumerated() {
            if let v, (0...1000).contains(v) { current.append(i) } else if !current.isEmpty { out.append(current); current = [] }
        }
        if !current.isEmpty { out.append(current) }
        return out
    }

    private func spoken(_ h: MarineForecast.Hour) -> String {
        var parts = [MarineFormat.hour(h.time, zone)]
        if let k = MarineWind.knots(h.wind) {
            var wind = String(localized: "wind \(k) knots")
            if let d = h.direction, k > 0 { wind += " " + String(localized: "from the \(ValueText.spokenCompass(d))") }
            parts.append(wind)
            parts.append(MarineStrength(knots: k).name)
        }
        if let g = MarineWind.knots(h.gust) { parts.append(String(localized: "gusts \(g) knots")) }
        if let mm = h.rain, mm >= 0.1 {
            parts.append(String(localized: "rain \(mm.formatted(.number.precision(.fractionLength(1)))) millimetres"))
        }
        return parts.joined(separator: ", ")
    }
}

/// Key under the chart.
struct MarineChartKey: View {
    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 12) { items }
            VStack(alignment: .leading, spacing: 6) { items }
        }
        .font(.inter(11.5, .semibold, relativeTo: .caption))
        .foregroundStyle(Color(Palette.textBody))
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private var items: some View {
        HStack(spacing: 5) {
            Capsule().fill(Color(Palette.windTint)).frame(width: 16, height: 3)
            Text("Wind")
        }
        HStack(spacing: 5) {
            HStack(spacing: 2) {
                Capsule().fill(Color(Palette.warm)).frame(width: 6, height: 2.5)
                Capsule().fill(Color(Palette.warm)).frame(width: 6, height: 2.5)
            }
            Text("Gusts")
        }
        HStack(spacing: 5) {
            RoundedRectangle(cornerRadius: 1.5).fill(Color(Palette.rain)).frame(width: 6, height: 10)
            Text("Rain")
        }
        HStack(spacing: 5) {
            Image(systemName: "arrow.up").font(.system(size: 11, weight: .bold)).foregroundStyle(Color(Palette.windTint))
                .rotationEffect(.degrees(45))
            Text("Blows toward")
        }
    }
}
