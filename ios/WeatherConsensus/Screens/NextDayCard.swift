import SwiftUI

/// The summary sentence on its own small card.
struct DaySummaryCard: View {
    let forecast: PlaceForecast
    let now: Date
    @Environment(\.unitChoice) private var units

    var body: some View {
        if DaySummaryLine.sentence(forecast, now: now, unit: units.rain) != nil {
            Card(padding: EdgeInsets(top: 0, leading: 0, bottom: 0, trailing: 0)) {
                DaySummaryLine(forecast: forecast, now: now)
            }
        }
    }
}

struct DaySummaryLine: View {
    let forecast: PlaceForecast
    let now: Date
    /// On the open sky: no wider than its words, so `skyShade` can sit behind them.
    var onSky = false
    @Environment(\.unitChoice) private var units

    static func sentence(_ forecast: PlaceForecast, now: Date, unit: RainUnit) -> String? {
        DaySummary.sentence(HourlyText.upcoming(forecast.hourlyStrip, now: now), unit: unit, timeZone: forecast.place.timeZone)
    }

    var body: some View {
        if let sentence = Self.sentence(forecast, now: now, unit: units.rain) {
            Text(verbatim: sentence)
                .font(.inter(17, .medium, relativeTo: .headline))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: onSky ? nil : .infinity, alignment: .leading)
        }
    }
}

struct NextDayCard: View {
    let forecast: PlaceForecast
    let now: Date
    var desktop = false
    @State private var selected: DayPart?

    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    private var timeZone: TimeZone { forecast.place.timeZone }

    private var parts: [DayPart] {
        DayPart.split(HourlyText.upcoming(forecast.hourlyStrip, now: now), timeZone: timeZone)
    }

    /// Environment Canada's fog or mist sentences that cover this part of the day (its local date and slot).
    private func fog(_ p: DayPart) -> [FogForecast.Mention] {
        guard let fog = forecast.fog, let first = p.hours.first else { return [] }
        return fog.mentions(date: LocalDate.of(first.time, in: timeZone), slot: p.slot, now: now)
    }

    private var stacked: Bool { dynamicTypeSize >= .xxLarge }

    var body: some View {
        let parts = self.parts
        if !parts.isEmpty {
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: 8) {
                    Text("Next 24 hours").font(.inter(desktop ? 19 : 17, .bold, relativeTo: .headline))
                        .accessibilityAddTraits(.isHeader)
                    CardInfoButton(info: CardInfo(title: String(localized: "Next 24 hours"),
                        accessibilityLabel: String(localized: "About the next 24 hours"),
                        lines: [String(localized: "The next four parts of the day use local time."),
                                String(localized: "The wave shows when it falls and how hard, hour by hour. Blue is rain, white is snow.",
                                       comment: "Next 24 hours info: what the wave under the columns means"),
                                String(localized: "The ring shows how closely the forecast sources agree on the temperature. Tap it for details."),
                                UnverifiedInfoText.note]))
                }.frame(minHeight: 44)
                panel(parts)
                fogLines(parts)
            }
            .padding(.bottom, 14)
        }
    }

    /// Four columns over one wave (owner, 23 Dec 2026). At the largest text sizes: four rows and no wave.
    private func panel(_ parts: [DayPart]) -> some View {
        let shape = RoundedRectangle(cornerRadius: 18, style: .continuous)
        let waters = parts.map { $0.hours.map(PrecipDrift.water) }
        let layout = stacked ? AnyLayout(VStackLayout(spacing: 0)) : AnyLayout(HStackLayout(spacing: 0))
        let drift = PrecipDrift(waters)
        let rings = parts.contains { agreement($0) != nil }
        return layout {
            ForEach(Array(parts.enumerated()), id: \.element.id) { i, part in
                column(part, water: waters[i].reduce(PrecipDrift.Water(), +), wave: !drift.isDry, rings: rings)
                    .background { Self.light(part.slot) }
                    .overlay(alignment: stacked ? .top : .leading) { if i > 0 { ForecastRule(vertical: !stacked) } }
            }
        }
        .overlay(alignment: .bottom) {
            if !stacked { PrecipDriftView(drift: drift).frame(height: Self.waveHeight).padding(.bottom, rings ? ringHeight : 0) }
        }
        .clipShape(shape)
        .overlay(shape.strokeBorder(CedarSkyTheme.hairline))
    }

    static let waveHeight: CGFloat = 66
    @ScaledMetric(relativeTo: .caption2) private var ringHeight: CGFloat = 46

    /// A hint of the light at that time of day behind its column.
    private static func light(_ slot: Int) -> some View {
        let (top, foot): (UInt32, UInt32) = switch slot {
        case 0: (0x060F27, 0x0A1836)
        case 1: (0x16315F, 0x112A55)
        case 2: (0x1A3C74, 0x143162)
        default: (0x122449, 0x0C1B3D)
        }
        return LinearGradient(colors: [RGB(top).color, RGB(foot).color], startPoint: .top, endPoint: .bottom)
    }

    @ViewBuilder private func column(_ p: DayPart, water: PrecipDrift.Water, wave: Bool, rings: Bool) -> some View {
        let detail = agreement(p)
        let content = facts(p, water: water, wave: wave, rings: rings, detail: detail)
            .frame(maxWidth: .infinity)
            .contentShape(Rectangle())
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: [spoken(p, water), detail.map { Agreement.spoken($0.percent) }]
                .compactMap { $0 }.joined(separator: " ")))
        if detail != nil {
            Button { selected = p } label: { content }
                .buttonStyle(.plain)
                .accessibilityHint(Text("Shows how closely the sources agree"))
        } else {
            content
        }
    }

    @ViewBuilder private func facts(_ p: DayPart, water: PrecipDrift.Water, wave: Bool, rings: Bool, detail: Agreement.Detail?) -> some View {
        let icon = ConditionIcon(condition: p.condition, night: p.isNight(at: forecast.place), size: 36,
                                 cloudPct: p.peakCloudPct, rate: p.peakRate)
        let name = Text(verbatim: p.name).font(.inter(13.5, .semibold, relativeTo: .subheadline))
        let temp = Text(verbatim: ValueText.shortTemperature(p.temp, in: units.temperature))
            .font(.inter(24, .bold, relativeTo: .title2)).monospacedDigit()
        if stacked {
            VStack(spacing: 6) {
                name
                icon
                temp
                chance(p)
                amounts(p, water)
                if let detail { ring(detail, p) }
            }
            .padding(.vertical, 14)
        } else {
            VStack(spacing: 0) {
                name.lineLimit(1).minimumScaleFactor(0.8).padding(.horizontal, 3)
                icon.frame(height: 42).padding(.top, 5)
                temp.padding(.top, 2)
                Text(verbatim: feels(p)).font(.inter(12, .regular, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary).lineLimit(1).minimumScaleFactor(0.8)
                chance(p).frame(minHeight: 17).padding(.top, 7)
                amounts(p, water).frame(minHeight: 38, alignment: .bottom).padding(.top, 3)
                Color.clear.frame(height: wave ? Self.waveHeight + 5 : 10)
                if rings {
                    ZStack {
                        Rectangle().fill(CedarSkyTheme.navyDeep.color.opacity(0.72))
                        if let detail { ring(detail, p) }
                    }
                    .frame(height: ringHeight)
                }
            }
            .padding(.top, 12)
        }
    }

    /// The pop-up points at the ring, which leaves it the most room.
    private func ring(_ detail: Agreement.Detail, _ p: DayPart) -> some View {
        AgreementBadge(percent: detail.percent)
            .popover(isPresented: Binding(get: { selected?.id == p.id }, set: { if !$0 { selected = nil } })) {
                AgreementPopup(detail: detail, units: units)
            }
    }

    private func feels(_ p: DayPart) -> String {
        let values = p.hours.compactMap(\.feelsLike)
        guard !values.isEmpty else { return " " }
        let mean = values.reduce(0, +) / Double(values.count)
        return String(localized: "Feels \(ValueText.shortTemperature(mean, in: units.temperature))",
                      comment: "Next 24 hours column: feels-like temperature, short")
    }

    /// The chance, from 10% up. A lower one leaves the space empty: the amount already says Dry.
    @ViewBuilder private func chance(_ p: DayPart) -> some View {
        if let value = p.chance, value >= 10 {
            HStack(spacing: 4) {
                Image(systemName: "cloud.rain.fill").font(.system(size: 10.5))
                Text(verbatim: ValueText.percent(value)).font(.inter(12.5, .medium, relativeTo: .caption)).monospacedDigit()
            }
        } else if !stacked {
            Color.clear.frame(width: 1, height: 1)
        }
    }

    private func amounts(_ p: DayPart, _ water: PrecipDrift.Water) -> some View {
        VStack(spacing: 2) {
            if let lines = NextDayAmounts(p, water, unit: units.rain) {
                if let snow = lines.snow { amount("snowflake", snow, .white) }
                if let rain = lines.rain { amount("drop.fill", rain, RGB(0x8CC4FF).color) }
            } else {
                Text(verbatim: p.total == nil ? ValueText.missing : NextDayAmounts.dry)
                    .font(.inter(13, .medium, relativeTo: .footnote)).foregroundStyle(CedarSkyTheme.secondary)
            }
        }
    }

    private func amount(_ symbol: String, _ text: String, _ color: Color) -> some View {
        HStack(spacing: 3) {
            Image(systemName: symbol).font(.system(size: 10.5, weight: .bold))
            Text(verbatim: text).font(.inter(13.5, .bold, relativeTo: .footnote)).monospacedDigit().lineLimit(1).minimumScaleFactor(0.75)
        }
        .foregroundStyle(color)
    }

    @ViewBuilder private func fogLines(_ parts: [DayPart]) -> some View {
        if let fog = forecast.fog, parts.contains(where: { !self.fog($0).isEmpty }) {
            VStack(alignment: .leading, spacing: 3) {
                ForEach(parts) { part in
                    ForEach(self.fog(part)) { mention in
                        Text(verbatim: "\(part.name): \(FogText.sentence(mention))").foregroundStyle(ForecastInk())
                    }
                }
                Text(verbatim: FogText.issued(fog, timeZone: timeZone) + ". " + fog.credit)
            }
            .font(.inter(12, .regular, relativeTo: .caption))
            .foregroundStyle(CedarSkyTheme.secondary)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.top, 10)
        }
    }

    private func agreement(_ p: DayPart) -> Agreement.Detail? {
        guard let first = p.hours.first, let last = p.hours.last else { return nil }
        let style = Date.FormatStyle(timeZone: timeZone).hour()
        let range = String(localized: "\(first.time.formatted(style)) to \(last.time.addingTimeInterval(3600).formatted(style))",
                           comment: "Agreement popup: the hours a part of the day covers, start then end")
        return Agreement.detail(p.hours, title: "\(p.name), \(range)", sources: forecast.sources)
    }

    private func spoken(_ p: DayPart, _ water: PrecipDrift.Water) -> String {
        let lines = NextDayAmounts(p, water, unit: units.rain)
        return Self.spoken(p, temperature: units.temperature,
                           amount: lines?.spoken ?? (p.total == nil ? ValueText.missing : NextDayAmounts.dry), fog: fog(p))
    }

    /// The tile's VoiceOver label: part, condition word (to-do #98), temperature, amount, chance, then any fog.
    static func spoken(_ p: DayPart, temperature: TemperatureUnit, amount: String, fog: [FogForecast.Mention]) -> String {
        let temp = ValueText.shortTemperature(p.temp, in: temperature)
        let text = p.word.map {
            String(localized: "\(p.name), \($0): \(temp), \(amount), chance \(ValueText.percent(p.chance)).",
                   comment: "VoiceOver, Next 24 hours: part of the day, condition word, temperature, amount, chance")
        } ?? String(localized: "\(p.name): \(temp), \(amount), chance \(ValueText.percent(p.chance)).",
                    comment: "VoiceOver, Next 24 hours: part of the day, temperature, amount, chance")
        return fog.isEmpty ? text : text + " " + FogText.spoken(fog)
    }
}

/// A part's snow and rain in words. Nil when dry or unknown. Whole numbers, and nothing under 1 cm or 1 mm beside more.
nonisolated struct NextDayAmounts: Equatable {
    static let dry = String(localized: "Dry", comment: "Next 24 hours: no precipitation in this part")
    let snow, rain: String?

    init?(_ part: DayPart, _ water: PrecipDrift.Water, unit: RainUnit) {
        guard let total = part.total, total >= PrecipDrift.trace, water.total > 0 else { return nil }
        let least = water.total >= 1 ? 1 : PrecipDrift.trace
        snow = water.snow >= least ? DayRowText.snowDepth(waterMM: water.snow, unit: unit) : nil
        rain = water.rain < least ? nil : unit == .inches ? ValueText.precipitation(water.rain, in: unit)
            : water.rain < 1 ? "<1\u{00A0}mm" : Int(water.rain.rounded()).formatted() + "\u{00A0}mm"
    }

    var spoken: String {
        [snow.map { String(localized: "\($0) of snow", comment: "VoiceOver, Next 24 hours: snow depth in this part") },
         rain.map { String(localized: "\($0) of rain", comment: "VoiceOver, Next 24 hours: rain in this part") }]
            .compactMap { $0 }.joined(separator: ", ")
    }
}

#if DEBUG
#Preview("Summary and next 24 hours") {
    let model = ForecastScreenModel.previewFixture(beta: true)
    ScrollView {
        VStack(spacing: 14) {
            DaySummaryCard(forecast: model.forecast!, now: PreviewClock.beta)
            NextDayCard(forecast: model.forecast!, now: PreviewClock.beta)
            HourlyCard(forecast: model.forecast!, now: PreviewClock.beta)
        }
        .padding(16)
    }
    .background { SkyView(style: SkyStyle(time: .night, weather: .cloudy)) }
}
#endif
