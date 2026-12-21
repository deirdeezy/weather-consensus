import SwiftUI

/// The hourly strip (beta, 28 Nov 2026), from the design canvas's "Hourly" card (`Main.dc.html`; titled "Hour by
/// hour" here, since the app never promises an update frequency and "hourly" reads like one): tiles of
/// time, condition icon, temperature and chance of precipitation, in one strip that scrolls sideways, each
/// day's name above its hours (owner, 28 Nov 2026). 48 hours from the current hour, then the 3-hour blocks to 96 h.
/// Under each day's hours, the rain ribbon (`RainRibbon.swift`); under the strip, a one-line summary of the next
/// 12 hours and the ribbon's colour key (owner, 28 Nov 2026).
/// Left out on purpose: the canvas's coloured confidence dot under each hour and its explanation (there is no
/// hourly Certainty, and the app makes no accuracy claim for the beta). Times on the place's clock (`timezone` in the
/// file), never the phone's (to-do #58).
struct HourlyCard: View {
    let forecast: PlaceForecast
    let now: Date
    var showUnverifiedNote = false

    @ForecastColumns private var wide
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units

    var body: some View {
        let entries = HourlyText.upcoming(forecast.hourlyStrip, now: now)
        // Nothing falling anywhere in the strip: a short lane with its "Dry" marks, and no colour key.
        let anyWet = entries.contains { ![.none, .unknown].contains(RibbonText.band($0)) }
        // Model agreement (to-do #93): a badge on a tile when the file has one; every tile keeps the row so heights match.
        let showsAgreement = entries.contains { $0.agreement != nil }
        if !entries.isEmpty {
            Card(padding: EdgeInsets(top: 16, leading: 12, bottom: 14, trailing: 12), stretch: true) {
                VStack(alignment: .leading, spacing: 12) {
                    HStack(spacing: 8) {
                        Text("Hour by hour").font(.inter(22, .extraBold, relativeTo: .headline))
                            .accessibilityAddTraits(.isHeader)
                        CardInfoButton(info: CardInfo(
                            title: String(localized: "Hour by hour"),
                            accessibilityLabel: String(localized: "About Hour by hour", comment: "VoiceOver label for the info button beside Hour by hour"),
                            lines: showUnverifiedNote ? [HourlyText.infoBody, UnverifiedInfoText.note] : [HourlyText.infoBody]
                        ))
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, 4)

                    #if os(macOS)
                    if wide && dynamicTypeSize < .xxLarge {
                        VStack(spacing: 0) {
                            ForEach(entries.prefix(4)) { hour in
                                HStack(spacing: 8) {
                                    Text(verbatim: HourlyText.time(hour, timeZone: forecast.place.timeZone))
                                    Spacer(minLength: 0)
                                    ConditionIcon(condition: hour.condition, night: Daylight.isNight(hour.time, place: forecast.place),
                                                  size: 24, cloudPct: hour.cloudPct, rate: HourlyText.rate(hour))
                                    Text(verbatim: ValueText.shortTemperature(hour.temp, in: units.temperature))
                                    if let detail = Agreement.detail(hour, title: HourlyText.agreementTitle(hour, timeZone: forecast.place.timeZone),
                                                                     sources: forecast.sources) {
                                        AgreementButton(detail: detail)
                                    }
                                }
                                .font(.inter(18, .bold)).monospacedDigit().frame(minHeight: 56)
                                Divider()
                            }
                        }
                    }
                    #endif
                    // One strip that scrolls sideways (owner, 28 Nov 2026): each day's name sits above its own
                    // hours and a thin line marks the change of day, so short days never leave empty slots.
                    ScrollView(.horizontal) {
                        LazyHStack(alignment: .top, spacing: 0) {
                            let groups = HourlyText.groups(entries, place: forecast.place, now: now)
                            ForEach(Array(groups.enumerated()), id: \.element.id) { index, group in
                                if index > 0 {
                                    Rectangle().fill(Color.primary.opacity(0.18))
                                        .frame(width: 1)
                                        .padding(.horizontal, 8)
                                        .padding(.top, 2)
                                        .accessibilityHidden(true)
                                }
                                VStack(alignment: .leading, spacing: 6) {
                                    Text(verbatim: HourlyText.shortTitle(group, place: forecast.place, now: now))
                                        .font(.inter(12.5, .bold, relativeTo: .footnote))
                                        .foregroundStyle(ForecastInk())
                                        .lineLimit(1)
                                        .fixedSize()
                                        .padding(.leading, 2)
                                        .accessibilityAddTraits(.isHeader)
                                        .accessibilityLabel(Text(verbatim: group.title))
                                    HStack(spacing: 6) {
                                        ForEach(group.entries) { entry in
                                            HourTile(entry: entry, place: forecast.place, sources: forecast.sources,
                                                     reservesAgreement: showsAgreement)
                                                .frame(width: tileWidth)
                                        }
                                    }
                                    // The rain ribbon under this day's hours (dry days get a quiet "Dry").
                                    HourRibbon(entries: group.entries, tile: tileWidth, step: tileWidth + 6,
                                               height: anyWet ? HourRibbon.height : HourRibbon.dryHeight,
                                               now: HourlyText.nowSpot(group.entries, now: now,
                                                                       tile: tileWidth, step: tileWidth + 6))
                                }
                            }
                        }
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.horizontal, 2)
                    }
                    .scrollIndicators(.hidden)

                    // The next 12 hours in one line, only when something falls in them (owner, 29 Nov 2026): a
                    // "Dry" here sat beside a rain drop, read as part of the key, and could sit under rain shown
                    // later in the strip. The ribbon's own "Dry" marks cover dry hours.
                    let next12 = Array(entries.prefix(12))
                    let wetSoon = next12.contains { ($0.precipMM ?? 0) >= 0.05 }
                    if wetSoon || anyWet {
                        VStack(alignment: .leading, spacing: 6) {
                            if wetSoon {
                                HStack(spacing: 4) {
                                    Image(systemName: "drop.fill").font(.system(size: 10)).accessibilityHidden(true)
                                    Text(verbatim: RibbonText.spell(next12, unit: units.rain, timeZone: forecast.place.timeZone))
                                        .font(.inter(12, .bold, relativeTo: .caption))
                                        .fixedSize(horizontal: false, vertical: true)
                                }
                                .foregroundStyle(ForecastInk())
                            }
                            if anyWet { RibbonKey() }
                        }
                        .padding(.horizontal, 4)
                    }
                }
            }
        }
    }

    @ScaledMetric(relativeTo: .body) private var tileWidth: CGFloat = 60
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
            let cm = mm   // 10 mm of snow per 1 mm of water is 1 cm per 1 mm
            let text: String
            switch unit {
            case .millimetres:
                text = cm < 0.5 ? "≈<1\u{00A0}cm" : "≈" + Int(cm.rounded()).formatted() + "\u{00A0}cm"
            case .inches:
                text = "≈" + (cm / 2.54).formatted(.number.precision(.fractionLength(1))) + "\u{00A0}in"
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

    /// Every tile shows its chance (owner, 29 Nov 2026); blank only when the file has none.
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
