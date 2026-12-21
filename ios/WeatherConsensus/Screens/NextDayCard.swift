import SwiftUI

// The next 24 hours at a glance (owner, 28 Nov 2026):
// - DaySummaryCard: one plain sentence for the next 12 hours, written on the phone from the hour-by-hour data.
// - NextDayCard: the next four parts of the day (night, morning, afternoon, evening) as small windows of sky:
//   the temperature at its own height with a dotted line threading through all four, and rain or snow filling
//   each window from the bottom like rising water, with the amount and chance on it.
// Both are a beta built from the beta hour-by-hour data: no accuracy claim, no promise of when it changes.

// `DayPart`, `DaySummary`, `DayPartLook`, `WaterFill`, `PrecipLook` and `PrecipMarks` live in
// `ForecastShared/Screens/DayParts.swift` so the app and widgets share them.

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

/// The plain sentence in its own darker inset tile inside the Now card (owner, 5 Dec 2026, to-do #92). The Beta
/// mark is the card header's.
struct DaySummaryLine: View {
    let forecast: PlaceForecast
    let now: Date
    @Environment(\.unitChoice) private var units

    static func sentence(_ forecast: PlaceForecast, now: Date, unit: RainUnit) -> String? {
        DaySummary.sentence(HourlyText.upcoming(forecast.hourlyStrip, now: now), unit: unit, timeZone: forecast.place.timeZone)
    }

    var body: some View {
        if let sentence = Self.sentence(forecast, now: now, unit: units.rain) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Image(systemName: "text.bubble.fill").foregroundStyle(Color(Palette.link))
                    .accessibilityHidden(true)
                Text(verbatim: sentence)
                    .font(.inter(15, .semibold, relativeTo: .body))
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Color.black.opacity(0.3)))
        }
    }
}

/// The next four parts of the day as windows of sky.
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
                        Text("Next 24 hours").font(.inter(18, .extraBold, relativeTo: .headline))
                            .accessibilityAddTraits(.isHeader)
                        CardInfoButton(info: CardInfo(
                            title: String(localized: "Next 24 hours"),
                            accessibilityLabel: String(localized: "About Next 24 hours", comment: "VoiceOver label for the info button beside Next 24 hours"),
                            lines: [UnverifiedInfoText.note]
                        ))
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, 4)
                    if dynamicTypeSize.isAccessibilitySize {
                        VStack(spacing: 8) { ForEach(parts) { listRow($0) } }
                    } else {
                        windows(parts, fog: anyFog).frame(minHeight: Self.height(fog: anyFog), maxHeight: .infinity)
                        agreementRow(parts)
                    }
                    if let fog = forecast.fog, anyFog {
                        Label {
                            Text(verbatim: FogText.issued(fog, timeZone: timeZone) + ". " + fog.credit)
                        } icon: {
                            Image(systemName: "cloud.fog.fill")
                        }
                        .font(.inter(11.5, .regular, relativeTo: .caption2))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.horizontal, 4)
                    }
                }
            }
        }
    }

    private func windows(_ parts: [DayPart], fog anyFog: Bool) -> some View {
        GeometryReader { g in
            let n = CGFloat(parts.count)
            let w = (g.size.width - Self.gap * (n - 1)) / n
            // Temperature height: 76 to 95 pt from the top (plus wordBand, and fogBand when any part has fog),
            // warmer higher, clear of the tallest water (to-do #69, #82).
            let pts = DayPartLook.tempPoints(for: parts, rowWidth: g.size.width, gap: Self.gap,
                                             top: DayPartLook.tempTop(fog: anyFog),
                                             bottom: DayPartLook.tempBottom(fog: anyFog))
            ZStack(alignment: .topLeading) {
                HStack(spacing: Self.gap) {
                    ForEach(parts) { window($0, fog: anyFog).frame(width: w) }
                }
                DayPartLook.tempCurvePath(through: pts)
                    .stroke(Color.white.opacity(0.85), style: StrokeStyle(lineWidth: 2, lineCap: .round, dash: [2, 4]))
                    .shadow(color: .black.opacity(0.25), radius: 2)
                    .accessibilityHidden(true)
                // Temperatures on top of the line, on a solid backing, so the line runs behind them.
                ForEach(Array(parts.enumerated()), id: \.element.id) { i, p in
                    Text(verbatim: ValueText.shortTemperature(p.temp, in: units.temperature))
                        .font(.inter(17, .extraBold, relativeTo: .headline))
                        .padding(.horizontal, 8).padding(.vertical, 2)
                        .background(Capsule().fill(DayPartLook.pill.color))
                        .overlay(Capsule().strokeBorder(Color.white.opacity(DayPartLook.tempBorderAlpha(p.slot))))
                        .position(pts[i])
                        .accessibilityHidden(true)
                }
            }
        }
    }

    /// Model agreement of each part (to-do #93), counted from the hourly values the part is made of: a small badge under
    /// each window, with one caption above the row. No badge for a part with fewer than 3 models or an older file.
    @ViewBuilder private func agreementRow(_ parts: [DayPart]) -> some View {
        let details = parts.map(agreement)
        if details.contains(where: { $0 != nil }) {
            VStack(alignment: .leading, spacing: 0) {
                Text("Consensus strength", comment: "Caption over the row of Consensus strength badges under the Next 24 hours windows")
                    .font(.inter(11.5, .semibold, relativeTo: .caption2))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .padding(.horizontal, 4)
                HStack(spacing: Self.gap) {
                    ForEach(Array(parts.enumerated()), id: \.element.id) { i, _ in
                        HStack {
                            if let detail = details[i] { AgreementButton(detail: detail) }
                        }
                        .frame(maxWidth: .infinity, minHeight: 26)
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

    private func sky(_ slot: Int) -> [Color] {
        let s = DayPartLook.sky(slot)
        return [s.top.color, s.bottom.color]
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

    private func window(_ p: DayPart, fog anyFog: Bool) -> some View {
        let total = p.total ?? 0
        let wet = total >= 0.05
        let water = CGFloat(DayPartLook.waterHeight(total))
        let snow = p.isSnow
        return ZStack(alignment: .top) {
            LinearGradient(colors: sky(p.slot), startPoint: .top, endPoint: .bottom)
            if wet {
                PrecipMarks(slot: p.slot, total: total, snow: snow, strong: contrast == .increased, fog: anyFog)
                    .accessibilityHidden(true)
            }
            if wet {
                WaterFill(slot: p.slot, snow: snow, plain: contrast == .increased)
                    .frame(height: water + DayPartLook.surfaceInset(snow: snow))
                    .frame(maxHeight: .infinity, alignment: .bottom)
                    .accessibilityHidden(true)
            }
            VStack(spacing: 4) {
                Text(verbatim: p.name).font(.inter(12, .bold, relativeTo: .caption))
                    .foregroundStyle(.white.opacity(0.9)).lineLimit(1).minimumScaleFactor(0.8)
                ConditionIcon(condition: p.condition, night: p.isNight(at: forecast.place), size: 32,
                              cloudPct: p.peakCloudPct, rate: p.peakRate)
                // The word for the icon's condition, in its own two-line band so every window keeps one height.
                Text(verbatim: p.word ?? "")
                    .font(.inter(10.5, .semibold, relativeTo: .caption2))
                    .foregroundStyle(Color(Palette.textBody))
                    .multilineTextAlignment(.center)
                    .lineLimit(2).minimumScaleFactor(0.75)
                    .padding(.horizontal, 5).padding(.vertical, 1)
                    .background(RoundedRectangle(cornerRadius: 6).fill(Color.black.opacity(DayPartLook.wordBackingAlpha)))
                    .opacity(p.word == nil ? 0 : 1)
                    .frame(maxWidth: .infinity)
                    .frame(height: DayPartLook.wordBand, alignment: .top)
                    .padding(.horizontal, 3)
                    .padding(.top, -2)
                if anyFog {
                    let fog = self.fog(p)
                    ZStack(alignment: .top) {
                        if !fog.isEmpty {
                            HStack(spacing: 3) {
                                Image(systemName: "cloud.fog.fill").font(.system(size: 9, weight: .bold))
                                Text(verbatim: FogText.short(fog)).font(.inter(10.5, .extraBold, relativeTo: .caption2))
                            }
                            .foregroundStyle(.white)
                            .padding(.horizontal, 6).padding(.vertical, 2)
                            .background(Capsule().fill(Color.black.opacity(0.3)))
                            .lineLimit(1)
                        }
                    }
                    .frame(height: DayPartLook.fogBand, alignment: .top)
                }
            }
            .padding(.top, 8)
            VStack(spacing: 0) {
                Text(verbatim: amountText(p))
                    .font(.inter(11.5, .extraBold, relativeTo: .caption))
                    .foregroundStyle(.white)
                Text(verbatim: ValueText.percent(p.chance)).font(.inter(10, .bold, relativeTo: .caption2))
                    .foregroundStyle(.white.opacity(DayPartLook.chanceAlpha))
            }
            .lineLimit(1).minimumScaleFactor(0.7)
            .padding(.horizontal, 7)
            .frame(height: DayPartLook.amountPillHeight)
            // The temperature pill's cedar green, slightly see-through, so it reads on any sky or water (to-do #69).
            .background(RoundedRectangle(cornerRadius: 8).fill(DayPartLook.pill.color.opacity(DayPartLook.pillAlpha)))
            .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(Color.white.opacity(0.25)))
            .frame(maxHeight: .infinity, alignment: .bottom)
            .padding(.bottom, DayPartLook.amountPillBottom(water: water))
        }
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken(p)))
    }

    /// Largest text sizes: a plain list, so nothing squeezes.
    private func listRow(_ p: DayPart) -> some View {
        HStack(spacing: 10) {
            HStack(spacing: 10) {
                ConditionIcon(condition: p.condition, night: p.isNight(at: forecast.place),
                              rate: p.peakRate)
                VStack(alignment: .leading, spacing: 2) {
                    Text(verbatim: p.name).font(.inter(15, .bold, relativeTo: .body))
                    if let word = p.word {
                        Text(verbatim: word).font(.inter(14, .semibold, relativeTo: .body))
                            .foregroundStyle(Color(Palette.textBody))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    Text(verbatim: "\(ValueText.shortTemperature(p.temp, in: units.temperature)) · \(amountText(p)) · \(ValueText.percent(p.chance))")
                        .font(.inter(14, .regular, relativeTo: .body))
                        .foregroundStyle(Color(Palette.textBody))
                        .fixedSize(horizontal: false, vertical: true)
                    ForEach(fog(p)) { m in
                        Text(verbatim: FogText.sentence(m))
                            .font(.inter(14, .regular, relativeTo: .body))
                            .foregroundStyle(Color(Palette.textBody))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: spoken(p)))
            if let detail = agreement(p) { AgreementButton(detail: detail) }
        }
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 14).fill(CardFill.tileColor))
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
