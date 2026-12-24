import SwiftUI

/// Match the ring design while preserving the hourly feed's model agreement and its explanation.
struct HourlyCard: View {
    let forecast: PlaceForecast
    let now: Date
    var showUnverifiedNote = false
    var desktop = false

    var body: some View {
        let entries = HourlyText.nextTwelve(forecast.hourlyStrip, now: now)
        if !entries.isEmpty {
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: 8) {
                    Text("Hour by hour").font(.inter(desktop ? 19 : 17, .bold, relativeTo: .headline))
                        .accessibilityAddTraits(.isHeader)
                    CardInfoButton(info: CardInfo(
                        title: String(localized: "Hour by hour"),
                        accessibilityLabel: String(localized: "About Hour by hour"),
                        lines: showUnverifiedNote ? [HourlyText.infoBody, UnverifiedInfoText.note] : [HourlyText.infoBody]
                    ))
                }.frame(minHeight: 44)
                if desktop {
                    VStack(spacing: 0) { items(entries) }
                } else {
                    ScrollView(.horizontal) {
                        HStack(spacing: 0) { items(entries) }
                    }
                    .scrollIndicators(.hidden)
                    .padding(.bottom, 8)
                }
            }
        }
    }

    private func items(_ entries: [ForecastHour]) -> some View {
        ForEach(entries) { entry in
            HourReading(entry: entry, place: forecast.place, sources: forecast.sources, desktop: desktop,
                        night: Daylight.isNight(entry.time, place: forecast.place))
                .overlay(alignment: desktop ? .bottom : .trailing) {
                    if entry.id != entries.last?.id { ForecastRule(vertical: !desktop) }
                }
        }
    }
}

private struct HourReading: View {
    let entry: ForecastHour
    let place: PlaceForecast.Place
    let sources: [PlaceForecast.Source]
    let desktop: Bool
    /// Worked out once for the hour: the icon, the word and the spoken label all need it.
    let night: Bool
    @Environment(\.unitChoice) private var units

    var body: some View {
        Group {
            if desktop {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 4) {
                        time
                        icon
                        condition
                        Spacer(minLength: 0)
                        temperature
                        precipitation
                        ring
                    }
                    HStack(spacing: 2) {
                        VStack { time; icon }
                        VStack { condition; temperature }
                        Spacer(minLength: 0)
                        precipitation
                        ring
                    }
                }
                .frame(minHeight: 60)
            } else {
                VStack(spacing: 3) {
                    time
                    icon
                    HStack(spacing: 1) { temperature; ring }
                    precipitation.frame(minHeight: 18)
                }
                .padding(.horizontal, 10)
            }
        }
        .monospacedDigit()
        .accessibilityElement(children: .contain)
        .accessibilityLabel(Text(verbatim: spoken))
    }

    private var time: some View {
        Text(verbatim: HourlyText.time(entry, timeZone: place.timeZone))
            .font(.inter(desktop ? 12 : 14, .medium, relativeTo: .subheadline)).fixedSize()
    }

    private var icon: some View {
        ConditionIcon(condition: entry.condition, night: night, size: desktop ? 22 : 28,
                      cloudPct: entry.cloudPct, rate: HourlyText.rate(entry))
    }

    private var condition: some View {
        Text(verbatim: entry.condition.map { ConditionText.moment($0, night: night) } ?? "")
            .font(.inter(12, .medium, relativeTo: .caption))
            .fixedSize(horizontal: false, vertical: true)
    }

    private var temperature: some View {
        Text(verbatim: ValueText.shortTemperature(entry.temp, in: units.temperature))
            .font(.inter(16, .semibold)).fixedSize()
    }

    private var precipitation: some View {
        let values = HourlyText.precipitation(entry, unit: units.rain)
        return Text(verbatim: values.joined(separator: desktop ? "\n" : " · "))
            .font(.inter(12, .medium, relativeTo: .caption))
            .foregroundStyle(CedarSkyTheme.secondary)
            .multilineTextAlignment(.center).fixedSize()
    }

    @ViewBuilder private var ring: some View {
        if !place.consensusOnly, let detail = Agreement.detail(entry,
            title: HourlyText.agreementTitle(entry, timeZone: place.timeZone), sources: sources) {
            AgreementButton(detail: detail)
        } else {
            EmptyRing(lineWidth: 3).frame(width: 28, height: 28)
                .overlay { NoStationDash(fontSize: 11) }
                .frame(width: 44, height: 44)
                .accessibilityLabel(Text("Certainty not available"))
        }
    }

    private var spoken: String {
        [HourlyText.spoken(entry, night: night, unit: units.temperature, timeZone: place.timeZone),
                HourlyText.amount(entry, unit: units.rain)?.spoken].compactMap { $0 }.joined(separator: " ")
    }
}

/// One hour or one 3-hour block: time, icon, temperature, chance (every tile; muted below 30% so dry hours never
/// look blank, owner 29 Nov 2026), and when
/// it is wet, a small drop or flake with a rough amount (owner, 28 Nov 2026). The icon shows how cloudy and how
/// hard it rains (`SkyLook`).
struct HourTile: View {
    let entry: ForecastHour
    let place: PlaceForecast.Place
    /// The file's sources, for the names in the agreement popup.
    var sources: [PlaceForecast.Source] = []
    /// Keep the badge's row even for a tile without one, so the strip stays level.
    var reservesAgreement = false

    @Environment(\.unitChoice) private var units

    var body: some View {
        // From the hour's start, so a tile never shows a sun before sunrise (owner, 29 Nov 2026).
        let night = Daylight.isNight(entry.time, place: place)
        let amount = HourlyText.amount(entry, unit: units.rain)
        VStack(spacing: 4) {
            content(night: night, amount: amount)
            if let detail = Agreement.detail(entry, title: HourlyText.agreementTitle(entry, timeZone: place.timeZone), sources: sources) {
                AgreementButton(detail: detail)
            } else if reservesAgreement {
                Color.clear.frame(height: 22)
            }
        }
        .monospacedDigit()
        .frame(maxWidth: .infinity)
        .padding(.vertical, 8)
        .padding(.horizontal, 2)
        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(CardFill.tileColor))
    }

    private func content(night: Bool, amount: HourlyText.Amount?) -> some View {
        VStack(spacing: 2) {
            Text(verbatim: HourlyText.time(entry, timeZone: place.timeZone))
                .font(.inter(11.5, .semibold, relativeTo: .caption2))
                .foregroundStyle(ForecastInk())
                .lineLimit(1)
            ConditionIcon(condition: entry.condition, night: night,
                          cloudPct: entry.cloudPct, rate: HourlyText.rate(entry))
            Text(verbatim: ValueText.shortTemperature(entry.temp, in: units.temperature))
                .font(.inter(15, .bold, relativeTo: .subheadline))
            let strong = HourlyText.chanceStands(entry)
            Text(verbatim: HourlyText.chance(entry))
                .font(.inter(11, strong ? .bold : .semibold, relativeTo: .caption2))
                .foregroundStyle(ForecastInk()).opacity(strong ? 1 : 0.85)
                .frame(minHeight: 14)
            HStack(spacing: 2) {
                if let amount {
                    Image(systemName: amount.kind == .snow ? "snowflake" : "drop.fill")
                        .font(.system(size: 8, weight: .bold))
                    Text(verbatim: amount.text)
                        .font(.inter(10.5, .bold, relativeTo: .caption2))
                        .lineLimit(1)
                }
            }
            .foregroundStyle(ForecastInk())
            .frame(minHeight: 13)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: [HourlyText.spoken(entry, night: night, unit: units.temperature,
                                                              timeZone: place.timeZone),
                                            amount?.spoken].compactMap { $0 }.joined(separator: " ")))
    }
}

nonisolated enum HourlyText {
    static let chanceShownFrom = 30
    static let infoBody = String(
        localized: "Each hour is tuned from the same forecast models as the days, with no habit fix and no Certainty.",
        comment: "Hour by hour info popup: a beta, no accuracy claim"
    )

    static func nextTwelve(_ entries: [ForecastHour], now: Date) -> [ForecastHour] {
        let upcoming = upcoming(entries, now: now)
        guard let first = upcoming.first else { return [] }
        let end = min(now, first.time).addingTimeInterval(12 * 3600)
        return Array(upcoming.prefix { $0.time < end }.prefix(12))
    }

    /// Entries from the current hour on (an hour or block that has fully passed is dropped).
    static func upcoming(_ entries: [ForecastHour], now: Date) -> [ForecastHour] {
        entries.filter { $0.time.addingTimeInterval(Double($0.hours) * 3600) > now }
    }

    /// The tile now falls in, and where along the group (points from its left edge) the now stem goes:
    /// across that tile, 3 pt in from each side, by how much of its hour (or 3-hour block) has passed.
    struct NowSpot: Equatable {
        let index: Int
        let x: CGFloat
    }

    static func nowSpot(_ entries: [ForecastHour], now: Date, tile: CGFloat, step: CGFloat) -> NowSpot? {
        for (i, entry) in entries.enumerated() {
            let span = Double(max(entry.hours, 1)) * 3600
            let passed = now.timeIntervalSince(entry.time)
            if passed >= 0, passed < span {
                return NowSpot(index: i, x: CGFloat(i) * step + 3 + CGFloat(passed / span) * (tile - 6))
            }
        }
        return nil
    }

    struct Group: Identifiable {
        let id: String
        let title: String
        let entries: [ForecastHour]
    }

    /// A Gregorian calendar on the place's clock.
    static func calendar(_ place: PlaceForecast.Place) -> Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = place.timeZone
        return calendar
    }

    /// Entries grouped by the place's local day, hours and 3-hour blocks apart.
    static func groups(_ entries: [ForecastHour], place: PlaceForecast.Place, now: Date = .now,
                       calendar: Calendar? = nil) -> [Group] {
        let calendar = calendar ?? Self.calendar(place)
        var out: [Group] = []
        for entry in entries {
            let day = calendar.startOfDay(for: entry.time)
            let key = "\(day.timeIntervalSince1970)-\(entry.hours)"
            if let last = out.last, last.id == key {
                out[out.count - 1] = Group(id: key, title: last.title, entries: last.entries + [entry])
            } else {
                out.append(Group(id: key, title: title(day, hours: entry.hours, now: now, calendar: calendar), entries: [entry]))
            }
        }
        return out
    }

    static func title(_ day: Date, hours: Int, now: Date = .now, calendar: Calendar) -> String {
        let tomorrow = calendar.date(byAdding: .day, value: 1, to: now) ?? now
        let name = calendar.isDate(day, inSameDayAs: now) ? String(localized: "Today")
            : calendar.isDate(day, inSameDayAs: tomorrow) ? String(localized: "Tomorrow")
            : day.formatted(Date.FormatStyle(timeZone: calendar.timeZone).weekday(.wide).month(.abbreviated).day())
        return hours > 1 ? String(localized: "\(name), in 3-hour steps", comment: "Hourly strip: day heading for 3-hour blocks") : name
    }

    /// Above each day in the strip: "Today", "Tomorrow", "Sun 30"; blocks add "· 3 h" (the full title is spoken).
    static func shortTitle(_ group: Group, place: PlaceForecast.Place, now: Date = .now) -> String {
        let calendar = Self.calendar(place)
        guard let first = group.entries.first else { return group.title }
        let day = calendar.startOfDay(for: first.time)
        let tomorrow = calendar.date(byAdding: .day, value: 1, to: now) ?? now
        let name = calendar.isDate(day, inSameDayAs: now) ? String(localized: "Today")
            : calendar.isDate(day, inSameDayAs: tomorrow) ? String(localized: "Tomorrow")
            : day.formatted(Date.FormatStyle(timeZone: calendar.timeZone).weekday(.abbreviated).day())
        return first.hours > 1
            ? String(localized: "\(name) · 3 h steps", comment: "Hourly strip: short day label over 3-hour blocks")
            : name
    }

    /// "3 PM" on the place's clock.
    static func time(_ entry: ForecastHour, timeZone: TimeZone) -> String {
        entry.time.formatted(Date.FormatStyle(timeZone: timeZone).hour())
    }

    /// Rain in mm per hour: a block's total spread over its hours. Nil when the file has no amount.
    static func rate(_ entry: ForecastHour) -> Double? {
        entry.precipMM.map { $0 / Double(max(entry.hours, 1)) }
    }

    struct Amount: Equatable {
        enum Kind: Equatable { case rain, snow, mixed }
        let kind: Kind
        let text: String
        let spoken: String
    }

    /// Shown when the hour is wet: its condition is rain, snow or mixed, or its chance is 30% or more, and the
    /// amount rounds to at least 0.1 mm. Rain and mixed: the amount ("1.2 mm", "0.05 in"). Snow: a rough depth,
    /// "≈2 cm" (or "≈0.8 in"), from the water amount at the usual 10 to 1 snow-to-water rule of thumb.
    static func amount(_ entry: ForecastHour, unit: RainUnit) -> Amount? {
        guard let mm = entry.precipMM, mm >= 0.05 else { return nil }
        let wet = entry.condition?.isPrecipitation == true || (entry.precipChance ?? 0) >= chanceShownFrom
        guard wet else { return nil }
        switch entry.condition {
        case .snow:
            let cm = entry.snowCM ?? mm   // 10 mm of snow per 1 mm of water is 1 cm per 1 mm
            let text: String
            switch unit {
            case .millimetres:
                text = cm < 0.5 ? "≈<1\u{00A0}cm" : "≈" + Int(cm.rounded()).formatted() + "\u{00A0}cm"
            case .inches:
                text = cm / 2.54 < 0.05 ? "≈<0.1\u{00A0}in" : "≈" + (cm / 2.54).formatted(.number.precision(.fractionLength(1))) + "\u{00A0}in"
            }
            return Amount(kind: .snow, text: text,
                          spoken: String(localized: "About \(text.replacingOccurrences(of: "≈", with: "")) of snow.",
                                         comment: "VoiceOver, hour tile: rough snow depth"))
        case .mixed:
            let text = ValueText.precipitation(mm, in: unit)
            return Amount(kind: .mixed, text: text,
                          spoken: String(localized: "\(text) of rain and snow.", comment: "VoiceOver, hour tile: amount"))
        default:
            let text = ValueText.precipitation(mm, in: unit)
            return Amount(kind: .rain, text: text,
                          spoken: String(localized: "\(text) of rain.", comment: "VoiceOver, hour tile: amount"))
        }
    }

    /// Weather uses independent thresholds for probability and amount.
    static func precipitation(_ entry: ForecastHour, unit: RainUnit) -> [String] {
        var parts = chanceStands(entry) ? [chance(entry)] : []
        if let mm = entry.precipMM, mm >= 0.1 {
            parts.append(entry.condition == .snow ? DayRowText.snowDepth(waterMM: entry.snowCM ?? mm, unit: unit)
                                                   : ValueText.precipitation(mm, in: unit))
        }
        return parts
    }

    static func chance(_ entry: ForecastHour) -> String {
        entry.precipChance.map { ValueText.percent($0) } ?? ""
    }

    /// 30% or more stands out in blue; lower chances are muted so dry hours read as checked, not empty.
    static func chanceStands(_ entry: ForecastHour) -> Bool {
        (entry.precipChance ?? 0) >= chanceShownFrom
    }

    /// The popup's second line for an hour or block: "Sun, 3 PM", a block "Sun, 3 PM to 6 PM", on the place's clock.
    static func agreementTitle(_ entry: ForecastHour, timeZone: TimeZone) -> String {
        let day = Date.FormatStyle(timeZone: timeZone).weekday(.abbreviated).hour()
        let hour = Date.FormatStyle(timeZone: timeZone).hour()
        let start = entry.time.formatted(day)
        guard entry.hours > 1 else { return start }
        return String(localized: "\(start) to \(entry.time.addingTimeInterval(Double(entry.hours) * 3600).formatted(hour))",
                      comment: "Agreement popup, 3-hour block: day and start hour, then the end hour")
    }

    /// "3 PM, rain, 5°, chance of precipitation 60%." For a block: "3 PM to 6 PM, ...".
    static func spoken(_ entry: ForecastHour, night: Bool, unit: TemperatureUnit, timeZone: TimeZone) -> String {
        let style = Date.FormatStyle(timeZone: timeZone).hour()
        let start = entry.time.formatted(style)
        let when = entry.hours > 1
            ? String(localized: "\(start) to \(entry.time.addingTimeInterval(Double(entry.hours) * 3600).formatted(style))")
            : start
        let cond = entry.condition.map { ConditionText.moment($0, night: night) } ?? String(localized: "no condition")
        let temp = ValueText.shortTemperature(entry.temp, in: unit)
        let chance = ValueText.percent(entry.precipChance)
        return String(localized: "\(when), \(cond), \(temp), chance of precipitation \(chance).",
                      comment: "VoiceOver, hourly tile: time, condition, temperature, chance")
    }
}

#if DEBUG
private struct BetaPreviewStack<Content: View>: View {
    @ViewBuilder let content: Content
    var body: some View {
        ScrollView { VStack(spacing: 14) { content }.padding(16) }
            .background { SkyView(style: SkyStyle(time: .day, weather: .cloudy)) }
    }
}

#Preview("Hourly card") {
    let model = ForecastScreenModel.previewFixture(beta: true)
    BetaPreviewStack { HourlyCard(forecast: model.forecast!, now: PreviewClock.beta) }
}

#Preview("Hourly card, all hours and blocks") {
    let model = ForecastScreenModel.previewFixture(beta: true)
    BetaPreviewStack { HourlyCard(forecast: model.forecast!, now: PreviewClock.beta) }
}

#Preview("Day rows with conditions") {
    @Previewable @State var expanded: Int? = 1
    let model = ForecastScreenModel.previewFixture(beta: true)
    BetaPreviewStack { ForecastCard(forecast: model.forecast!, expandedDay: $expanded, now: PreviewClock.beta) }
}

#Preview("Hourly card, largest text") {
    let model = ForecastScreenModel.previewFixture(beta: true)
    BetaPreviewStack { HourlyCard(forecast: model.forecast!, now: PreviewClock.beta) }
        .dynamicTypeSize(.accessibility3)
}
#endif
