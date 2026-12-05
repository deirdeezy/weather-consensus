import SwiftUI
import WidgetKit

struct WidgetSky: View {
    let entry: WidgetForecast

    var body: some View {
        if !entry.layout.accessory {
            // More sky through the scrim at night than by day, readable on both (to-do #85, `WidgetGlass`).
            SkyView(style: entry.sky, staticSky: true)
                .overlay(Color(WidgetGlass.scrim).opacity(WidgetGlass.scrimOpacity(entry.sky.time)))
        }
    }
}

struct WidgetFace: View {
    let entry: WidgetForecast
    @Environment(\.widgetRenderingMode) private var mode
    @Environment(\.showsWidgetContainerBackground) private var showsBackground

    private var fullColor: Bool { mode == .fullColor && showsBackground }
    private var primaryInk: Color { fullColor ? .white : .primary }
    private var tall: Bool { entry.layout == .portrait }
    /// Hourly and Daily titles and icons: warm yellow, so they stand out from the white values (to-do #87).
    private var accentInk: Color { fullColor ? Color(WidgetGlass.accent) : .primary }
    private var secondaryInk: Color { fullColor ? Color(Palette.textBody) : .primary }

    var body: some View {
        switch entry.layout {
        #if os(iOS)
        case .inline: inline
        case .circular: circular
        case .rectangular: rectangular
        #endif
        default:
            home
                .foregroundStyle(primaryInk)
                .padding(entry.layout == .small ? 12 : 13)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        }
    }

    private var extrema: String {
        // Only the values there are: never "H 6°  L –".
        let range = [entry.high.map { "H " + entry.temp($0) }, entry.low.map { "L " + entry.temp($0) }]
            .compactMap { $0 }.joined(separator: "  ")
        return entry.extremaSoFar ? range + " so far" : range
    }

    private var credit: String {
        guard let count = entry.modelCount, count > 0 else { return "Adaptive Consensus™ · via Open-Meteo.com" }
        return "Adaptive Consensus™ · \(count) \(count == 1 ? "model" : "models") via Open-Meteo.com"
    }

    private func label(_ value: String, _ size: CGFloat, _ weight: AppFont.Weight = .medium) -> some View {
        Text(verbatim: value).font(.inter(size, weight)).lineLimit(1).minimumScaleFactor(0.78)
    }

    private var beta: some View {
        label("Beta", 9, .bold)
            .padding(.horizontal, 4).padding(.vertical, 1)
            .background(.primary.opacity(0.17), in: Capsule())
            .fixedSize()
    }

    // MARK: Home Screen and desktop (redesign, owner, 4 Dec 2026)
    // The place and the reading lead, large, as on the app's Now card: place name with its pin, the temperature
    // big, the condition with its icon. Every Beta mark, the Certainty-only-where-scored rule and the no-dash
    // rule (to-do #75, #81) are unchanged; only the arrangement and type sizes are new.

    /// The pin and the place name, as on the app's place pill.
    private func placeLine(_ size: CGFloat) -> some View {
        HStack(spacing: 3) {
            Image(systemName: "mappin")
                .font(.system(size: size * 0.72, weight: .bold))
                .accessibilityHidden(true)
            label(entry.name, size, .extraBold)
        }
    }

    /// "Updated <1 h ago": smaller and dimmer than the place (to-do #87), still 4.5:1 on the scrim (`CardFillTests`).
    private var ageLabel: some View {
        label(entry.age, 10.5, .medium).foregroundStyle(fullColor ? Color(Palette.textSecondary) : .secondary)
    }

    /// Line 1: the place on the left, the age right-aligned on the same line, or under the place where it will not fit.
    private func topLine(_ size: CGFloat, ageBelow: Bool = false) -> some View {
        Group {
            if ageBelow {
                VStack(alignment: .leading, spacing: 0) { placeLine(size); ageLabel }
            } else {
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    placeLine(size).layoutPriority(1)
                    Spacer(minLength: 4)
                    ageLabel
                }
            }
        }
    }

    /// Line 2: condition icon, the big temperature, then the condition word over "H 5°  L 1°", one Beta for the row.
    @ViewBuilder private func readingRow(temp: CGFloat, art: CGFloat, word: CGFloat, range: CGFloat, showRange: Bool = true) -> some View {
        let showWord = entry.condition != nil && entry.alert == nil && entry.checkNote == nil
        let showBeta = entry.currentBeta || showWord
        HStack(alignment: .center, spacing: 5) {
            conditionArt(art)
            if entry.current != nil { bigTemperature(temp) }
            VStack(alignment: .leading, spacing: 1) {
                if showWord, let c = entry.condition {
                    HStack(spacing: 3) { label(ConditionText.day(c), word, .semibold); if showBeta { beta } }
                }
                if showRange {
                    HStack(spacing: 3) { label(extrema, range, .semibold); if showBeta && !showWord { beta } }
                } else if showBeta && !showWord { beta }
            }
        }
    }

    /// A warning, and the not-checked note, under the reading row.
    @ViewBuilder private var warnings: some View {
        if let event = entry.alert { banner(event) }
        if let note = entry.checkNote { notChecked(note) }
    }

    /// The temperature now, large. Only called when there is one (`entry.current`); never a dash.
    private func bigTemperature(_ size: CGFloat) -> some View {
        Text(verbatim: entry.temp(entry.current))
            .font(.inter(size, .bold))
            .tracking(-size * 0.04)
            .lineLimit(1)
            .minimumScaleFactor(0.6)
            .widgetAccentable()
    }

    /// Warning, then the not-checked note, then the condition: the same order as before.
    @ViewBuilder private func statusLine(conditionIcon: Bool) -> some View {
        if let event = entry.alert { banner(event) }
        else if let note = entry.checkNote { notChecked(note) }
        else if let c = entry.condition { condition(c, icon: conditionIcon) }
    }

    /// The big condition icon beside the reading, when the condition is shown (never beside a warning).
    @ViewBuilder private func conditionArt(_ size: CGFloat) -> some View {
        if let c = entry.condition, entry.alert == nil, entry.checkNote == nil {
            ConditionIcon(condition: c, night: entry.night, size: size)
        }
    }

    @ViewBuilder private var home: some View {
        if entry.freshness == nil {
            VStack(alignment: .leading, spacing: 6) {
                placeLine(17)
                Text(entry.isPoint ? "Choose a published place in the widget settings." : "Forecast unavailable")
                    .font(.inter(13))
                Spacer(minLength: 0)
                label(entry.age, 11, .semibold)
            }
        } else if entry.layout == .small {
            small
        } else if entry.layout == .medium && (entry.hasNow || entry.alert != nil || entry.checkNote != nil) {
            medium
        } else {
            tallLayout
        }
    }

    private var small: some View {
        // A warning and its note need the height: the reading gets smaller and H/L gives way, as before.
        let crowded = entry.alert != nil || entry.checkNote != nil
        return VStack(alignment: .leading, spacing: 3) {
            topLine(16, ageBelow: true)
            if let lead = entry.leadDay {
                leadDay(lead).padding(.top, 4)
            } else if entry.hasNow {
                readingRow(temp: crowded ? 28 : 34, art: crowded ? 18 : 20, word: 11, range: 10.5,
                           showRange: entry.alert == nil || entry.checkNote == nil)
            }
            Spacer(minLength: 3)
            VStack(alignment: .leading, spacing: 3) {
                warnings
                label("Open-Meteo.com", 9.5).foregroundStyle(secondaryInk)
            }
        }
    }

    /// The reading on the left, the next four days on the right; the credit across the bottom.
    private var medium: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .top, spacing: 10) {
                VStack(alignment: .leading, spacing: 4) {
                    topLine(16, ageBelow: true)
                    if entry.hasNow {
                        readingRow(temp: entry.alert == nil ? 34 : 28, art: 20, word: 11, range: 10.5,
                                   showRange: entry.alert == nil || entry.checkNote == nil)
                    } else if entry.alert == nil && entry.checkNote == nil, let c = entry.condition {
                        condition(c, icon: false)
                    }
                    warnings
                    Spacer(minLength: 0)
                }
                .frame(width: 132, alignment: .leading)
                .frame(maxHeight: .infinity, alignment: .topLeading)
                VStack(spacing: 4) {
                    if !entry.days.isEmpty { dayPanel }
                    if let certainty = entry.todayCertainty { certaintyDots(certainty) }
                }
            }
            creditLink
        }
    }

    /// Large, two-week and Mac extra large: a header with the place and the reading, then the panels.
    private var tallLayout: some View {
        VStack(alignment: .leading, spacing: tall ? 8 : 6) {
            if entry.hasNow || entry.alert != nil || entry.checkNote != nil || entry.condition != nil {
                header
            } else {
                // No right-now values (to-do #75): the place and age only, never dashes.
                HStack {
                    placeLine(tall ? 22 : 19).layoutPriority(1)
                    Spacer(minLength: 4)
                    label(entry.age, 11, .semibold).layoutPriority(1)
                }
            }
            if let certainty = entry.todayCertainty { certaintyDots(certainty) }
            if entry.layout.hours > 0 && !entry.hours.isEmpty { hourPanel }
            if !entry.days.isEmpty { dayPanel }
            // A two-week panel takes the spare height itself.
            if !(tall || entry.layout == .large && entry.days.count > 7) { Spacer(minLength: 0) }
            if !entry.weights.isEmpty && fullColor {
                HStack(spacing: 5) {
                    label("High blend", 9)
                    GeometryReader { proxy in
                        let total = entry.weights.reduce(0) { $0 + max(0, $1.weight) }
                        HStack(spacing: 0) {
                            ForEach(entry.weights, id: \.id) { w in
                                Color(Palette.source(w.id)).frame(width: total > 0 ? proxy.size.width * max(0, w.weight) / total : 0)
                            }
                        }.clipShape(Capsule())
                    }.frame(height: 4)
                }
            }
            creditLink
        }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: tall ? 6 : 4) {
            topLine(tall ? 22 : 19)
            if entry.hasNow {
                readingRow(temp: tall ? 50 : 44, art: tall ? 40 : 34, word: tall ? 15 : 14, range: tall ? 13 : 12)
            } else if entry.alert == nil, entry.checkNote == nil, let c = entry.condition {
                condition(c, icon: true)
            }
            warnings
        }
    }

    private func certaintyDots(_ certainty: Int) -> some View {
        HStack(spacing: 3) {
            label("Certainty", 9)
            ForEach(0..<10) { i in
                Circle().fill(i < CertaintyText.filledDots(certainty) ? primaryInk : primaryInk.opacity(0.25))
                    .frame(width: 5, height: 5)
            }
            label(ValueText.percent(certainty), 10)
        }
    }

    private var creditLink: some View {
        Link(destination: URL(string: "https://open-meteo.com/")!) {
            label(credit, 10, .medium).foregroundStyle(secondaryInk)
        }
        #if os(macOS)
        .buttonStyle(.plain)
        #endif
    }

    /// The small widget where there are no right-now values: the next day, as the daily panel shows it.
    private func leadDay(_ item: WidgetDay) -> some View {
        let d = item.day
        return VStack(alignment: .leading, spacing: 1) {
            label(ValueText.dayHeading(d.date, at: entry.date, in: entry.zone), 13, .bold)
            HStack(spacing: 5) {
                label("\(entry.temp(d.high)) / \(entry.temp(d.low))", 26, .extraBold).widgetAccentable()
                if entry.modelAverageBeta || item.issueValuesBeta { beta }
            }
            label(DayRowText.amount(d, unit: entry.units.rain).text, 12)
        }
        .accessibilityElement(children: .combine)
    }

    private func condition(_ c: WeatherCondition, icon: Bool = true) -> some View {
        HStack(spacing: 3) {
            if icon { ConditionIcon(condition: c, night: entry.night, size: 17) }
            label(ConditionText.day(c), 12, .semibold)
            beta
        }
    }

    private func banner(_ e: EcccAlerts.Event) -> some View {
        HStack(spacing: 3) {
            Image(systemName: "exclamationmark.triangle.fill").font(.caption2)
            Text(verbatim: e.description ?? "").font(.inter(11, .bold))
                .lineLimit(2).minimumScaleFactor(0.75)
        }
        .padding(.horizontal, 5).padding(.vertical, 2)
        .foregroundStyle(mode == .fullColor ? Color(e.level.text) : .primary)
        .background(mode == .fullColor ? Color(e.level.fill) : .primary.opacity(0.15), in: RoundedRectangle(cornerRadius: 4))
        .accessibilityLabel(Text(verbatim: "Environment Canada · " + (e.description ?? "")))
    }

    /// The app's grey "not checked" state (`NotCheckedBanner`), one line, the longest wording that fits: after any
    /// warning, never an all-clear.
    private func notChecked(_ note: WidgetCheckNote) -> some View {
        ViewThatFits(in: .horizontal) {
            ForEach(Array(note.all.enumerated()), id: \.offset) { notCheckedPill($0.element) }
        }
    }

    private func notCheckedPill(_ text: String) -> some View {
        let level = AlertLevel.other
        return HStack(spacing: 3) {
            Image(systemName: "exclamationmark.circle.fill").font(.caption2)
            label(text, 10, .bold)
        }
        .padding(.horizontal, 5).padding(.vertical, 2)
        .foregroundStyle(mode == .fullColor ? Color(level.text) : .primary)
        .background(mode == .fullColor ? Color(level.fill) : .primary.opacity(0.15), in: RoundedRectangle(cornerRadius: 4))
        .accessibilityElement(children: .combine)
    }

    /// Lock Screen: the short note ahead of the age, with the same symbol.
    private func noteAndAge(_ note: String, _ size: CGFloat) -> some View {
        HStack(spacing: 2) {
            Image(systemName: "exclamationmark.circle.fill").font(.system(size: size - 1, weight: .semibold))
            label(note + " · " + entry.age, size, .semibold)
        }
        .accessibilityElement(children: .combine)
    }

    private var hoursPerRow: Int {
        #if os(macOS)
        if entry.layout == .extraLarge { return 12 }
        #endif
        return 6
    }

    private var hourPanel: some View {
        VStack(alignment: .leading, spacing: tall ? 7 : 3) {
            // A clock on Hourly and a calendar on Daily, and each day in its own tile, so the two rows read as
            // different lines at a glance (owner, 5 Dec 2026).
            HStack(spacing: 5) {
                Image(systemName: "clock").font(.system(size: tall ? 12 : 10, weight: .bold)).accessibilityHidden(true)
                    .foregroundStyle(accentInk)
                label("Hourly", tall ? 14 : 12, .bold).foregroundStyle(accentInk)
                if entry.hourlyBeta { beta }
            }
            ForEach(Array(stride(from: 0, to: entry.hours.count, by: hoursPerRow)), id: \.self) { start in
                HStack(spacing: 1) {
                    ForEach(entry.hours[start..<min(start + hoursPerRow, entry.hours.count)]) { h in
                        VStack(spacing: 1) {
                            label(h.time.formatted(Date.FormatStyle(timeZone: entry.zone).hour()), tall ? 12 : 10)
                                .foregroundStyle(secondaryInk)
                            // Room for the hour's sky on the two-week widget only (a beta, under the panel's mark).
                            if tall, let c = h.condition {
                                ConditionIcon(condition: c, night: entry.nightHours.contains(h.time), size: 17)
                                    .padding(.vertical, 2)
                            }
                            label(entry.temp(h.temp), tall ? 16 : 14, .bold)
                        }.frame(minWidth: 0, maxWidth: .infinity)
                    }
                }
            }
        }.padding(7).background(panelBackground)
    }

    private var panel: Color { fullColor ? Color(Palette.cardInner).opacity(WidgetGlass.panelOpacity) : .clear }
    private var panelShape: RoundedRectangle { RoundedRectangle(cornerRadius: 12, style: .continuous) }
    /// The app's inset panel, with a hairline so it keeps its edge on a dark night sky.
    private var panelBackground: some View {
        panelShape.fill(panel).overlay(panelShape.strokeBorder(Color.white.opacity(fullColor ? 0.08 : 0)))
    }

    private var dayPanel: some View {
        #if os(macOS)
        let columns = entry.layout == .extraLarge ? 14 : entry.layout == .medium ? 4 : 7
        #else
        let columns = entry.layout == .medium ? 4 : 7
        #endif
        // The large widget with no hours (to-do #75) shows two weeks: dates and room, like the tall widget.
        let roomy = tall || (entry.layout == .large && entry.days.count > 7)
        // Two weeks: the weeks spread over the panel's height instead of leaving a gap.
        let spread = roomy
        return VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 4) {
                Image(systemName: "calendar").font(.system(size: 10, weight: .bold)).accessibilityHidden(true)
                    .foregroundStyle(accentInk)
                label("Daily", 12, .bold).foregroundStyle(accentInk)
                if entry.modelAverageBeta { label("Model average", 10); beta }
                else if entry.skyAndPhaseBeta { label("Sky & phase", 10); beta }
                // What the coloured % means, on the heading line so the days keep the height.
                if entry.layout.hours > 0 && entry.days.contains(where: { $0.certainty != nil }) {
                    Spacer(minLength: 4)
                    label("% = Certainty of the high", 9).foregroundStyle(secondaryInk)
                }
            }
            ForEach(Array(stride(from: 0, to: entry.days.count, by: columns)), id: \.self) { start in
                if spread { Spacer(minLength: 4) }
                HStack(alignment: .top, spacing: entry.layout == .medium ? 2 : 3) {
                    ForEach(entry.days[start..<min(start + columns, entry.days.count)]) { item in
                        let d = item.day
                        let heading = ValueText.dayHeading(d.date, at: entry.date, in: entry.zone)
                        VStack(spacing: 1) {
                            // The weekday fits every column; VoiceOver hears "Tomorrow" where it applies.
                            label(ValueText.weekday(d.date), roomy ? 13 : 12, .bold)
                                .accessibilityLabel(Text(verbatim: heading))
                            if roomy { label(ValueText.dayMonth(d.date), 10) }
                            if item.issueValuesBeta { beta }
                            if let condition = d.condition {
                                ConditionIcon(condition: condition, size: roomy ? 19 : 15)
                                    .accessibilityHidden(false)
                                    .accessibilityLabel(Text(verbatim: ConditionText.day(condition) + " Beta"))
                            }
                            // High over low, so any pair of values fits a narrow column at one size.
                            VStack(spacing: 0) {
                                label(entry.temp(d.high), 12.5, .bold)
                                label(entry.temp(d.low), 11, .medium).foregroundStyle(secondaryInk)
                            }
                            .accessibilityElement(children: .ignore)
                            .accessibilityLabel(Text(verbatim: "\(entry.temp(d.high)) / \(entry.temp(d.low))"))
                            let amount = DayRowText.amount(d, unit: entry.units.rain)
                            label(amount.text, 10)
                            if let snow = amount.snowText { label(snow, 10) }
                            if entry.layout.hours > 0, let c = item.certainty {
                                label(ValueText.percent(c), 10, .bold)
                                    .foregroundStyle(fullColor ? Color(Palette.tierText(d.certaintyTier)) : .primary)
                            }
                        }
                        .frame(minWidth: 0, maxWidth: .infinity)
                        .padding(.vertical, 3)
                        .background(RoundedRectangle(cornerRadius: 7, style: .continuous)
                            .fill(Color.white.opacity(fullColor ? WidgetGlass.dayTileWhite : 0)))
                    }
                }
            }
            if spread { Spacer(minLength: 4) }
        }
        // The medium widget's panel fills the height beside the reading, its days centred in it.
        .frame(maxHeight: spread || entry.layout == .medium ? .infinity : nil, alignment: spread ? .top : .center)
        .padding(.horizontal, entry.layout == .medium ? 4 : 6).padding(.vertical, entry.layout == .medium ? 5 : 7)
        .background(panelBackground)
    }

    private var inline: some View {
        Text(verbatim: entry.inlineText)
            .font(.caption).lineLimit(1).minimumScaleFactor(0.8)
    }

    private var rectangular: some View {
        VStack(alignment: .leading, spacing: 1) {
            if let e = entry.alert { banner(e) }
            else if entry.leadDay != nil { label(entry.name, 15, .bold) }
            else { label(entry.nameAndNow, 15, .bold) }
            if let lead = entry.leadDay { label(entry.leadLine(lead), 12) }
            else { label(extrema + (entry.wetCall.map { " · " + $0 } ?? ""), 12) }
            if let note = entry.checkNote { noteAndAge(note.short, 11) }
            else { label(entry.age, 11, .semibold) }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }

    private var circular: some View {
        ZStack {
            if let now = entry.current, let low = entry.low, let high = entry.high, high > low, entry.alert == nil {
                let fraction = min(1, max(0, (now - low) / (high - low)))
                Circle().trim(from: 0, to: 0.8).stroke(.primary.opacity(0.28), style: .init(lineWidth: 3, lineCap: .round))
                    .rotationEffect(.degrees(126))
                Circle().trim(from: 0, to: 0.8 * fraction).stroke(.primary, style: .init(lineWidth: 3, lineCap: .round))
                    .rotationEffect(.degrees(126)).widgetAccentable()
            }
            VStack(spacing: 1) {
                if let e = entry.alert {
                    Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(Color(e.level.fill))
                    label((e.colour ?? "") + " " + (e.type ?? "Alert"), 9, .bold)
                    if let headline = e.description {
                        let hazard = headline.components(separatedBy: " - ").last ?? headline
                        label((headline.hasPrefix("SAMPLE") ? "SAMPLE " : "") + hazard, 8, .semibold)
                    }
                    if let note = entry.checkNote { label(note.short, 8, .bold) }
                } else if let lead = entry.leadDay {
                    label(ValueText.weekday(lead.day.date), 9, .bold)
                    label(entry.temp(lead.day.high), 16, .bold)
                    label(entry.temp(lead.day.low), 9)
                } else if entry.current != nil {
                    label(entry.temp(entry.current), 18, .bold)
                    if entry.high != nil || entry.low != nil {
                        label("\(entry.temp(entry.low)) / \(entry.temp(entry.high))", 9)
                    }
                } else {
                    // No reading now but today's high and low: those, larger, never a dash.
                    if let high = entry.high { label("H " + entry.temp(high), 14, .bold) }
                    if let low = entry.low { label("L " + entry.temp(low), 11) }
                }
                label(entry.age, 9, .semibold)
            }.padding(3)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text(verbatim: [entry.name, entry.alert?.description ?? entry.leadDay.map(entry.leadLine) ?? entry.current.map(entry.temp),
                                            entry.checkNote?.short, entry.leadDay == nil ? extrema : nil, entry.age]
                                            .compactMap { $0 }.joined(separator: ", ")))
    }
}
