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
                                String(localized: "The ring shows how closely the forecast sources agree on the temperature. Tap it for details."),
                                UnverifiedInfoText.note]))
                }.frame(minHeight: 44)
                let stacked = desktop || dynamicTypeSize >= .xxLarge
                let layout = stacked ? AnyLayout(VStackLayout(spacing: 0)) : AnyLayout(HStackLayout(spacing: 2))
                layout {
                    ForEach(parts) { part in
                        partView(part, stacked: stacked)
                            .overlay(alignment: .bottom) {
                                if desktop, part.id != parts.last?.id { ForecastRule().padding(.leading, 35) }
                            }
                    }
                }
                if let fog = forecast.fog, parts.contains(where: { !self.fog($0).isEmpty }) {
                    Text(verbatim: FogText.issued(fog, timeZone: timeZone) + ". " + fog.credit)
                        .font(.inter(12, .regular, relativeTo: .caption))
                        .foregroundStyle(CedarSkyTheme.secondary)
                }
            }
            .padding(.bottom, 10)
            .popover(item: $selected) { part in
                if let detail = agreement(part) { AgreementPopup(detail: detail, units: units) }
            }
        }
    }

    @ViewBuilder private func partView(_ p: DayPart, stacked: Bool) -> some View {
        let detail = agreement(p)
        let content = partLabel(p, stacked: stacked)
            .frame(maxWidth: .infinity, minHeight: 50)
            .contentShape(Rectangle())
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: [spoken(p), detail.map { Agreement.spoken($0.percent) }]
                .compactMap { $0 }.joined(separator: " ")))
        if detail != nil {
            Button { selected = p } label: { content }
                .buttonStyle(.plain)
                .accessibilityHint(Text("Shows how closely the sources agree"))
        } else {
            content
        }
    }

    private func partLabel(_ p: DayPart, stacked: Bool) -> some View {
        let row = stacked && !dynamicTypeSize.isAccessibilitySize
        let layout = row ? AnyLayout(HStackLayout(spacing: 7)) : AnyLayout(VStackLayout(spacing: 3))
        return VStack(spacing: 3) {
            layout {
                ConditionIcon(condition: p.condition, night: p.isNight(at: forecast.place), size: 28, rate: p.peakRate)
                Text(verbatim: p.name).font(.inter(row ? 14 : 13, .medium, relativeTo: .subheadline))
                    .frame(maxWidth: row ? .infinity : nil, alignment: .leading)
                Text(verbatim: ValueText.shortTemperature(p.temp, in: units.temperature))
                    .font(.inter(16, .semibold, relativeTo: .body)).monospacedDigit()
                if stacked, let word = p.word {
                    Text(verbatim: word).font(.inter(13, .regular, relativeTo: .footnote))
                        .frame(maxWidth: .infinity, alignment: row ? .leading : .center)
                }
                if let detail = agreement(p) { AgreementBadge(percent: detail.percent) }
            }
            ForEach(fog(p)) { mention in
                Text(verbatim: FogText.sentence(mention)).font(.inter(12, .regular, relativeTo: .caption))
            }
        }
        .fixedSize(horizontal: false, vertical: true)
    }

    private func agreement(_ p: DayPart) -> Agreement.Detail? {
        guard let first = p.hours.first, let last = p.hours.last else { return nil }
        let style = Date.FormatStyle(timeZone: timeZone).hour()
        let range = String(localized: "\(first.time.formatted(style)) to \(last.time.addingTimeInterval(3600).formatted(style))",
                           comment: "Agreement popup: the hours a part of the day covers, start then end")
        return Agreement.detail(p.hours, title: "\(p.name), \(range)", sources: forecast.sources)
    }

    private func amountText(_ p: DayPart) -> String {
        guard let total = p.total else { return ValueText.missing }
        guard total >= 0.05 else { return String(localized: "Dry", comment: "Next 24 hours: no precipitation in this part") }
        if p.isSnow {
            switch units.rain {
            case .millimetres: return "≈" + max(Int(total.rounded()), 1).formatted() + "\u{00A0}cm"
            case .inches: return "≈" + (total / 2.54).formatted(.number.precision(.fractionLength(1))) + "\u{00A0}in"
            }
        }
        return ValueText.precipitation(total, in: units.rain)
    }

    private func spoken(_ p: DayPart) -> String {
        Self.spoken(p, temperature: units.temperature, amount: amountText(p), fog: fog(p))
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
