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
    @Environment(\.unitChoice) private var units

    static func sentence(_ forecast: PlaceForecast, now: Date, unit: RainUnit) -> String? {
        DaySummary.sentence(HourlyText.upcoming(forecast.hourlyStrip, now: now), unit: unit, timeZone: forecast.place.timeZone)
    }

    var body: some View {
        if let sentence = Self.sentence(forecast, now: now, unit: units.rain) {
            Text(verbatim: sentence)
                .font(.inter(18, .extraBold, relativeTo: .headline))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

struct NextDayCard: View {
    let forecast: PlaceForecast
    let now: Date

    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.colorSchemeContrast) private var contrast
    static func height(fog: Bool = false) -> CGFloat { CGFloat(DayPartLook.windowHeight(fog: fog)) }
    static let gap: CGFloat = 6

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
            let anyFog = parts.contains { !fog($0).isEmpty }
            Card(padding: EdgeInsets(top: 16, leading: 12, bottom: 14, trailing: 12), stretch: true) {
                VStack(alignment: .leading, spacing: 12) {
                    HStack(spacing: 8) {
                        Text("Next 24 hours").font(.inter(22, .extraBold, relativeTo: .headline))
                            .accessibilityAddTraits(.isHeader)
                        CardInfoButton(info: CardInfo(title: String(localized: "Next 24 hours"),
                            accessibilityLabel: String(localized: "About the next 24 hours"),
                            lines: [String(localized: "The next four parts of the day use local time. Tap a number beside a temperature to see how closely the models agree.",
                                           comment: "Timeline information and agreement buttons"),
                                    UnverifiedInfoText.note]))
                    }
                    .padding(.horizontal, 4)
                    VStack(spacing: 0) {
                        ForEach(Array(parts.enumerated()), id: \.element.id) { index, part in
                            HStack(spacing: 12) {
                                VStack(spacing: 0) {
                                    Rectangle().frame(width: 1).opacity(index == 0 ? 0 : 1)
                                    Circle().strokeBorder(lineWidth: 1.5).frame(width: 10, height: 10)
                                    Rectangle().frame(width: 1).opacity(index == parts.count - 1 ? 0 : 1)
                                }.accessibilityHidden(true)
                                listRow(part)
                            }.fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    if let fog = forecast.fog, anyFog {
                        Label {
                            Text(verbatim: FogText.issued(fog, timeZone: timeZone) + ". " + fog.credit)
                        } icon: {
                            Image(systemName: "cloud.fog.fill")
                        }
                        .font(.inter(11.5, .regular, relativeTo: .caption2))
                        .foregroundStyle(ForecastInk())
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.horizontal, 4)
                    }
                }
            }
        }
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

    private func listRow(_ p: DayPart) -> some View {
        let axis = dynamicTypeSize >= .xxLarge ? AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
                                              : AnyLayout(HStackLayout(spacing: 8))
        return axis {
            axis {
                ConditionIcon(condition: p.condition, night: p.isNight(at: forecast.place), size: 36, rate: p.peakRate)
                VStack(alignment: .leading, spacing: 1) {
                    Text(verbatim: p.name).font(.inter(17, .extraBold))
                    if let word = p.word { Text(verbatim: word).font(.inter(14, .medium)) }
                    Text(verbatim: [amountText(p), ValueText.percent(p.chance)].joined(separator: " · "))
                        .font(.inter(12, .medium, relativeTo: .caption))
                    ForEach(fog(p)) { m in
                        Text(verbatim: FogText.sentence(m)).font(.inter(14, .regular))
                    }
                }
                Spacer(minLength: 0)
                Text(verbatim: ValueText.shortTemperature(p.temp, in: units.temperature))
                    .font(.inter(21, .extraBold, relativeTo: .title3))
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: spoken(p)))
            if let detail = agreement(p) { AgreementButton(detail: detail) }
        }.padding(.vertical, 5)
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
