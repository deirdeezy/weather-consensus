import SwiftUI

/// The chart has its own bounds, separate from the current reading, even at large type.
private struct SourceWaves: View {
    let layout: WaveLayout
    let low: Bool
    let drawn: Bool

    var body: some View {
        GeometryReader { proxy in
            let w = max(0, proxy.size.width - 22)
            let h = proxy.size.height
            let end = CGPoint(x: w + 8, y: h * layout.meeting)
            if low {
                Capsule()
                    .fill(.white.opacity(0.24))
                    .overlay(Capsule().strokeBorder(.white.opacity(0.36)))
                    .frame(width: 16, height: h * layout.bandHeight)
                    .position(end)
            }
            ForEach(Array(layout.sources.enumerated()), id: \.offset) { i, row in
                let color = Palette.source(row.id).color
                let curve = layout.curve(row)
                let y = h * curve.start.y
                let lift = (i.isMultiple(of: 2) ? -1.0 : 1.0) * h * (0.06 + 0.018 * Double(i % 4))
                Path { path in
                    path.move(to: CGPoint(x: 8, y: y))
                    path.addCurve(to: end, control1: CGPoint(x: 8 + w * 0.36, y: y + lift),
                                  control2: CGPoint(x: 8 + w * 0.53, y: end.y - lift))
                }
                .trim(from: 0, to: drawn ? 1 : 0)
                .stroke(color, style: StrokeStyle(lineWidth: WaveLayout.width(row.weight), lineCap: .round))
                .shadow(color: color, radius: 4)
                Circle().fill(.white).overlay(Circle().stroke(color, lineWidth: 1.5))
                    .frame(width: 5, height: 5).shadow(color: color, radius: 4).position(x: 8, y: y)
            }
            Circle().fill(.white).frame(width: 8, height: 8)
                .shadow(color: .white, radius: 5).shadow(color: .white, radius: 10)
                .position(end).opacity(drawn ? 1 : 0)
        }
        .accessibilityHidden(true)
    }
}

struct ForecastHigh: View {
    let day: PlaceForecast.Day
    let title: String
    let noStation: Bool
    var large = false
    var besideReading = false
    @Environment(\.unitChoice) private var units
    @Environment(\.forecastSky) private var sky
    @Environment(\.cedarTheme) private var theme
    @Environment(\.dynamicTypeSize) private var type
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var drawnDay: LocalDate?

    private var explanation: CardInfo {
        var lines = [String]()
        if WaveLayout(day) != nil {
            lines.append(day.certainty == nil
                ? String(localized: "Each line is one forecast source. Unscored highs use equal weights.")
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
        let stacked = type >= .xxLarge || (large && !besideReading)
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
        .accessibilityLabel(Text(verbatim: WaveText.spoken(besideReading ? String(localized: "Tomorrow’s high") : title, day: day, unit: units.temperature, noStation: noStation)))
    }

    @ViewBuilder private func plot(_ chart: WaveLayout) -> some View {
        Color.clear
            .frame(minWidth: 80, maxWidth: .infinity)
            .frame(height: large ? 166 : 106)
            .overlay {
                SourceWaves(layout: chart, low: (day.certainty ?? 100) < 50,
                            drawn: reduceMotion || drawnDay == day.date)
            }
            .background {
                // Leave richer light in the open strip where there is no overlaid text.
                SkyView(style: sky).illustration(theme ?? CedarSkyTheme(night: false), wave: true)
                    .opacity(0.58)
                    .mask {
                        LinearGradient(colors: [.clear, .black, .black, .clear], startPoint: .leading, endPoint: .trailing)
                            .mask(LinearGradient(colors: [.clear, .black, .black, .clear], startPoint: .top, endPoint: .bottom))
                    }
            }
    }

    var body: some View {
        let palette = theme ?? CedarSkyTheme(night: sky.time == .night)
        let chart = WaveLayout(day)
        VStack(alignment: .leading, spacing: 6) {
            if !besideReading { heading }
            ViewThatFits(in: .horizontal) {
                if type < .xxLarge {
                    HStack(spacing: 6) {
                        if let chart { plot(chart) }
                        VStack(spacing: 5) {
                            if besideReading { heading }
                            result
                        }
                    }
                }
                VStack(spacing: 6) {
                    if besideReading { heading }
                    if let chart { plot(chart) }
                    result
                }
            }
            .frame(maxWidth: .infinity)
            // Both fit candidates share one animation. Measuring or replacing a
            // candidate cannot restart the draw or write state during layout.
            .task(id: chart == nil ? nil : day.date) {
                guard chart != nil, drawnDay != day.date else { return }
                withAnimation(reduceMotion ? nil : .easeOut(duration: 0.72)) { drawnDay = day.date }
            }
            if let range = WaveText.range(day, unit: units.temperature) {
                Text(verbatim: range).font(.inter(15, .semibold, relativeTo: .subheadline))
                    .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity)
                    .accessibilityHidden(true)
            }
        }
        .padding(.horizontal, 14).padding(.vertical, 13)
        .foregroundStyle(palette.text(true).color)
        .environment(\.cedarTheme, CedarSkyTheme(night: true))
        .background {
            SkyView(style: sky).illustration(palette, wave: true)
                .overlay(palette.scrim(true).color.opacity(palette.opacity(true)))
                .mask {
                    let fade: CGFloat = besideReading ? 70 : 12
                    VStack(spacing: 0) {
                        LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom).frame(height: fade)
                        Color.black
                        LinearGradient(colors: [.black, .clear], startPoint: .top, endPoint: .bottom).frame(height: fade)
                    }
                }
                .padding(.vertical, besideReading ? -70 : -12)
                .mask {
                    HStack(spacing: 0) {
                        if besideReading {
                            LinearGradient(colors: [.clear, .black], startPoint: .leading, endPoint: .trailing)
                                .frame(width: 16)
                        }
                        Color.black
                    }
                }
                .padding(.leading, besideReading ? -16 : 0)
                .padding(.trailing, besideReading ? -16 : 0)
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
