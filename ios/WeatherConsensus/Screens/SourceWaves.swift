import SwiftUI

/// The chart has its own bounds, separate from the current reading, even at large type.
private struct SourceWaves: View {
    let layout: WaveLayout
    let drawn: Bool
    var mark: CGFloat = 28
    /// Beside the Certainty tile the lines feed the thinking mind: the logo is in the tile (owner, 23 Dec 2026).
    var mind = false

    var body: some View {
        GeometryReader { proxy in
            let w = max(0, proxy.size.width - 8 - mark / 2 - (mind ? 5 : 0))
            let h = proxy.size.height
            let end = CGPoint(x: w + 8, y: h * layout.meeting)
            let tip = CGPoint(x: mind ? end.x - mark / 2 : end.x, y: end.y) // lines stop at the globe's edge
            let lengths = mind ? layout.lengths(room: max(0, tip.x - 8)) : []
            let paths = layout.sources.enumerated().map { i, row in
                let y = h * layout.curve(row).start.y
                let lift = (i.isMultiple(of: 2) ? -1.0 : 1.0) * h * (0.06 + 0.018 * Double(i % 4))
                let x = mind ? tip.x - lengths[i] : 8
                return [CGPoint(x: x, y: y), CGPoint(x: x + (end.x - x) * 0.36, y: y + lift),
                        CGPoint(x: x + (end.x - x) * 0.53, y: end.y - lift), tip]
            }
            ZStack {
                ForEach(Array(layout.sources.enumerated()), id: \.offset) { i, row in
                    let color = Palette.source(row.id).color
                    let p = paths[i]
                    Path { path in
                        path.move(to: p[0])
                        path.addCurve(to: p[3], control1: p[1], control2: p[2])
                    }
                    .trim(from: 0, to: drawn ? 1 : 0)
                    .stroke(LinearGradient(colors: [color, color.opacity(0.9), .white],
                                           startPoint: .leading, endPoint: .trailing),
                            style: StrokeStyle(lineWidth: WaveLayout.width(row.weight) * 0.72, lineCap: .round))
                    .shadow(color: color, radius: 4)
                    Circle().fill(.white).overlay(Circle().stroke(color, lineWidth: 1.5))
                        .frame(width: 5, height: 5).shadow(color: color, radius: 4).position(p[0])
                }
            }
            // One flat picture: as separate layers, all 18 glows can be blurred again for every frame of the dots above them.
            .padding(ThinkingMind.bleed).drawingGroup().padding(-ThinkingMind.bleed)
            Group {
                if mind {
                    ThinkingMind(waves: zip(layout.sources, paths).map {
                        .init(points: $1, color: Palette.source($0.id), weight: $0.weight)
                    }, center: end, radius: mark / 2)
                } else {
                    BrandCircles().frame(width: mark, height: mark).shadow(color: .white.opacity(0.6), radius: 6)
                        .position(end)
                }
            }
            .opacity(drawn ? 1 : 0)
        }
        .accessibilityHidden(true)
    }
}

struct ForecastHigh: View {
    let day: PlaceForecast.Day
    let title: String
    let noStation: Bool
    var large = false
    var strip = false
    @State private var showsDetails = false
    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var type
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var drawnDay: LocalDate?

    private var explanation: CardInfo {
        var lines = [String]()
        if WaveLayout(day) != nil {
            lines.append(day.certainty == nil
                ? String(localized: "Each line is one forecast source. Until a source has a track record here, every line counts the same.")
                : String(localized: "Each line is one forecast source, placed at its high after we correct its usual error. Thicker lines carry more weight."))
        }
        if day.certainty != nil {
            lines.append(units.temperature == .celsius
                ? String(localized: "The ring is our track record: the chance the high lands within 2° of our number.")
                : String(localized: "The ring is our track record: the chance the high lands within 3.6°F of our number."))
        } else {
            lines.append(CertaintyText.ringLabel(day, noStation: noStation))
        }
        return CardInfo(title: title, accessibilityLabel: title, lines: lines)
    }

    private var heading: some View {
        HStack(spacing: 7) {
            Text(verbatim: title).font(.inter(large ? 23 : 20, .extraBold, relativeTo: .title2))
                .accessibilityHidden(true)
            CardInfoButton(info: explanation)
        }
    }

    private var result: some View {
        let stacked = type >= .xxLarge || large
        let axis = stacked ? AnyLayout(VStackLayout(spacing: 5)) : AnyLayout(HStackLayout(spacing: 10))
        return axis {
            Text(verbatim: ValueText.shortTemperature(day.high, in: units.temperature))
                .font(.inter(large ? 54 : 42, .extraBold, relativeTo: .largeTitle))
                .fixedSize(horizontal: true, vertical: false)
            VStack(spacing: 3) {
                BigCertaintyRing(day: day, size: large ? 72 : 59, fontSize: large ? 18 : 15,
                                 noStation: noStation || day.certainty == nil)
                Text("Certainty").font(.inter(13, .bold, relativeTo: .caption))
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: WaveText.spoken(title, day: day, unit: units.temperature, noStation: noStation)))
    }

    @ViewBuilder private func plot(_ chart: WaveLayout) -> some View {
        Color.clear
            .frame(minWidth: 80, maxWidth: .infinity)
            .frame(height: large ? 166 : strip ? 70 : 106)
            .overlay {
                SourceWaves(layout: chart,
                            drawn: reduceMotion || drawnDay == day.date, mark: strip ? (large ? 80 : 52) : large ? 44 : 28, mind: strip)
            }
    }

    var body: some View {
        let chart = WaveLayout(day)
        Group {
            if strip {
                weatherStrip(chart)
            } else {
                VStack(alignment: .leading, spacing: 6) {
                    heading
                    ViewThatFits(in: .horizontal) {
                        if type < .xxLarge {
                            HStack(spacing: 6) {
                                if let chart { plot(chart) }
                                result
                            }
                        }
                        VStack(spacing: 6) {
                            if let chart { plot(chart) }
                            result
                        }
                    }
                    .frame(maxWidth: .infinity)
                    range
                }
                .padding(.horizontal, 14).padding(.vertical, 13)
            }
        }
        .task(id: chart == nil ? nil : day.date) {
            guard chart != nil, drawnDay != day.date else { return }
            withAnimation(reduceMotion ? nil : .easeOut(duration: 0.72)) { drawnDay = day.date }
        }
    }

    private var stripResult: some View {
        VStack(alignment: .leading, spacing: 6) {
            // Certainty only (owner, 22 Dec): tomorrow's numbers lead the 14-day forecast.
            HStack(spacing: 8) {
                BigCertaintyRing(day: day, size: large ? 58 : 48, fontSize: large ? 16 : 14,
                                 noStation: noStation || day.certainty == nil)
                Text("Certainty").font(.inter(large ? 18 : 15, .bold, relativeTo: .headline))
                    .foregroundStyle(.white)
            }
            HStack(spacing: large ? 7 : 5) {
                BrandCircles().frame(width: large ? 22 : 18, height: large ? 22 : 18).accessibilityHidden(true)
                Text("Adaptive consensus").font(.inter(large ? 13 : 11, .medium, relativeTo: .caption))
                Image(systemName: "info.circle").font(.footnote)
            }
            .foregroundStyle(.white)
        }
    }

    private func weatherStrip(_ chart: WaveLayout?) -> some View {
        let layout = type >= .xxLarge ? AnyLayout(VStackLayout(spacing: 4)) : AnyLayout(HStackLayout(spacing: 12))
        return layout {
            if let chart {
                // The logo's centre lines up with the Certainty block's centre.
                plot(chart).alignmentGuide(VerticalAlignment.center) { $0.height * chart.meeting }
            }
            Button { showsDetails = true } label: {
                // Bright cloud passes behind this corner: a glass tile keeps it readable, as on the website.
                stripResult.fixedSize().padding(.horizontal, large ? 16 : 12).padding(.vertical, large ? 12 : 10)
                    .readingsGlassPanel().contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(Text(verbatim: WaveText.spoken(title, day: day, unit: units.temperature, noStation: noStation)))
            .accessibilityHint(Text("Shows tomorrow’s high and how the sources contribute."))
            .sheet(isPresented: $showsDetails) {
                InfoSheet {
                    Text(verbatim: title).font(.inter(22, .bold, relativeTo: .title2))
                        .accessibilityAddTraits(.isHeader)
                    result.frame(maxWidth: .infinity)
                    range
                    ForEach(explanation.lines, id: \.self) { line in
                        Text(verbatim: line).font(.inter(16, .regular))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
        .frame(maxWidth: .infinity)
    }

    @ViewBuilder private var range: some View {
        if let range = WaveText.range(day, unit: units.temperature) {
            Text(verbatim: range).font(.inter(15, .semibold, relativeTo: .subheadline))
                .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity)
        }
    }
}

struct SourceWeights: View {
    let day: PlaceForecast.Day
    let names: SourceNames
    var collapsible = false
    @State private var all = false
    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var type

    var body: some View {
        if !day.weights.isEmpty {
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: 6) {
                    Text("Source weights").font(.inter(21, .extraBold, relativeTo: .title2))
                    CardInfoButton(info: CardInfo(title: String(localized: "Source weights"),
                        accessibilityLabel: String(localized: "About source weights"),
                        lines: [String(localized: "The bars show each source’s share of the forecast high.",
                                       comment: "Source weight information")]))
                }.padding(.bottom, 8)
                ForEach(Array(day.weights.prefix(all || !collapsible ? day.weights.count : 5)), id: \.id) { item in
                    let value = day.highBySource?.first { $0.id == item.id }
                    let axis = type >= .xxLarge ? AnyLayout(VStackLayout(alignment: .leading, spacing: 5))
                                               : AnyLayout(HStackLayout(spacing: 10))
                    axis {
                        HStack {
                            Text(verbatim: names.name(for: item.id)).fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 3)
                            if let value {
                                Text(verbatim: ValueText.shortTemperature(value.high, in: units.temperature)).bold()
                            }
                        }.frame(maxWidth: .infinity)
                        HStack(spacing: 8) {
                            GeometryReader { bounds in
                                Capsule().fill(.primary.opacity(0.12))
                                Capsule().fill(Palette.source(item.id).color)
                                    .frame(width: bounds.size.width * min(1, max(0, item.weight)))
                            }.frame(height: 10).accessibilityHidden(true)
                            Text(verbatim: ValueText.share(item.weight)).bold().frame(minWidth: 42, alignment: .trailing)
                        }.frame(maxWidth: .infinity)
                    }
                    .font(.inter(15, .semibold)).monospacedDigit()
                    .padding(.vertical, 8)
                    .accessibilityElement(children: .combine)
                    Divider()
                }
                if collapsible && day.weights.count > 5 {
                    Button { all.toggle() } label: {
                        HStack {
                            if all { Text("Show less") }
                            else { Text("Show all \(day.weights.count) sources", comment: "Expand the full source list") }
                            Spacer()
                            Image(systemName: all ? "chevron.up" : "chevron.down")
                        }.font(.inter(17, .bold)).frame(minHeight: 44).contentShape(Rectangle())
                    }.buttonStyle(.plain)
                }
            }
        }
    }
}
