import SwiftUI
import WidgetKit

struct WidgetSky: View {
    let entry: WidgetForecast
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        if !entry.layout.accessory {
            SkyView(style: entry.sky, staticSky: true)
                .overlay(Color(Palette.cardInner).opacity(scheme == .dark ? 0.84 : 0.71))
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
        let range = "H \(entry.temp(entry.high))  L \(entry.temp(entry.low))"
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

    @ViewBuilder private var home: some View {
        if entry.freshness == nil {
            VStack(alignment: .leading, spacing: 6) {
                label(entry.name, 17, .bold)
                Text(entry.isPoint ? "Choose a published place in the widget settings." : "Forecast unavailable")
                    .font(.inter(13))
                label(entry.age, 11)
            }
        } else if entry.layout == .small {
            VStack(alignment: .leading, spacing: 3) {
                label(entry.name, 17, .bold)
                if let lead = entry.leadDay {
                    leadDay(lead)
                } else {
                    HStack(spacing: 5) {
                        label(entry.temp(entry.current), 31, .extraBold).widgetAccentable()
                        if entry.currentBeta { beta }
                    }
                    // No room for H/L, a two-line warning and its note: the warning and note win.
                    if entry.alert == nil || entry.checkNote == nil { label(extrema, 14) }
                }
                if let event = entry.alert { banner(event) }
                if let note = entry.checkNote { notChecked(note) }
                else if entry.alert == nil, let c = entry.condition { condition(c) }
                Spacer(minLength: 0)
                label(entry.age, 11, .semibold)
                label("Open-Meteo.com", 10).foregroundStyle(secondaryInk)
            }
        } else {
            VStack(alignment: .leading, spacing: entry.layout == .medium ? 3 : 6) {
                HStack {
                    label(entry.name, tall ? 24 : 19, .bold).layoutPriority(1)
                    Spacer(minLength: 4)
                    // No height for a warning and its note together: with a warning, the note sits beside the age.
                    if entry.alert != nil, let note = entry.checkNote { notChecked(note) }
                    label(entry.age, 11, .semibold).layoutPriority(1)
                }
                // No right-now values (to-do #75): no dashes; the row stays only for a warning, note or condition.
                if entry.hasNow || entry.alert != nil || entry.checkNote != nil || entry.condition != nil {
                    HStack(spacing: 6) {
                        if entry.hasNow {
                            label(entry.temp(entry.current), tall ? 34 : 22, .extraBold).widgetAccentable()
                            label(extrema, 12, .semibold)
                            if entry.currentBeta { beta }
                        }
                        Spacer(minLength: 2)
                        if let event = entry.alert { banner(event) }
                        else if let note = entry.checkNote { notChecked(note) }
                        else if let c = entry.condition { condition(c) }
                    }
                }
                if let certainty = entry.todayCertainty {
                    HStack(spacing: 3) {
                        label("Certainty", 9)
                        ForEach(0..<10) { i in
                            Circle().fill(i < CertaintyText.filledDots(certainty) ? primaryInk : primaryInk.opacity(0.25))
                                .frame(width: 5, height: 5)
                        }
                        label(ValueText.percent(certainty), 10)
                    }
                }
                if entry.layout.hours > 0 && !entry.hours.isEmpty { hourPanel }
                if !entry.days.isEmpty { dayPanel }
                // A two-week panel (no hours) takes the spare height itself.
                if !(entry.layout == .large && entry.days.count > 7) { Spacer(minLength: 0) }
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
                Link(destination: URL(string: "https://open-meteo.com/")!) {
                    label(credit, 10, .medium).foregroundStyle(secondaryInk)
                }
                #if os(macOS)
                .buttonStyle(.plain)
                #endif
            }
        }
    }

    /// The small widget where there are no right-now values: the next day, as the daily panel shows it.
    private func leadDay(_ item: WidgetDay) -> some View {
        let d = item.day
        return VStack(alignment: .leading, spacing: 1) {
            label(ValueText.dayHeading(d.date, at: entry.date, in: entry.zone), 13, .bold)
            HStack(spacing: 5) {
                label("\(entry.temp(d.high)) / \(entry.temp(d.low))", 24, .extraBold).widgetAccentable()
                if entry.modelAverageBeta || item.issueValuesBeta { beta }
            }
            label(DayRowText.amount(d, unit: entry.units.rain).text, 12)
        }
        .accessibilityElement(children: .combine)
    }

    private func condition(_ c: WeatherCondition) -> some View {
        HStack(spacing: 3) {
            ConditionIcon(condition: c, night: entry.night, size: 17)
            label(ConditionText.day(c), 11)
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
        VStack(alignment: .leading, spacing: tall ? 7 : 5) {
            HStack(spacing: 5) { label("Hourly", tall ? 14 : 12, .bold); if entry.hourlyBeta { beta } }
            ForEach(Array(stride(from: 0, to: entry.hours.count, by: hoursPerRow)), id: \.self) { start in
                HStack(spacing: 1) {
                    ForEach(entry.hours[start..<min(start + hoursPerRow, entry.hours.count)]) { h in
                        VStack(spacing: 1) {
                            label(h.time.formatted(Date.FormatStyle(timeZone: entry.zone).hour()), tall ? 12 : 10)
                            label(entry.temp(h.temp), tall ? 16 : 14, .bold)
                        }.frame(maxWidth: .infinity)
                    }
                }
            }
        }.padding(6).background(panel, in: RoundedRectangle(cornerRadius: 8))
    }

    private var panel: Color { fullColor ? Color(Palette.cardInner).opacity(0.8) : .clear }

    private var dayPanel: some View {
        #if os(macOS)
        let columns = entry.layout == .extraLarge ? 14 : entry.layout == .medium ? 4 : 7
        #else
        let columns = entry.layout == .medium ? 4 : 7
        #endif
        // The large widget with no hours (to-do #75) shows two weeks: dates and room, like the tall widget.
        let roomy = tall || (entry.layout == .large && entry.days.count > 7)
        // Two weeks on the large widget: the weeks spread over the panel's height instead of leaving a gap.
        let spread = roomy && !tall
        return VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 4) {
                label("Daily", 12, .bold)
                if entry.modelAverageBeta { label("Model average", 10); beta }
                else if entry.skyAndPhaseBeta { label("Sky & phase", 10); beta }
            }
            ForEach(Array(stride(from: 0, to: entry.days.count, by: columns)), id: \.self) { start in
                if spread { Spacer(minLength: 4) }
                HStack(alignment: .top, spacing: 1) {
                    ForEach(entry.days[start..<min(start + columns, entry.days.count)]) { item in
                        let d = item.day
                        let heading = ValueText.dayHeading(d.date, at: entry.date, in: entry.zone)
                        VStack(spacing: 1) {
                            ViewThatFits(in: .horizontal) {
                                label(heading, roomy ? 13 : 11, .bold)
                                    .fixedSize()
                                label(ValueText.weekday(d.date), roomy ? 13 : 11, .bold)
                            }
                            .accessibilityLabel(Text(verbatim: heading))
                            if roomy { label(ValueText.dayMonth(d.date), 10) }
                            if item.issueValuesBeta { beta }
                            if let condition = d.condition {
                                ConditionIcon(condition: condition, size: roomy ? 19 : 15)
                                    .accessibilityHidden(false)
                                    .accessibilityLabel(Text(verbatim: ConditionText.day(condition) + " Beta"))
                            }
                            label("\(entry.temp(d.high)) / \(entry.temp(d.low))", 11, .bold)
                            let amount = DayRowText.amount(d, unit: entry.units.rain)
                            label(amount.text, 10)
                            if let snow = amount.snowText { label(snow, 10) }
                            if entry.layout.hours > 0, let c = item.certainty {
                                label(ValueText.percent(c), 10, .bold)
                                    .foregroundStyle(fullColor ? Color(Palette.tierText(d.certaintyTier)) : .primary)
                            }
                        }.frame(maxWidth: .infinity)
                    }
                }
            }
            if entry.layout.hours > 0 && entry.days.contains(where: { $0.certainty != nil }) {
                label("% = Certainty of the high", 9)
            }
            if spread { Spacer(minLength: 4) }
        }
        .frame(maxHeight: spread ? .infinity : nil, alignment: .top)
        .padding(entry.layout == .medium ? 3 : 6).background(panel, in: RoundedRectangle(cornerRadius: 8))
    }

    private var inline: some View {
        Text(verbatim: entry.inlineText)
            .font(.caption).lineLimit(1).minimumScaleFactor(0.8)
    }

    private var rectangular: some View {
        VStack(alignment: .leading, spacing: 1) {
            if let e = entry.alert { banner(e) }
            else if entry.leadDay != nil { label(entry.name, 15, .bold) }
            else { label(entry.name + " " + entry.temp(entry.current), 15, .bold) }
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
                } else {
                    label(entry.temp(entry.current), 18, .bold)
                    if entry.high != nil || entry.low != nil {
                        label("\(entry.temp(entry.low)) / \(entry.temp(entry.high))", 9)
                    }
                }
                label(entry.age, 9, .semibold)
            }.padding(3)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text(verbatim: [entry.name, entry.alert?.description ?? entry.leadDay.map(entry.leadLine) ?? entry.temp(entry.current),
                                            entry.checkNote?.short, entry.leadDay == nil ? extrema : nil, entry.age]
                                            .compactMap { $0 }.joined(separator: ", ")))
    }
}
