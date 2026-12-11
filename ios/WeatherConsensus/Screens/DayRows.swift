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
    @Environment(\.unitChoice) private var units
    @Environment(\.livingSky) private var livingSky
    @ForecastColumns private var wide
    @State private var showsCertaintyInfo = false
    @State private var rowsWidth: CGFloat = 0

    /// Wide (Mac redesign, owner, 4 Dec 2026): the days in two halves side by side under one header, first week on
    /// the left, so the card fills the width and is half as tall. Days stay in reading order down each half.
    static func halves(_ count: Int) -> (first: Range<Int>, second: Range<Int>) {
        let split = (count + 1) / 2
        return (0..<split, split..<count)
    }

    /// Halves only where each is at least as wide as the phone's single list (about 370 pt), so no row gets
    /// tighter than on the phone: the Mac window, not a phone in landscape.
    static let halvesMinWidth: CGFloat = 764
    static func showsHalves(wide: Bool, accessibilitySize: Bool, days: Int, width: CGFloat) -> Bool {
        wide && !accessibilitySize && days > 7 && width >= halvesMinWidth
    }

    var body: some View {
        let clock = now ?? Date.now
        let days = forecast.upcomingDays(at: clock)
        let names = SourceNames(forecast)
        let shareable = !ForecastShareText.days(from: forecast).isEmpty
        // At accessibility sizes the hint goes under the heading, so "14-day forecast" never breaks mid-word.
        let stacked = dynamicTypeSize.isAccessibilitySize
        Card(padding: EdgeInsets(top: 16, leading: 12, bottom: 8, trailing: 12)) {
            VStack(alignment: .leading, spacing: 0) {
                VStack(alignment: .leading, spacing: 3) {
                    HStack(alignment: .center, spacing: 8) {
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
                                    VStack(alignment: .leading, spacing: 12) {
                                        if forecast.place.consensusOnly {
                                            // No station: say why the rings are empty, never a Certainty example.
                                            NoStationInfo(forecast: forecast)
                                        } else {
                                            CertaintyExplainer(forecast: forecast, openConsensus: {
                                                showsCertaintyInfo = false
                                                openConsensus()
                                            }, asCard: false)
                                        }
                                        // Owner rule (10 Dec 2026): explainers sit behind the i, not under the title.
                                        if let last = DayRowText.lastScoredDay(forecast) {
                                            Text(verbatim: CertaintyText.scoredDaysLine(last: last))
                                                .font(.inter(14, .regular, relativeTo: .subheadline))
                                                .foregroundStyle(Color(Palette.textBody))
                                                .fixedSize(horizontal: false, vertical: true)
                                        }
                                    }
                                    .foregroundStyle(.white)
                                    .padding(16)
                                    .frame(idealWidth: 340, maxWidth: 360)
                                    .presentationBackground(Color(Palette.card))
                                    .presentationCompactAdaptation(.popover)
                                }
                            }
                        }
                        Spacer(minLength: 8)
                        if shareable {
                            let shareItem = ForecastShareImage(forecast: forecast, units: units,
                                                               now: clock, livingSky: livingSky)
                            ShareLink(item: shareItem, preview: SharePreview(shareItem.previewTitle)) {
                                Image(systemName: "square.and.arrow.up")
                                    .font(.system(size: 15, weight: .semibold))
                                    .foregroundStyle(Color(Palette.textSecondary))
                                    .frame(width: 44, height: 44)
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(Text(verbatim: ForecastShareText.shareLabel))
                        }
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
                    // The rows' sky conditions are new and not yet scored (to-do #58), as the widgets say.
                    if DayRowText.conditionsAreBeta(days) {
                        HStack(spacing: 8) {
                            Text("Sky conditions", comment: "14-day card: the day rows' condition words and icons, a beta")
                                .font(.inter(12.5, .semibold, relativeTo: .caption))
                                .foregroundStyle(Color(Palette.textSecondary))
                                .fixedSize(horizontal: false, vertical: true)
                            BetaPill()
                        }
                    }
                }
                .padding(.horizontal, 4)
                .padding(.bottom, 12)
                // The rows' width decides whether the days fit in two halves.
                .frame(maxWidth: .infinity, alignment: .leading)
                .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { rowsWidth = $0 }

                if Self.showsHalves(wide: wide, accessibilitySize: stacked, days: days.count, width: rowsWidth) {
                    let halves = Self.halves(days.count)
                    HStack(alignment: .top, spacing: 24) {
                        VStack(spacing: 0) { rows(Array(days[halves.first]), clock: clock, names: names) }
                        VStack(spacing: 0) { rows(Array(days[halves.second]), clock: clock, names: names) }
                    }
                } else {
                    rows(days, clock: clock, names: names)
                }
            }
        }
    }

    @ViewBuilder
    private func rows(_ days: [PlaceForecast.Day], clock: Date, names: SourceNames) -> some View {
        let timeZone = forecast.place.timeZone
        ForEach(days, id: \.date) { day in
            let heading = ValueText.dayHeading(day.date, at: clock, in: timeZone)
            if day.day == 0 {
                DayRow(day: day, names: names, isExpanded: false, heading: heading,
                       issueValuesBeta: day.hasDailyValues && forecast.today?.verified != true)
            } else {
                DayRow(day: day, names: names, isExpanded: expandedDay == day.day, heading: heading,
                       hours: DayRowText.hours(for: day.date, in: forecast.hourlyStrip,
                                               timeZone: timeZone,
                                               now: now),
                       place: forecast.place,
                       fog: forecast.fog?.mentions(on: day.date, now: clock) ?? [],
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

/// One day. Closed, it is the canvas compact row: day and date, precipitation, chance, high over low,
/// chevron, Certainty badge. Scored and future daily rows open a panel. The issue-date row is static.
struct DayRow: View {
    let day: PlaceForecast.Day
    let names: SourceNames
    let isExpanded: Bool
    var heading: String? = nil
    var hours: [ForecastHour] = []
    var place: PlaceForecast.Place? = nil
    /// Environment Canada's fog or mist sentences for this date (its day and its night), as issued.
    var fog: [FogForecast.Mention] = []
    var fogIssued: String? = nil
    var fogCredit: String? = nil
    var normalsSource: String? = nil
    var issueValuesBeta = false
    var toggle: (() -> Void)? = nil

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units
    @ScaledMetric(relativeTo: .body) private var minRowHeight: CGFloat = 62

    private var detail: (cloud: Int?, rate: Double?) { DayRowText.iconDetail(hours) }
    /// No truth station: the badge is an empty ring that says so (to-do #70).
    private var noStation: Bool { place?.consensusOnly ?? false }
    /// No station, or a town blend's unscored day (to-do #71): the same empty ring.
    private var emptyRing: Bool { day.day == 0 || noStation || !day.highScored }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if let toggle {
                Button(action: toggle) {
                    closedRow
                        .frame(minHeight: minRowHeight)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                // One VoiceOver element: the button's own label replaces its children (badge included).
                .accessibilityLabel(spokenLabel)
                .accessibilityValue(isExpanded ? Text("Expanded") : Text("Collapsed"))
                .accessibilityHint(Text("Shows more about this day"))
            } else {
                closedRow
                    .frame(minHeight: minRowHeight)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(Text(verbatim: spokenLabel))
            }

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

    private var spokenLabel: String {
        if day.day == 0 {
            return DayRowText.issueDateLabel(day, heading: heading ?? ValueText.weekday(day.date),
                                             units: units, beta: issueValuesBeta)
        }
        var label = DayRowText.label(day, units: units, noStation: noStation)
        if let heading, heading != ValueText.weekday(day.date) { label = heading + ". " + label }
        if !fog.isEmpty { label += " " + FogText.spoken(fog) }
        return label
    }

    @ViewBuilder
    private var closedRow: some View {
        if dynamicTypeSize.isAccessibilitySize {
            // Largest text: the same values, stacked so nothing truncates.
            VStack(alignment: .leading, spacing: 6) {
                dateLabel
                if let condition = day.condition {
                    HStack(spacing: 8) { ConditionIcon(condition: condition, cloudPct: detail.cloud, rate: detail.rate, sunnyBreaks: day.hasSunnyBreaks); conditionWord(condition) }
                } else if day.day == 0 && !day.hasDailyValues {
                    missingCondition
                }
                HStack(spacing: 10) { rowAmount; chanceOrBeta; if !fog.isEmpty { fogMark } }
                HStack(spacing: 10) { highLow(stacked: true); if toggle != nil { chevron } }
                CertaintyBadge(day: day, noStation: emptyRing)
            }
            .padding(.vertical, 8)
            .padding(.horizontal, 4)
            .frame(maxWidth: .infinity, alignment: .leading)
        } else {
            HStack(spacing: 6) {
                HStack(spacing: 5) {
                    dateLabel.frame(minWidth: 44, alignment: .leading)
                    if day.condition != nil { ConditionIcon(condition: day.condition, cloudPct: detail.cloud, rate: detail.rate, sunnyBreaks: day.hasSunnyBreaks) }
                    // Owner, 10 Dec 2026: Fog belongs beside the condition word ("Cloudy  Fog"), not with the
                    // rain amount. When the two do not fit on one line, Fog falls back under it with the amount.
                    ViewThatFits(in: .horizontal) {
                        VStack(alignment: .leading, spacing: 2) {
                            if let condition = day.condition {
                                HStack(spacing: 8) {
                                    Text(verbatim: ConditionText.day(condition, sunnyBreaks: day.hasSunnyBreaks))
                                        .font(.inter(13, .bold, relativeTo: .footnote))
                                        .lineLimit(1)
                                        .fixedSize()
                                    if !fog.isEmpty { fogMark }
                                }
                            } else if day.day == 0 && !day.hasDailyValues { missingCondition }
                            rowAmount
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            if let condition = day.condition { conditionWord(condition) }
                            else if day.day == 0 && !day.hasDailyValues { missingCondition }
                            HStack(spacing: 8) {
                                rowAmount
                                if !fog.isEmpty { fogMark }
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    chanceOrBeta.frame(minWidth: 34, alignment: .leading)
                    highLow(stacked: false).frame(minWidth: 34, alignment: .trailing)
                    chevron.frame(width: 12).opacity(toggle == nil ? 0 : 1)
                }
                .padding(.vertical, 6)
                .padding(.leading, 4)
                CertaintyBadge(day: day, noStation: emptyRing)
                    .padding(.trailing, 2)
            }
            .monospacedDigit()
        }
    }

    private var missingCondition: some View {
        Text(verbatim: DayRowText.notAvailableYet)
            .font(.inter(13, .bold, relativeTo: .footnote))
            .foregroundStyle(Color(Palette.textSecondary))
            .fixedSize(horizontal: false, vertical: true)
    }

    @ViewBuilder private var rowAmount: some View {
        if day.day != 0 || day.precipMM != nil { precipitation }
    }

    @ViewBuilder private var chanceOrBeta: some View {
        if day.day != 0 { chance }
        else if issueValuesBeta { BetaPill.label }
    }

    private func conditionWord(_ condition: WeatherCondition) -> some View {
        Text(verbatim: ConditionText.day(condition, sunnyBreaks: day.hasSunnyBreaks))
            .font(.inter(13, .bold, relativeTo: .footnote))
            .lineLimit(2)
            .fixedSize(horizontal: false, vertical: true)
    }

    private var dateLabel: some View {
        VStack(alignment: .leading, spacing: 0) {
            // The list keeps weekday names so the columns line up; "Today" and "Tomorrow" are spoken (heading).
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
                Text(verbatim: amount.text).font(font).foregroundStyle(.white)
                Image(systemName: "snowflake").font(.system(size: 9, weight: .bold)).foregroundStyle(.white)
                    .padding(.leading, 3)
                Text(verbatim: snow).font(font).foregroundStyle(.white)
            } else {
                if amount.kind == .snow || amount.kind == .mixed {
                    Image(systemName: "snowflake").font(.system(size: 9, weight: .bold)).foregroundStyle(.white)
                }
                Text(verbatim: amount.text)
                    .font(font)
                    .foregroundStyle(amount.kind == .snow ? Color.white
                                 : amount.kind == .dry || amount.kind == .unknown ? Color(Palette.textBody) : Color(Palette.rain))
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
        let high = Text(verbatim: ValueText.shortTemperature(day.high, in: units.temperature)).foregroundStyle(.white)
        let low = Text(verbatim: ValueText.shortTemperature(day.low, in: units.temperature)).foregroundStyle(Color(Palette.textSecondary))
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

nonisolated extension DayRowText {
    static let notAvailableYet = String(localized: "Not available yet")

    static func issueDateLabel(_ day: PlaceForecast.Day, heading: String, units: UnitChoice, beta: Bool) -> String {
        var parts = [String(localized: "\(heading), \(ValueText.dayMonth(day.date))")]
        if !day.hasDailyValues {
            parts.append(notAvailableYet)
        } else {
            if let condition = day.condition { parts.append(ConditionText.day(condition, sunnyBreaks: day.hasSunnyBreaks)) }
            if let mm = day.precipMM { parts.append(String(localized: "Precipitation \(ValueText.rowPrecipitation(mm, in: units.rain))")) }
            if let high = day.high { parts.append(String(localized: "High \(ValueText.shortTemperature(high, in: units.temperature))")) }
            if let low = day.low { parts.append(String(localized: "Low \(ValueText.shortTemperature(low, in: units.temperature))")) }
            if beta { parts.append(String(localized: "Beta, not scored")) }
        }
        return parts.joined(separator: ". ")
    }

    /// "Wednesday 25 November. Precipitation 21 mm, chance 100%. High 6°, low 2°. Certainty 91 percent, High tier."
    /// The last day with a scored high at a station place whose file leaves later days unscored (a town blend,
    /// to-do #71); nil when every day is scored or none is.
    static func lastScoredDay(_ forecast: PlaceForecast) -> Int? {
        guard !forecast.place.consensusOnly, forecast.days.contains(where: { !$0.highScored }) else { return nil }
        return forecast.days.filter(\.highScored).map(\.day).max()
    }

    static func label(_ day: PlaceForecast.Day, units: UnitChoice = .metric, noStation: Bool = false) -> String {
        let amount = ValueText.rowPrecipitation(day.precipMM, in: units.rain)
        let split = Self.amount(day, unit: units.rain)
        let precipitation = day.precipMM == 0
            ? amount
            : split.snowText.map { snow in
                String(localized: "Rain \(split.text), snow about \(snow.replacingOccurrences(of: "≈", with: ""))",
                       comment: "VoiceOver, day row: a rain and snow day's rain amount and rough snow depth")
            } ?? String(localized: "Precipitation \(amount)",
                        comment: "VoiceOver, day row: precipitation amount")
        let date = day.condition.map { "\(ValueText.spokenDate(day.date)). \(ConditionText.day($0, sunnyBreaks: day.hasSunnyBreaks))" }
            ?? ValueText.spokenDate(day.date)
        return String(localized: "\(date). \(precipitation), chance \(ValueText.percent(day.precipChance)). High \(ValueText.shortTemperature(day.high, in: units.temperature)), low \(ValueText.shortTemperature(day.low, in: units.temperature)). \(CertaintyText.ringLabel(day, noStation: noStation)).",
                      comment: "VoiceOver label for a closed day row: date, precipitation, chance, high, low, Certainty and tier")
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

    private var noStation: Bool { place?.consensusOnly ?? false }
    private var emptyRing: Bool { noStation || !day.highScored }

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
            DayConsensusSheet(day: day, names: names, noStation: noStation)
                .presentationDetents([.medium, .large])
                #if os(iOS)
                .presentationDragIndicator(.visible)
                #endif
                .presentationBackground(Color(Palette.card))
        }
    }

    /// The day's condition (beta): icon, word and the Beta pill. No accuracy claim.
    private func conditionLine(_ condition: WeatherCondition) -> some View {
        HStack(spacing: 10) {
            HStack(spacing: 10) {
                ConditionIcon(condition: condition, size: 36, cloudPct: DayRowText.iconDetail(hours).cloud,
                              rate: DayRowText.iconDetail(hours).rate, sunnyBreaks: day.hasSunnyBreaks)
                Text(verbatim: ConditionText.day(condition, sunnyBreaks: day.hasSunnyBreaks))
                    .font(.inter(17, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: String(localized: "Condition: \(ConditionText.day(condition, sunnyBreaks: day.hasSunnyBreaks))",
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

    /// One line: the ring with its %, the tier and odds in a few words, and the Consensus button. When the words do
    /// not fit beside the button on one line each (narrow screens, larger text), the button moves under them
    /// (owner screenshot, 10 Dec 2026: the note was squeezed into a narrow column).
    private var certaintyLine: some View {
        Group {
            if dynamicTypeSize.isAccessibilitySize {
                stackedCertainty
            } else {
                ViewThatFits(in: .horizontal) {
                    HStack(alignment: .center, spacing: 10) {
                        certaintySummary
                        Spacer(minLength: 0)
                        consensusButton
                    }
                    stackedCertainty
                }
            }
        }
        .padding(12)
        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Color(Palette.ink).opacity(0.35)))
    }

    private var stackedCertainty: some View {
        VStack(alignment: .leading, spacing: 10) {
            certaintySummary
            consensusButton
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var certaintySummary: some View {
        HStack(spacing: 10) {
            CertaintyBadge(day: day, noStation: emptyRing)
            VStack(alignment: .leading, spacing: 1) {
                Text(verbatim: emptyRing ? CertaintyText.noStationHead : DayRowText.certaintyHead(day))
                    .font(.inter(14, .extraBold, relativeTo: .subheadline))
                    .fixedSize(horizontal: false, vertical: true)
                Text(verbatim: noStation ? CertaintyText.noStationNote
                               : emptyRing ? CertaintyText.notScoredNote : DayRowText.certaintyNote(units.temperature))
                    .font(.inter(12, .regular, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(CertaintyText.ringLabel(day, noStation: noStation))
    }

    private var consensusButton: some View {
        Button { showsConsensus = true } label: {
            HStack(spacing: 6) {
                // The brand logo in its own colours (owner, 10 Dec 2026), not the one-colour tab glyph.
                BrandCircles().frame(width: 22, height: 22)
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

    private func fact(_ label: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            // A one-word label ("Precipitation") shrinks a little rather than break mid-word at large text sizes.
            Text(verbatim: label).font(.inter(11.5, .regular, relativeTo: .caption2))
                .foregroundStyle(Color(Palette.textSecondary))
                .lineLimit(label.contains(" ") ? nil : 1)
                .minimumScaleFactor(label.contains(" ") ? 1 : 0.7)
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
    /// No truth station (to-do #70): the empty ring and why, and the models as a plain average, with no weight bars
    /// (weights are hidden where no station sets them, as on the widgets).
    var noStation = false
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
                if noStation || !day.highScored {
                    noStationBox
                    modelsSection
                } else {
                    certaintyBox
                    sourcesSection
                }
                if let spread = DaySourceSpread(day: day) {
                    DaySourcesCard(spread: spread, names: names)
                }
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

    private var noStationBox: some View {
        let big = dynamicTypeSize.isAccessibilitySize
        let top = big ? AnyLayout(VStackLayout(alignment: .leading, spacing: 10))
                      : AnyLayout(HStackLayout(alignment: .center, spacing: 14))
        return top {
            BigCertaintyRing(day: day, noStation: true)
            VStack(alignment: .leading, spacing: 4) {
                Text(verbatim: CertaintyText.noStationHead)
                    .font(.inter(15, .extraBold, relativeTo: .subheadline))
                Text(verbatim: noStation ? NoStationText.certaintyWhy : CertaintyText.notScoredWhy)
                    .font(.inter(14, .regular, relativeTo: .subheadline))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Color(Palette.ink).opacity(0.35)))
    }

    /// The models that went into the day, each once, with no weights.
    private var modelsSection: some View {
        let models = day.weights.filter { $0.weight > 0 && $0.id != "normal" }
        return VStack(alignment: .leading, spacing: 8) {
            capsLabel(NoStationText.modelsHead(models.count))
            Text(verbatim: noStation ? NoStationText.plainAverage : NoStationText.plainAverageAhead)
                .font(.inter(13, .regular, relativeTo: .footnote))
                .foregroundStyle(Color(Palette.textBody))
                .fixedSize(horizontal: false, vertical: true)
            VStack(spacing: 0) {
                ForEach(models, id: \.id) { item in
                    HStack(spacing: 8) {
                        RoundedRectangle(cornerRadius: 4).fill(Color(Palette.source(item.id)))
                            .frame(width: 12, height: 12)
                            .accessibilityHidden(true)
                        Text(verbatim: names.name(for: item.id))
                            .font(.inter(13.5, .bold, relativeTo: .subheadline))
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(minHeight: 34)
                    .overlay(alignment: .top) { Rectangle().fill(Color.white.opacity(0.08)).frame(height: 1) }
                }
            }
        }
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

/// What each deterministic source says for one day: rain spread, frost count, and raw values.
/// Shown in `DayConsensusSheet` only when `bySource` has at least two sources.
nonisolated struct DaySourceSpread: Equatable, Sendable {
    static let minSources = 2
    static let wetThresholdMM = 1.0
    static let frostThresholdC = 2.0
    static let minStripScaleMM = 5.0

    nonisolated struct RainMark: Equatable, Sendable, Identifiable {
        let id: String
        let mm: Double
    }

    let sources: [PlaceForecast.SourceValues]
    /// Consensus precipitation amount from the day, mm (for the white diamond on the rain strip).
    let consensusPrecipMM: Double?

    /// Nil when the day has no `bySource` or fewer than two sources.
    init?(day: PlaceForecast.Day) {
        guard let list = day.bySource, list.count >= Self.minSources else { return nil }
        self.sources = list
        self.consensusPrecipMM = day.precipMM.map { max(0, $0) }
    }

    /// Sources that reported a precipitation amount, in source order, floored at 0.
    var rainMarks: [RainMark] {
        sources.compactMap { item in
            guard let mm = item.precipMM else { return nil }
            return RainMark(id: item.id, mm: max(0, mm))
        }
    }

    var rainTotal: Int { rainMarks.count }
    var wetCount: Int { rainMarks.filter { $0.mm >= Self.wetThresholdMM }.count }
    var minRainMM: Double? { rainMarks.map(\.mm).min() }
    var maxRainMM: Double? { rainMarks.map(\.mm).max() }

    /// Right edge of the rain strip: the largest source amount (or consensus if larger), at least 5 mm.
    var rainScaleMaxMM: Double {
        max(Self.minStripScaleMM, maxRainMM ?? 0, consensusPrecipMM ?? 0)
    }

    /// Horizontal position on the rain strip, 0 to 1.
    func rainFraction(for mm: Double) -> Double {
        min(1, max(0, mm / rainScaleMaxMM))
    }

    /// Sources that reported a low temperature.
    var lows: [Double] { sources.compactMap(\.low) }
    var lowTotal: Int { lows.count }
    /// Sources with a low at or below 2 deg C (35.6 deg F), inclusive.
    var frostCount: Int { lows.filter { $0 <= Self.frostThresholdC }.count }
    var showsFrost: Bool { frostCount > 0 }

    static let rawNumbersNote = String(
        localized: "These are each source's own numbers before our habit fix, so they can differ from the consensus.",
        comment: "Day consensus sheet: explains that individual source numbers are raw model outputs before bias correction"
    )

    static func wetThresholdText(_ unit: RainUnit) -> String {
        switch unit {
        case .millimetres: "1\u{00A0}mm"
        case .inches: "0.04\u{00A0}in"
        }
    }

    /// "7 of 9 sources say wet (1 mm or more)" (or 0.04 in in inches). Nil when no source has rain data.
    func rainCountText(unit: RainUnit) -> String? {
        guard rainTotal > 0 else { return nil }
        let threshold = Self.wetThresholdText(unit)
        if rainTotal == 1 {
            return String(localized: "\(wetCount) of 1 source says wet (\(threshold) or more)",
                          comment: "Day consensus sheet: wet source count when 1 source reported rain. Values: count, threshold (1mm or 0.04in)")
        }
        return String(localized: "\(wetCount) of \(rainTotal) sources say wet (\(threshold) or more)",
                      comment: "Day consensus sheet: wet source count. Values: wet count, source count, threshold (1mm or 0.04in)")
    }

    private static func rangeNumber(_ mm: Double, in unit: RainUnit) -> String {
        switch unit {
        case .millimetres:
            let tenths = (mm * 10).rounded() / 10
            return (tenths == 0 ? 0 : tenths).formatted(.number.precision(.fractionLength(0...1)))
        case .inches:
            if mm == 0 { return "0" }
            let hundredths = Int((mm / 25.4 * 100).rounded())
            if hundredths == 0 { return "<0.01" }
            return (Double(hundredths) / 100).formatted(.number.precision(.fractionLength(2)))
        }
    }

    /// "0.4 to 18 mm" or "0.02 to 0.71 in" (a single value such as "0 mm" when min and max match).
    func rainRangeText(unit: RainUnit) -> String? {
        guard let minMM = minRainMM, let maxMM = maxRainMM else { return nil }
        let low = Self.rangeNumber(minMM, in: unit)
        let high = Self.rangeNumber(maxMM, in: unit)
        let symbol = unit == .millimetres ? "mm" : "in"
        if low == high {
            return "\(low)\u{00A0}\(symbol)"
        }
        return String(localized: "\(low) to \(high)\u{00A0}\(symbol)",
                      comment: "Day consensus sheet: lowest to highest source precipitation amount. Values: min, max, unit (mm or in)")
    }

    /// Right-end axis label for the rain strip ("18 mm", "5 mm", "0.71 in", "0.20 in").
    func rainScaleMaxText(unit: RainUnit) -> String {
        let symbol = unit == .millimetres ? "mm" : "in"
        return "\(Self.rangeNumber(rainScaleMaxMM, in: unit))\u{00A0}\(symbol)"
    }

    /// Combined line under the rain strip: "7 of 9 sources say wet (1 mm or more) · 0.4 to 18 mm".
    func rainSummaryLine(unit: RainUnit) -> String? {
        guard let count = rainCountText(unit: unit), let range = rainRangeText(unit: unit) else { return nil }
        return "\(count) · \(range)"
    }

    /// One VoiceOver label for the rain strip: count, range and our consensus amount.
    func rainStripLabel(unit: RainUnit) -> String {
        guard let count = rainCountText(unit: unit), let range = rainRangeText(unit: unit) else {
            return String(localized: "No source precipitation values",
                          comment: "VoiceOver, day consensus sheet: rain strip when no source has a precipitation value")
        }
        if let consensus = consensusPrecipMM {
            let ourAmount = ValueText.precipitation(consensus, in: unit)
            return String(localized: "\(count). Range \(range). Consensus \(ourAmount).",
                          comment: "VoiceOver, day consensus sheet: rain strip with wet count, source range and consensus amount")
        }
        return String(localized: "\(count). Range \(range).",
                      comment: "VoiceOver, day consensus sheet: rain strip with wet count and source range when consensus amount is missing")
    }

    static func frostThresholdText(_ unit: TemperatureUnit) -> String {
        unit == .celsius ? "2\u{00A0}°C" : "35.6\u{00A0}°F"
    }

    /// "Frost possible: 5 of 9 sources at or below 2 °C" (or 35.6 °F). Nil when no source is at or below 2 °C.
    func frostLine(unit: TemperatureUnit) -> String? {
        guard showsFrost else { return nil }
        let threshold = Self.frostThresholdText(unit)
        if lowTotal == 1 {
            return String(localized: "Frost possible: \(frostCount) of 1 source at or below \(threshold)",
                          comment: "Day consensus sheet: frost count when 1 source reported a low at or below the frost threshold")
        }
        return String(localized: "Frost possible: \(frostCount) of \(lowTotal) sources at or below \(threshold)",
                      comment: "Day consensus sheet: frost count when at least one source is at or below the frost threshold")
    }

    static func frostNote(unit: TemperatureUnit) -> String {
        switch unit {
        case .celsius:
            String(localized: "Models give air temperature at about 1.5\u{00A0}m. On clear, calm nights the ground can be 2 to 3\u{00A0}°C colder, so 2\u{00A0}°C in the air can mean frost on the ground.",
                   comment: "Day consensus sheet: explains why an air temperature near 2°C can still bring ground frost")
        case .fahrenheit:
            String(localized: "Models give air temperature at about 5\u{00A0}ft. On clear, calm nights the ground can be 3.6 to 5.4\u{00A0}°F colder, so 35.6\u{00A0}°F in the air can mean frost on the ground.",
                   comment: "Day consensus sheet: explains why an air temperature near 35.6°F can still bring ground frost")
        }
    }

    static func sourceRowLabel(name: String, item: PlaceForecast.SourceValues, units: UnitChoice) -> String {
        let high = ValueText.temperature(item.high, in: units.temperature)
        let low = ValueText.temperature(item.low, in: units.temperature)
        let rain = ValueText.precipitation(item.precipMM, in: units.rain)
        return String(localized: "\(name): high \(high), low \(low), precipitation \(rain)",
                      comment: "VoiceOver, day consensus sheet: one source's raw high, low and precipitation")
    }
}

/// "What each source says" card in `DayConsensusSheet`: rain spread strip, frost call when applicable,
/// habit-fix note, and a plain list of each source's raw high, low and rain.
private struct DaySourcesCard: View {
    let spread: DaySourceSpread
    let names: SourceNames

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            // Owner rule (10 Dec 2026): no explainer text under a title; the notes sit behind an i.
            HStack(alignment: .center, spacing: 4) {
                Text("What each source says", comment: "Day consensus sheet: card showing each source's raw forecast values")
                    .font(.inter(16, .extraBold, relativeTo: .headline))
                    .accessibilityAddTraits(.isHeader)
                    .fixedSize(horizontal: false, vertical: true)
                infoButton
                Spacer(minLength: 0)
            }

            if !spread.rainMarks.isEmpty {
                rainSection
            }

            if let frostLine = spread.frostLine(unit: units.temperature) {
                frostSection(frostLine)
            }

            sourcesList
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Color(Palette.ink).opacity(0.35)))
    }

    @State private var showsInfo = false

    private var infoButton: some View {
        Button { showsInfo = true } label: {
            Image(systemName: "info.circle")
                .font(.system(size: 15, weight: .semibold))
                .foregroundStyle(Color(Palette.textSecondary))
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .padding(.vertical, -12)
        .accessibilityLabel(Text("About these numbers", comment: "VoiceOver, day consensus sheet: the i button beside What each source says"))
        .popover(isPresented: $showsInfo) {
            VStack(alignment: .leading, spacing: 8) {
                Text("What each source says", comment: "Day consensus sheet: card showing each source's raw forecast values")
                    .font(.inter(17, .extraBold, relativeTo: .headline))
                    .accessibilityAddTraits(.isHeader)
                Text(verbatim: DaySourceSpread.rawNumbersNote)
                    .font(.inter(15, .regular, relativeTo: .body))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
                if spread.frostLine(unit: units.temperature) != nil {
                    Text(verbatim: DaySourceSpread.frostNote(unit: units.temperature))
                        .font(.inter(15, .regular, relativeTo: .body))
                        .foregroundStyle(Color(Palette.textBody))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .foregroundStyle(.white)
            .padding(16)
            .frame(idealWidth: 300, maxWidth: 340, alignment: .leading)
            .presentationBackground(Color(Palette.card))
            .presentationCompactAdaptation(.popover)
        }
    }

    private var rainSection: some View {
        let big = dynamicTypeSize.isAccessibilitySize
        let headerLayout = big
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4))
            : AnyLayout(HStackLayout(alignment: .firstTextBaseline, spacing: 8))
        return VStack(alignment: .leading, spacing: 6) {
            headerLayout {
                Text("Precipitation", comment: "Day consensus sheet: precipitation spread heading (rain plus melted snow)")
                    .font(.inter(13.5, .bold, relativeTo: .subheadline))
                if !big { Spacer(minLength: 4) }
                if let consensus = spread.consensusPrecipMM {
                    HStack(spacing: 5) {
                        Rectangle()
                            .fill(Color.white)
                            .frame(width: 6, height: 6)
                            .rotationEffect(.degrees(45))
                        Text(verbatim: String(localized: "Consensus \(ValueText.precipitation(consensus, in: units.rain))",
                                              comment: "Day consensus sheet: legend for the white diamond on the rain strip"))
                            .font(.inter(12, .semibold, relativeTo: .caption))
                            .foregroundStyle(Color(Palette.textSecondary))
                            .monospacedDigit()
                    }
                }
            }
            .accessibilityHidden(true)

            RainSpreadStrip(spread: spread)

            if let summary = spread.rainSummaryLine(unit: units.rain) {
                Text(verbatim: summary)
                    .font(.inter(12.5, .semibold, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textBody))
                    .monospacedDigit()
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityHidden(true) // the strip's VoiceOver label reads count, range and consensus
            }
        }
    }

    private func frostSection(_ headline: String) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Image(systemName: "snowflake")
                    .font(.system(size: 12, weight: .bold))
                    .foregroundStyle(Color(Palette.rain))
                    .accessibilityHidden(true)
                Text(verbatim: headline)
                    .font(.inter(13.5, .bold, relativeTo: .subheadline))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(.top, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .overlay(alignment: .top) { Rectangle().fill(Color.white.opacity(0.12)).frame(height: 1) }
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder
    private var sourcesList: some View {
        VStack(alignment: .leading, spacing: 6) {
            if dynamicTypeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(spread.sources) { item in
                        let name = names.name(for: item.id)
                        let high = ValueText.temperature(item.high, in: units.temperature)
                        let low = ValueText.temperature(item.low, in: units.temperature)
                        let rain = ValueText.precipitation(item.precipMM, in: units.rain)
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(spacing: 8) {
                                Circle().fill(Color(Palette.source(item.id))).frame(width: 9, height: 9)
                                    .accessibilityHidden(true)
                                Text(verbatim: name)
                                    .font(.inter(13, .bold, relativeTo: .footnote))
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                            Text(verbatim: String(localized: "High \(high) · Low \(low) · Precip. \(rain)",
                                                  comment: "Day consensus sheet, largest text: one source's high, low and rain"))
                                .font(.inter(12.5, .regular, relativeTo: .caption))
                                .foregroundStyle(Color(Palette.textSecondary))
                                .monospacedDigit()
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        .accessibilityElement(children: .ignore)
                        .accessibilityLabel(Text(verbatim: DaySourceSpread.sourceRowLabel(name: name, item: item, units: units)))
                    }
                }
            } else {
                Grid(alignment: .leading, horizontalSpacing: 8, verticalSpacing: 6) {
                    GridRow {
                        Color.clear.frame(width: 9, height: 1)
                        Text("Source", comment: "Day consensus sheet: source name column heading")
                            .gridColumnAlignment(.leading)
                        Text("High")
                            .gridColumnAlignment(.trailing)
                        Text("Low")
                            .gridColumnAlignment(.trailing)
                        Text("Precip.", comment: "Day consensus sheet: column heading for each source's precipitation (rain plus melted snow)")
                            .gridColumnAlignment(.trailing)
                    }
                    .font(.inter(11, .semibold, relativeTo: .caption2))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .accessibilityHidden(true)

                    ForEach(spread.sources) { item in
                        let name = names.name(for: item.id)
                        GridRow {
                            Circle().fill(Color(Palette.source(item.id))).frame(width: 9, height: 9)
                                .accessibilityHidden(true)
                            Text(verbatim: name)
                                .lineLimit(1)
                                .minimumScaleFactor(0.8)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            Text(verbatim: ValueText.temperature(item.high, in: units.temperature))
                                .fixedSize(horizontal: true, vertical: false)
                            Text(verbatim: ValueText.temperature(item.low, in: units.temperature))
                                .foregroundStyle(Color(Palette.textSecondary))
                                .fixedSize(horizontal: true, vertical: false)
                            Text(verbatim: ValueText.precipitation(item.precipMM, in: units.rain))
                                .fixedSize(horizontal: true, vertical: false)
                        }
                        .font(.inter(12.5, .regular, relativeTo: .caption))
                        .accessibilityElement(children: .combine)
                        .accessibilityLabel(Text(verbatim: DaySourceSpread.sourceRowLabel(name: name, item: item, units: units)))
                    }
                }
                .monospacedDigit()
            }
        }
        .padding(.top, 10)
        .overlay(alignment: .top) { Rectangle().fill(Color.white.opacity(0.12)).frame(height: 1) }
    }
}

/// Horizontal strip from 0 to `spread.rainScaleMaxMM` (at least 5 mm): one short vertical tick per source
/// in its colour, and a white diamond for our consensus amount.
private struct RainSpreadStrip: View {
    let spread: DaySourceSpread
    @Environment(\.unitChoice) private var units
    @Environment(\.colorSchemeContrast) private var contrast

    var body: some View {
        VStack(spacing: 4) {
            GeometryReader { proxy in
                let inset: CGFloat = 7
                let usable = max(proxy.size.width - inset * 2, 0)
                ZStack(alignment: .leading) {
                    Color.clear.frame(width: proxy.size.width, height: 24)
                    Capsule()
                        .fill(Color.white.opacity(contrast == .increased ? 0.28 : 0.14))
                        .frame(width: usable, height: 6)
                        .offset(x: inset)
                    ForEach(spread.rainMarks) { mark in
                        let x = inset + usable * CGFloat(spread.rainFraction(for: mark.mm))
                        RoundedRectangle(cornerRadius: 1.5, style: .continuous)
                            .fill(Color(Palette.source(mark.id)))
                            .frame(width: 3, height: 16)
                            .offset(x: x - 1.5)
                    }
                    if let consensus = spread.consensusPrecipMM {
                        let x = inset + usable * CGFloat(spread.rainFraction(for: consensus))
                        Rectangle()
                            .fill(Color.white)
                            .overlay(Rectangle().stroke(Color(Palette.cardInner), lineWidth: 1))
                            .frame(width: 9, height: 9)
                            .rotationEffect(.degrees(45))
                            .offset(x: x - 4.5)
                    }
                }
            }
            .frame(height: 24)

            HStack {
                Text(verbatim: "0")
                Spacer()
                Text(verbatim: spread.rainScaleMaxText(unit: units.rain))
            }
            .font(.inter(10.5, .semibold, relativeTo: .caption2))
            .foregroundStyle(Color(Palette.textSecondary))
            .monospacedDigit()
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spread.rainStripLabel(unit: units.rain)))
    }
}

#if DEBUG
#Preview("Day consensus sheet, SAMPLE wet and frosty") {
    let sources: [PlaceForecast.Source] = [
        .init(id: "ukmo_seamless", label: "UK Met Office"),
        .init(id: "ecmwf_ifs", label: "ECMWF IFS"),
        .init(id: "gem_seamless", label: "ECCC GEM"),
        .init(id: "icon_seamless", label: "DWD ICON"),
        .init(id: "ecmwf_aifs025_single", label: "ECMWF AIFS"),
        .init(id: "gfs_seamless", label: "NOAA GFS"),
        .init(id: "jma_seamless", label: "JMA"),
        .init(id: "cma_grapes_global", label: "CMA"),
        .init(id: "meteofrance_seamless", label: "Météo-France"),
    ]
    let bySource: [PlaceForecast.SourceValues] = [
        .init(id: "ukmo_seamless", high: 5.4, low: 1.2, precipMM: 12.4),
        .init(id: "ecmwf_ifs", high: 5.8, low: 0.6, precipMM: 9.8),
        .init(id: "gem_seamless", high: 4.9, low: -0.4, precipMM: 18.0),
        .init(id: "icon_seamless", high: 6.1, low: 2.0, precipMM: 7.5),
        .init(id: "ecmwf_aifs025_single", high: 5.5, low: 1.8, precipMM: 11.2),
        .init(id: "gfs_seamless", high: 6.4, low: 2.8, precipMM: 4.6),
        .init(id: "jma_seamless", high: 5.2, low: 2.4, precipMM: 2.1),
        .init(id: "cma_grapes_global", high: 6.0, low: 3.1, precipMM: 0.4),
        .init(id: "meteofrance_seamless", high: 5.7, low: 2.6, precipMM: 0.8),
    ]
    let weights: [PlaceForecast.Weight] = [
        .init(id: "ukmo_seamless", weight: 0.165),
        .init(id: "ecmwf_aifs025_single", weight: 0.149),
        .init(id: "icon_seamless", weight: 0.145),
        .init(id: "gem_seamless", weight: 0.144),
        .init(id: "ecmwf_ifs", weight: 0.102),
        .init(id: "meteofrance_seamless", weight: 0.093),
        .init(id: "gfs_seamless", weight: 0.089),
        .init(id: "jma_seamless", weight: 0.068),
        .init(id: "cma_grapes_global", weight: 0.045),
    ]
    let day = PlaceForecast.Day(
        day: 2,
        date: LocalDate("2026-12-12")!,
        high: 5.6,
        low: 1.4,
        precipMM: 8.2,
        precipChance: 78,
        certainty: 84,
        tier: "High",
        weights: weights,
        conditionRaw: "rain",
        bySource: bySource
    )
    DayConsensusSheet(day: day, names: SourceNames(sources: sources, placeName: "SAMPLE Kitimat"))
        .background(Color(Palette.card))
}
#endif
