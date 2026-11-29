import SwiftUI

/// The 14 days (design canvas v8, "14-day forecast" card).
struct ForecastCard: View {
    let forecast: PlaceForecast
    @Binding var expandedDay: Int?
    /// When set, the header says how old the forecast is ("Updated 1 hour ago"). Moved here from its own card
    /// (owner, 28 Nov 2026): it is the age of these 14 days. Stale is said calmly, in the same grey.
    var now: Date? = nil
    /// When set, an info button by the title explains the Certainty ring on each day, with "How it works"
    /// opening the Consensus tab (owner, 28 Nov 2026: Certainty belongs with the days it rates).
    var openConsensus: (() -> Void)? = nil

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @State private var showsCertaintyInfo = false

    var body: some View {
        let names = SourceNames(forecast)
        // At accessibility sizes the hint goes under the heading, so "14-day forecast" never breaks mid-word.
        let stacked = dynamicTypeSize.isAccessibilitySize
        let headerLayout = stacked
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4))
            : AnyLayout(HStackLayout(alignment: .firstTextBaseline))
        Card(padding: EdgeInsets(top: 16, leading: 12, bottom: 8, trailing: 12)) {
            VStack(alignment: .leading, spacing: 0) {
                VStack(alignment: .leading, spacing: 3) {
                    headerLayout {
                        HStack(spacing: 2) {
                            Text("14-day forecast").font(.inter(18, .extraBold, relativeTo: .headline))
                                .accessibilityAddTraits(.isHeader)
                            if let openConsensus {
                                Button { showsCertaintyInfo = true } label: {
                                    Image(systemName: "info.circle")
                                        .font(.system(size: 15, weight: .semibold))
                                        .foregroundStyle(Color(Palette.textSecondary))
                                        .frame(width: 40, height: 32)
                                        .contentShape(Rectangle())
                                }
                                .buttonStyle(.plain)
                                .accessibilityLabel(Text("What the Certainty rings mean"))
                                .popover(isPresented: $showsCertaintyInfo) {
                                    CertaintyExplainer(forecast: forecast, openConsensus: {
                                        showsCertaintyInfo = false
                                        openConsensus()
                                    }, asCard: false)
                                    .foregroundStyle(.white)
                                    .padding(16)
                                    .frame(idealWidth: 340, maxWidth: 360)
                                    .presentationBackground(Color(Palette.card))
                                    .presentationCompactAdaptation(.popover)
                                }
                            }
                        }
                        .frame(height: 24)
                        if !stacked { Spacer(minLength: 8) }
                        Text("Tap a day for details").font(.inter(12.5, .regular, relativeTo: .caption))
                            .foregroundStyle(Color(Palette.textSecondary))
                            .accessibilityHidden(true)
                    }
                    if let now {
                        Label {
                            Text(verbatim: Freshness(forecast: forecast, now: now).headerText)
                        } icon: {
                            Image(systemName: "clock")
                        }
                        .labelStyle(TightLabel())
                        .font(.inter(12.5, .semibold, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .padding(.horizontal, 4)
                .padding(.bottom, 12)

                let timeZone = forecast.place.timezone.flatMap(TimeZone.init(identifier:)) ?? .current
                ForEach(forecast.days) { day in
                    DayRow(day: day, names: names, isExpanded: expandedDay == day.day,
                           hours: DayRowText.hours(for: day.date, in: forecast.hourlyStrip,
                                                   timeZone: timeZone,
                                                   now: now),
                           place: forecast.place,
                           fog: forecast.fog?.mentions(on: day.date, now: now ?? .now) ?? [],
                           fogIssued: forecast.fog.map { FogText.issued($0, timeZone: timeZone) },
                           fogCredit: forecast.fog?.credit,
                           normalsSource: NormalText.source(forecast.normals)) {
                        withAnimation(.snappy) {
                            expandedDay = expandedDay == day.day ? nil : day.day
                        }
                    }
                }
            }
        }
    }
}

/// One day. Closed, it is the canvas compact row: day and date, precipitation, chance, high over low,
/// chevron, Certainty badge. The whole closed row (badge included) is one button that opens the panel.
struct DayRow: View {
    let day: PlaceForecast.Day
    let names: SourceNames
    let isExpanded: Bool
    var hours: [ForecastHour] = []
    var place: PlaceForecast.Place? = nil
    /// Environment Canada's fog or mist sentences for this date (its day and its night), as issued.
    var fog: [FogForecast.Mention] = []
    var fogIssued: String? = nil
    var fogCredit: String? = nil
    var normalsSource: String? = nil
    let toggle: () -> Void

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units
    @ScaledMetric(relativeTo: .body) private var minRowHeight: CGFloat = 62

    private var detail: (cloud: Int?, rate: Double?) { DayRowText.iconDetail(hours) }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Button(action: toggle) {
                closedRow
                    .frame(minHeight: minRowHeight)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            // One VoiceOver element: the button's own label replaces its children (badge included).
            .accessibilityLabel(fog.isEmpty ? DayRowText.label(day, units: units)
                                            : DayRowText.label(day, units: units) + " " + FogText.spoken(fog))
            .accessibilityValue(isExpanded ? Text("Expanded") : Text("Collapsed"))
            .accessibilityHint(Text("Shows more about this day"))

            if isExpanded {
                DayPanel(day: day, names: names, hours: hours, place: place, fog: fog, fogIssued: fogIssued,
                         fogCredit: fogCredit, normalsSource: normalsSource)
                    .padding(.bottom, 12)
                    .transition(.opacity.combined(with: .move(edge: .top)))
            }
        }
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous)
            .fill(isExpanded ? Color(Palette.rowOpen) : .clear))
        .overlay(alignment: .top) {
            Rectangle().fill(Color.white.opacity(0.1)).frame(height: 1)
        }
    }

    @ViewBuilder
    private var closedRow: some View {
        if dynamicTypeSize.isAccessibilitySize {
            // Largest text: the same values, stacked so nothing truncates.
            VStack(alignment: .leading, spacing: 6) {
                dateLabel
                if let condition = day.condition {
                    HStack(spacing: 8) { ConditionIcon(condition: condition, cloudPct: detail.cloud, rate: detail.rate); conditionWord(condition) }
                }
                HStack(spacing: 10) { precipitation; chance; if !fog.isEmpty { fogMark } }
                HStack(spacing: 10) { highLow(stacked: true); chevron }
                CertaintyBadge(day: day)
            }
            .padding(.vertical, 8)
            .padding(.horizontal, 4)
            .frame(maxWidth: .infinity, alignment: .leading)
        } else {
            HStack(spacing: 6) {
                HStack(spacing: 5) {
                    dateLabel.frame(minWidth: 44, alignment: .leading)
                    if day.condition != nil { ConditionIcon(condition: day.condition, cloudPct: detail.cloud, rate: detail.rate) }
                    VStack(alignment: .leading, spacing: 2) {
                        if let condition = day.condition { conditionWord(condition) }
                        HStack(spacing: 8) {
                            precipitation
                            if !fog.isEmpty { fogMark }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    chance.frame(minWidth: 34, alignment: .leading)
                    highLow(stacked: false).frame(minWidth: 34, alignment: .trailing)
                    chevron.frame(width: 12)
                }
                .padding(.vertical, 6)
                .padding(.leading, 4)
                CertaintyBadge(day: day)
                    .padding(.trailing, 2)
            }
            .monospacedDigit()
        }
    }

    private func conditionWord(_ condition: WeatherCondition) -> some View {
        Text(verbatim: ConditionText.day(condition))
            .font(.inter(13, .bold, relativeTo: .footnote))
            .lineLimit(2)
            .fixedSize(horizontal: false, vertical: true)
    }

    private var dateLabel: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(verbatim: ValueText.weekday(day.date)).font(.inter(15, .bold, relativeTo: .body))
            Text(verbatim: ValueText.dayMonth(day.date)).font(.inter(12, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
        }
        .lineLimit(1)
        .fixedSize()
    }

    /// The day's amount by type (owner, 28 Nov 2026): a blue drop and mm for rain, a white flake and a rough
    /// depth for snow, "Dry" for exactly 0. Rain and snow (29 Nov 2026): the drop and the rain part, then the
    /// flake and the snow depth, from the file's snow share; without a share, both icons and the water total.
    /// Same bold style for all, no words for the type.
    private var precipitation: some View {
        let amount = DayRowText.amount(day, unit: units.rain)
        let font = Font.inter(11.5, .bold, relativeTo: .caption)
        return HStack(spacing: 3) {
            if amount.kind == .rain || amount.kind == .mixed {
                Image(systemName: "drop.fill").font(.system(size: 9)).foregroundStyle(Color(Palette.rain))
            }
            if let snow = amount.snowText {
                Text(verbatim: amount.text).font(font).foregroundStyle(Color(Palette.rain))
                Image(systemName: "snowflake").font(.system(size: 9, weight: .bold)).foregroundStyle(.white)
                    .padding(.leading, 3)
                Text(verbatim: snow).font(font).foregroundStyle(.white)
            } else {
                if amount.kind == .snow || amount.kind == .mixed {
                    Image(systemName: "snowflake").font(.system(size: 9, weight: .bold)).foregroundStyle(.white)
                }
                Text(verbatim: amount.text)
                    .font(font)
                    .foregroundStyle(amount.kind == .snow ? Color.white : amount.kind == .dry ? Color(Palette.textBody) : Color(Palette.rain))
            }
        }
        .lineLimit(1)
        .accessibilityHidden(true) // the row's own label reads the amount
    }

    /// Environment Canada names fog or mist for this date: a small mark, the sentences are in the opened day.
    private var fogMark: some View {
        HStack(spacing: 3) {
            Image(systemName: "cloud.fog.fill").font(.system(size: 9, weight: .bold))
            Text(verbatim: FogText.short(fog)).font(.inter(11.5, .bold, relativeTo: .caption))
        }
        .foregroundStyle(Color(Palette.textSecondary))
        .lineLimit(1)
        .fixedSize()
        .accessibilityHidden(true) // the row's own label reads the sentences
    }

    private var chance: some View {
        Text(verbatim: ValueText.percent(day.precipChance))
            .font(.inter(13, .bold, relativeTo: .footnote))
            .foregroundStyle(Color(Palette.link))
            .lineLimit(1)
            .fixedSize()
    }

    /// High over low in the same bold font and size, warm over cool, right-aligned in one column (owner,
    /// 28 Nov 2026).
    @ViewBuilder
    private func highLow(stacked: Bool) -> some View {
        let high = Text(verbatim: ValueText.shortTemperature(day.high, in: units.temperature)).foregroundStyle(Color(Palette.warm))
        let low = Text(verbatim: ValueText.shortTemperature(day.low, in: units.temperature)).foregroundStyle(Color(Palette.link))
        Group {
            if stacked {
                HStack(alignment: .firstTextBaseline, spacing: 8) { high; low }
            } else {
                VStack(alignment: .trailing, spacing: 2) { high; low }.fixedSize()
            }
        }
        .font(.inter(14.5, .extraBold, relativeTo: .subheadline))
        .monospacedDigit()
    }

    private var chevron: some View {
        Image(systemName: isExpanded ? "chevron.up" : "chevron.down")
            .font(.system(size: 11, weight: .bold))
            .foregroundStyle(Color(Palette.textSecondary))
    }
}

nonisolated enum DayRowText {
    /// "Wednesday 25 November. Precipitation 21 mm, chance 100%. High 6°, low 2°. Certainty 91 percent, High tier."
    static func label(_ day: PlaceForecast.Day, units: UnitChoice = .metric) -> String {
        let amount = ValueText.rowPrecipitation(day.precipMM, in: units.rain)
        let split = Self.amount(day, unit: units.rain)
        let precipitation = day.precipMM == 0
            ? amount
            : split.snowText.map { snow in
                String(localized: "Rain \(split.text), snow about \(snow.replacingOccurrences(of: "≈", with: ""))",
                       comment: "VoiceOver, day row: a rain and snow day's rain amount and rough snow depth")
            } ?? String(localized: "Precipitation \(amount)",
                        comment: "VoiceOver, day row: precipitation amount")
        let date = day.condition.map { "\(ValueText.spokenDate(day.date)). \(ConditionText.day($0))" }
            ?? ValueText.spokenDate(day.date)
        return String(localized: "\(date). \(precipitation), chance \(ValueText.percent(day.precipChance)). High \(ValueText.shortTemperature(day.high, in: units.temperature)), low \(ValueText.shortTemperature(day.low, in: units.temperature)). \(CertaintyText.ringLabel(day)).",
                      comment: "VoiceOver label for a closed day row: date, precipitation, chance, high, low, Certainty and tier")
    }

    struct Amount: Equatable {
        enum Kind: Equatable { case rain, snow, mixed, dry }
        let kind: Kind
        /// The whole amount; on a split rain and snow day, the rain part.
        let text: String
        /// A rain and snow day with the file's snow share: the snow part as a rough depth.
        var snowText: String? = nil
    }

    /// A day's amount for the closed row. Rain: the water amount ("6 mm", "<1 mm"); snow: a rough depth at
    /// the usual 10 to 1 snow-to-water rule of thumb ("≈11 cm", "<1 cm"); exactly 0: "Dry". Rain and snow:
    /// with the file's snow share (beta), the rain part in mm and the snow part as a depth; without, the
    /// water total.
    static func amount(_ day: PlaceForecast.Day, unit: RainUnit) -> Amount {
        guard let mm = day.precipMM else { return Amount(kind: .rain, text: ValueText.missing) }
        if mm == 0 { return Amount(kind: .dry, text: String(localized: "Dry", comment: "Day row: the forecast precipitation is exactly zero")) }
        switch day.condition {
        case .snow:
            return Amount(kind: .snow, text: snowDepth(waterMM: mm, unit: unit))
        case .mixed:
            if let share = day.snowShare, (0...1).contains(share) {
                return Amount(kind: .mixed, text: ValueText.rowPrecipitation(mm * (1 - share), in: unit),
                              snowText: snowDepth(waterMM: mm * share, unit: unit))
            }
            return Amount(kind: .mixed, text: ValueText.rowPrecipitation(mm, in: unit))
        default:
            return Amount(kind: .rain, text: ValueText.rowPrecipitation(mm, in: unit))
        }
    }

    /// Snow depth from water at 10 to 1 (1 mm of water ≈ 1 cm of snow): "≈3 cm", "<1 cm", "≈1.2 in".
    static func snowDepth(waterMM mm: Double, unit: RainUnit) -> String {
        let cm = mm   // 10 mm of snow per 1 mm of water
        switch unit {
        case .millimetres:
            return cm < 0.5 ? "<1\u{00A0}cm" : "≈" + Int(cm.rounded()).formatted() + "\u{00A0}cm"
        case .inches:
            let inches = cm / 2.54
            return inches < 0.05 ? "<0.1\u{00A0}in" : "≈" + inches.formatted(.number.precision(.fractionLength(1))) + "\u{00A0}in"
        }
    }

    /// "91% Certainty · High".
    static func certaintyHead(_ day: PlaceForecast.Day) -> String {
        String(localized: "\(ValueText.percent(day.certainty)) Certainty · \(ValueText.tier(day.certaintyTier))",
               comment: "Opened day: Certainty and its tier")
    }

    /// Under it: what Certainty is, in a few words.
    static func certaintyNote(_ unit: TemperatureUnit) -> String {
        String(localized: "Chance the high lands within \(CertaintyText.band(unit)) of our number",
               comment: "Opened day: what Certainty means. Value: the temperature band from CertaintyText.band")
    }

    /// What picks the day icon's look when the day's hours are known: their average cloud cover and the
    /// wettest hour's rain in mm per hour. Both nil without hours (the icon then follows the condition alone).
    static func iconDetail(_ hours: [ForecastHour]) -> (cloud: Int?, rate: Double?) {
        let clouds = hours.compactMap(\.cloudPct)
        let cloud = clouds.isEmpty ? nil : Int((Double(clouds.reduce(0, +)) / Double(clouds.count)).rounded())
        return (cloud, hours.compactMap(HourlyText.rate).max())
    }

    /// The strongest wind in the day's hours, km/h. Nil when no hour has wind.
    static func strongestWind(_ hours: [ForecastHour]) -> Double? {
        hours.compactMap(\.windKMH).max()
    }

    /// The hour-by-hour entries that start on this day at the place (its time zone; the phone's when the
    /// file has none), from `now` on when given.
    static func hours(for date: LocalDate, in strip: [ForecastHour], timeZone: TimeZone, now: Date? = nil) -> [ForecastHour] {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let upcoming = now.map { HourlyText.upcoming(strip, now: $0) } ?? strip
        return upcoming.filter {
            let parts = calendar.dateComponents([.year, .month, .day], from: $0.time)
            return parts.year == date.year && parts.month == date.month && parts.day == date.day
        }
    }

    /// "HOW 9 SOURCES REACHED CONSENSUS", or "... AND THE NORMAL ..." when the normal has weight.
    static func blendHead(_ day: PlaceForecast.Day) -> String {
        let weighted = day.weights.filter { $0.weight > 0 }
        let models = weighted.filter { $0.id != "normal" }.count
        let withNormal = weighted.contains { $0.id == "normal" }
        let text: String = switch (models == 1, withNormal) {
        case (true, false): String(localized: "How 1 source reached consensus")
        case (true, true): String(localized: "How 1 source and the normal reached consensus")
        case (false, false): String(localized: "How \(models) sources reached consensus")
        case (false, true): String(localized: "How \(models) sources and the normal reached consensus")
        }
        return text.uppercased()
    }
}

/// Opened day (owner, 28 Nov 2026): what to expect that day, in plain values. The condition (beta), high and
/// low, precipitation and its chance, the strongest wind and the day's hours when the hour-by-hour data
/// reaches it, then one Certainty line. The full consensus breakdown (ring, odds, dots, every source and its
/// share) opens from the Consensus button, in a sheet. Nothing the file does not have.
struct DayPanel: View {
    let day: PlaceForecast.Day
    let names: SourceNames
    var hours: [ForecastHour] = []
    var place: PlaceForecast.Place? = nil
    var fog: [FogForecast.Mention] = []
    var fogIssued: String? = nil
    var fogCredit: String? = nil
    var normalsSource: String? = nil

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units
    @State private var showsConsensus = false

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if let condition = day.condition { conditionLine(condition) }
            facts
            if let normal = day.normal { normalSection(normal) }
            if !fog.isEmpty { fogSection }
            if !hours.isEmpty, let place { throughTheDay(place) }
            certaintyLine
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 14)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Color(Palette.detail)))
        .sheet(isPresented: $showsConsensus) {
            DayConsensusSheet(day: day, names: names)
                .presentationDetents([.medium, .large])
                .presentationDragIndicator(.visible)
                .presentationBackground(Color(Palette.card))
        }
    }

    /// The day's condition (beta): icon, word and the Beta pill. No accuracy claim.
    private func conditionLine(_ condition: WeatherCondition) -> some View {
        HStack(spacing: 10) {
            HStack(spacing: 10) {
                ConditionIcon(condition: condition, size: 36, cloudPct: DayRowText.iconDetail(hours).cloud,
                              rate: DayRowText.iconDetail(hours).rate)
                Text(verbatim: ConditionText.day(condition))
                    .font(.inter(17, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: String(localized: "Condition: \(ConditionText.day(condition))",
                                                     comment: "VoiceOver, opened day: the day's condition (the Beta button follows)")))
            // Its own element, so VoiceOver can reach the Beta button.
            BetaPill()
        }
    }

    private var facts: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: dynamicTypeSize.isAccessibilitySize ? 400 : 96), spacing: 6)],
                  alignment: .leading, spacing: 6) {
            fact(String(localized: "High"), ValueText.temperature(day.high, in: units.temperature))
            fact(String(localized: "Low"), ValueText.temperature(day.low, in: units.temperature))
            fact(String(localized: "Precipitation"), ValueText.precipitation(day.precipMM, in: units.rain))
            if let snow = DayRowText.amount(day, unit: units.rain).snowText, let mm = day.precipMM, let share = day.snowShare {
                fact(String(localized: "Rain", comment: "Opened day: the rain part of a rain and snow day"),
                     ValueText.precipitation(mm * (1 - share), in: units.rain))
                fact(String(localized: "Snow", comment: "Opened day: the snow part of a rain and snow day, as a rough depth"), snow)
            }
            fact(ValueText.chanceLabel(units.rain), ValueText.percent(day.precipChance))
            if let wind = DayRowText.strongestWind(hours) {
                fact(String(localized: "Wind up to", comment: "Opened day: the strongest wind in the day's hours"),
                     ValueText.wind(wind, in: units.wind))
            }
        }
    }

    /// The 1991 to 2020 normal for the date and how the day compares (owner proposal 6, 29 Nov 2026). Facts, not a
    /// forecast: no Beta pill.
    private func normalSection(_ normal: DayNormal) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            caps(String(localized: "Compared with normal", comment: "Opened day: section on the 1991 to 2020 normal").uppercased())
            LazyVGrid(columns: [GridItem(.adaptive(minimum: dynamicTypeSize.isAccessibilitySize ? 400 : 96), spacing: 6)],
                      alignment: .leading, spacing: 6) {
                fact(String(localized: "Normal high", comment: "Opened day: the 1991 to 2020 normal high for the date"),
                     ValueText.temperature(normal.high, in: units.temperature))
                fact(String(localized: "Normal low", comment: "Opened day: the 1991 to 2020 normal low for the date"),
                     ValueText.temperature(normal.low, in: units.temperature))
            }
            if let line = NormalText.line(day, unit: units.temperature) {
                Text(verbatim: line)
                    .font(.inter(13.5, .semibold, relativeTo: .subheadline))
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let normalsSource {
                Text(verbatim: normalsSource)
                    .font(.inter(11.5, .regular, relativeTo: .caption2))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    /// Environment Canada's own fog or mist sentences for this date, exactly as issued, with who said it and when
    /// (owner proposal 7, 29 Nov 2026). Not our forecast and not checked: credited, no accuracy claim.
    private var fogSection: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 6) {
                Image(systemName: "cloud.fog.fill").font(.system(size: 12, weight: .bold))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .accessibilityHidden(true)
                caps(String(localized: "Fog and mist", comment: "Opened day: section with Environment Canada's fog or mist forecast").uppercased())
            }
            ForEach(fog) { m in
                Text(verbatim: FogText.sentence(m))
                    .font(.inter(14, .semibold, relativeTo: .subheadline))
                    .fixedSize(horizontal: false, vertical: true)
            }
            VStack(alignment: .leading, spacing: 1) {
                if let fogIssued { Text(verbatim: fogIssued) }
                if let fogCredit { Text(verbatim: fogCredit) }
            }
            .font(.inter(11.5, .regular, relativeTo: .caption2))
            .foregroundStyle(Color(Palette.textSecondary))
            .fixedSize(horizontal: false, vertical: true)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Color(Palette.ink).opacity(0.35)))
        .accessibilityElement(children: .combine)
    }

    /// The day's hours from the hour-by-hour data (beta), when it reaches this day.
    private func throughTheDay(_ place: PlaceForecast.Place) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            caps(String(localized: "Through the day").uppercased())
            ScrollView(.horizontal) {
                HStack(spacing: 6) {
                    ForEach(hours) { entry in
                        HourTile(entry: entry, place: place)
                            .frame(width: dynamicTypeSize.isAccessibilitySize ? 100 : 56)
                    }
                }
            }
            .scrollIndicators(.hidden)
        }
    }

    /// One line: the ring with its %, the tier and odds in a few words, and the Consensus button.
    private var certaintyLine: some View {
        let big = dynamicTypeSize.isAccessibilitySize
        let layout = big ? AnyLayout(VStackLayout(alignment: .leading, spacing: 10))
                         : AnyLayout(HStackLayout(alignment: .center, spacing: 10))
        return layout {
            HStack(spacing: 10) {
                CertaintyBadge(day: day)
                VStack(alignment: .leading, spacing: 1) {
                    Text(verbatim: DayRowText.certaintyHead(day))
                        .font(.inter(14, .extraBold, relativeTo: .subheadline))
                    Text(verbatim: DayRowText.certaintyNote(units.temperature))
                        .font(.inter(12, .regular, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(CertaintyText.ringLabel(day))
            if !big { Spacer(minLength: 0) }
            Button { showsConsensus = true } label: {
                HStack(spacing: 6) {
                    Image(uiImage: ConsensusGlyph.image).resizable().scaledToFit().frame(width: 18)
                        .accessibilityHidden(true)
                    Text("Consensus")
                }
                .font(.inter(13.5, .bold, relativeTo: .subheadline))
                .foregroundStyle(Color(Palette.link))
                .padding(.horizontal, 12)
                .frame(minHeight: 36)
                .overlay(Capsule().strokeBorder(Color(Palette.link).opacity(0.5)))
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint(Text("Shows how the sources reached this day's forecast"))
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Color(Palette.ink).opacity(0.35)))
    }

    private func fact(_ label: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(verbatim: label).font(.inter(11.5, .regular, relativeTo: .caption2))
                .foregroundStyle(Color(Palette.textSecondary))
            Text(verbatim: value).font(.inter(15, .extraBold, relativeTo: .subheadline))
                .lineLimit(1).minimumScaleFactor(0.8)
        }
        .padding(.horizontal, 10).padding(.vertical, 8)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 12).fill(Color(Palette.ink).opacity(0.35)))
        .accessibilityElement(children: .combine)
    }
}

/// The full consensus breakdown for one day (canvas breakdown), opened from the day's Consensus button:
/// big ring with %, tier pill, the odds sentence, the 10 dots with their sentence, the source bar and every
/// source with its share.
struct DayConsensusSheet: View {
    let day: PlaceForecast.Day
    let names: SourceNames
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text(verbatim: String(localized: "Consensus for \(ValueText.spokenDate(day.date))",
                                      comment: "Title of the day's consensus breakdown. Value: the date"))
                    .font(.inter(19, .extraBold, relativeTo: .title3))
                    .accessibilityAddTraits(.isHeader)
                    .fixedSize(horizontal: false, vertical: true)
                certaintyBox
                sourcesSection
            }
            .padding(20)
            .padding(.top, 8)
        }
        .foregroundStyle(.white)
    }

    private var certaintyBox: some View {
        let big = dynamicTypeSize.isAccessibilitySize
        let top = big ? AnyLayout(VStackLayout(alignment: .leading, spacing: 10))
                      : AnyLayout(HStackLayout(alignment: .center, spacing: 14))
        return VStack(alignment: .leading, spacing: 12) {
            top {
                BigCertaintyRing(day: day)
                VStack(alignment: .leading, spacing: 4) {
                    TierPill(tier: day.certaintyTier)
                    Text(verbatim: CertaintyText.oddsSentence(day, unit: units.temperature))
                        .font(.inter(14, .regular, relativeTo: .subheadline))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            VStack(alignment: .leading, spacing: 7) {
                capsLabel(String(localized: "What \(ValueText.percent(day.certainty)) looks like").uppercased())
                CertaintyDots(day: day, fill: true)
                Text(verbatim: CertaintyText.dotsSentence(day, unit: units.temperature))
                    .font(.inter(13, .regular, relativeTo: .footnote))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityHidden(true) // the dots say it
            }
            .padding(.top, 10)
            .overlay(alignment: .top) { Rectangle().fill(Color.white.opacity(0.12)).frame(height: 1) }
        }
        .padding(14)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Color(Palette.ink).opacity(0.35)))
    }

    private var sourcesSection: some View {
        let weighted = day.weights.filter { $0.weight > 0 }
        let total = weighted.reduce(0) { $0 + $1.weight }
        return VStack(alignment: .leading, spacing: 8) {
            capsLabel(DayRowText.blendHead(day))
            SourceBar(weights: day.weights, names: names, thickness: 16)
            HStack(spacing: 8) {
                Text("SOURCE").frame(maxWidth: .infinity, alignment: .leading)
                Text("WEIGHT")
            }
            .font(.inter(10.5, .extraBold, relativeTo: .caption2))
            .tracking(0.5)
            .foregroundStyle(Color(Palette.textSecondary))
            .padding(.leading, 20)
            .padding(.top, 4)
            .accessibilityHidden(true)

            VStack(spacing: 0) {
                ForEach(weighted, id: \.id) { item in
                    let share = total > 0 ? item.weight / total : 0
                    HStack(spacing: 8) {
                        RoundedRectangle(cornerRadius: 4).fill(Color(Palette.source(item.id)))
                            .frame(width: 12, height: 12)
                        Text(verbatim: names.name(for: item.id))
                            .font(.inter(13.5, .bold, relativeTo: .subheadline))
                            .frame(maxWidth: .infinity, alignment: .leading)
                        ShareBar(share: share, colour: Palette.source(item.id))
                            .accessibilityHidden(true)
                        Text(verbatim: ValueText.share(share))
                            .font(.inter(12.5, .extraBold, relativeTo: .caption))
                            .monospacedDigit()
                            .frame(minWidth: 34, alignment: .trailing)
                    }
                    .frame(minHeight: 34)
                    .overlay(alignment: .top) { Rectangle().fill(Color.white.opacity(0.08)).frame(height: 1) }
                    .accessibilityElement(children: .combine)
                }
            }
        }
    }
}

/// Small capitals section label used in the day panel and the consensus sheet.
private func capsLabel(_ text: String) -> some View {
    Text(verbatim: text)
        .font(.inter(11.5, .extraBold, relativeTo: .caption2))
        .tracking(0.7)
        .foregroundStyle(Color(Palette.textSecondary))
        .fixedSize(horizontal: false, vertical: true)
        .accessibilityAddTraits(.isHeader)
}

extension DayPanel {
    fileprivate func caps(_ text: String) -> some View { capsLabel(text) }
}

/// Canvas per-source weight bar: 46 x 8 pt, full at the 35% cap (the weighting guardrail).
private struct ShareBar: View {
    let share: Double
    let colour: RGB

    var body: some View {
        ZStack(alignment: .leading) {
            Capsule().fill(Color.white.opacity(0.12))
            Capsule().fill(Color(colour)).frame(width: 46 * min(share / 0.35, 1))
        }
        .frame(width: 46, height: 8)
    }
}

/// Icon and text 5 pt apart, for small caption lines.
private struct TightLabel: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 5) {
            configuration.icon.accessibilityHidden(true)
            configuration.title
        }
    }
}
