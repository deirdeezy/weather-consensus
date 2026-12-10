import SwiftUI
import WidgetKit

/// Test-only hook for measuring element frames inside `WidgetFace.boundsSpace`. Nil in production widgets.
@MainActor
final class WidgetBoundsCollector {
    var frames: [String: CGRect] = [:]
}

extension EnvironmentValues {
    @Entry var widgetBoundsCollector: WidgetBoundsCollector? = nil
}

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
    @Environment(\.colorSchemeContrast) private var contrast
    @Environment(\.widgetBoundsCollector) private var boundsCollector
    @ScaledMetric(relativeTo: .body) private var stripHeight: CGFloat = 25

    nonisolated static let boundsSpace = "widgetFaceBounds"
    /// Largest Dynamic Type size Home Screen and desktop widgets scale up to without clipping.
    nonisolated static let maxDynamicTypeSize: DynamicTypeSize = .xLarge

    private var fullColor: Bool { mode == .fullColor && showsBackground }
    private var primaryInk: Color { fullColor ? .white : .primary }
    private var secondaryInk: Color { fullColor ? Color(Palette.textSecondary) : .primary }
    private var panel: Color { fullColor ? Color(Palette.cardInner).opacity(WidgetGlass.panelOpacity) : .clear }
    private var panelShape: RoundedRectangle { RoundedRectangle(cornerRadius: 11, style: .continuous) }
    /// The app's inset panel, with a hairline so it keeps its edge on a dark night sky.
    private var panelBackground: some View {
        panelShape.fill(panel).overlay(panelShape.strokeBorder(Color.white.opacity(fullColor ? 0.08 : 0)))
    }

    /// Compact tile water fill height using `DayPartLook.fillFraction` (the app's square-root scale).
    nonisolated static func tileWaterHeight(amount: Double, tileHeight: CGFloat) -> CGFloat {
        guard amount >= 0.05, tileHeight > 0 else { return 0 }
        return max(CGFloat(DayPartLook.fillFraction(amount)) * tileHeight * 0.48, 3)
    }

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
                .padding(homePadding)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                .dynamicTypeSize(...Self.maxDynamicTypeSize)
        }
    }

    private var homePadding: EdgeInsets {
        switch entry.layout {
        case .small: EdgeInsets(top: 10, leading: 10, bottom: 9, trailing: 10)
        case .medium: EdgeInsets(top: 10, leading: 12, bottom: 9, trailing: 12)
        default: EdgeInsets(top: 11, leading: 13, bottom: 10, trailing: 13)
        }
    }

    private func label(_ value: String, _ size: CGFloat, _ weight: AppFont.Weight = .medium,
                       minScale: CGFloat = 0.75) -> some View {
        Text(verbatim: value).font(.inter(size, weight)).lineLimit(1).minimumScaleFactor(minScale)
    }

    @ViewBuilder
    private func measureBounds(_ key: String) -> some View {
        if let collector = boundsCollector {
            let space = Self.boundsSpace
            Color.clear.onGeometryChange(for: CGRect.self, of: { $0.frame(in: .named(space)) }, action: { rect in
                if rect.width > 0 && rect.height > 0 {
                    collector.frames[key] = rect
                }
            })
        }
    }

    // MARK: Home Screen and desktop

    @ViewBuilder private var home: some View {
        if entry.freshness == nil {
            VStack(alignment: .leading, spacing: 6) {
                placeLine(16)
                Text(entry.isPoint ? "Choose a published place in the widget settings." : "Forecast unavailable")
                    .font(.inter(12.5))
                Spacer(minLength: 0)
                label(entry.age, 10, .semibold).foregroundStyle(secondaryInk)
            }
        } else {
            switch entry.layout {
            case .small: small
            case .medium: medium
            case .large: large
            case .portrait: portrait
            #if os(macOS)
            case .extraLarge: extraLarge
            #endif
            default: large
            }
        }
    }

    /// The pin and the place name, as on the app's place pill.
    private func placeLine(_ size: CGFloat) -> some View {
        HStack(spacing: 3) {
            Image(systemName: "location.fill")
                .font(.system(size: size * 0.72, weight: .bold))
                .accessibilityHidden(true)
            label(entry.name, size, .extraBold)
        }
        .background { measureBounds("place") }
    }

    /// "Updated <1 h ago" or "Stale · Updated 7 h ago".
    private func ageLabel(_ size: CGFloat = 10) -> some View {
        label(entry.age, size, .medium, minScale: 0.7)
            .foregroundStyle(secondaryInk)
            .background { measureBounds("updated") }
    }

    /// Line 1: place name on the left, "Updated X ago" right-aligned on the same line.
    private func topLine(_ placeSize: CGFloat, ageSize: CGFloat) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            placeLine(placeSize).layoutPriority(1)
            Spacer(minLength: 4)
            ageLabel(ageSize)
        }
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

    /// Line 2: condition icon, big current temperature, condition word over "Feels X · H X° L X°",
    /// and today's Certainty ring at the right with "Certainty" centred directly under it.
    private func heroLine(icon: CGFloat, temp: CGFloat, word: CGFloat, detail: CGFloat,
                          ring: CGFloat, ringFont: CGFloat, ringLabel: CGFloat) -> some View {
        HStack(alignment: .center, spacing: 6) {
            if let lead = entry.leadDay {
                leadDayHero(lead, tempSize: temp * 0.72)
            } else {
                if let c = entry.condition {
                    ConditionIcon(condition: c, night: entry.night, size: icon)
                }
                if entry.current != nil {
                    bigTemperature(temp)
                        .fixedSize(horizontal: true, vertical: false)
                }
                VStack(alignment: .leading, spacing: 1) {
                    if let c = entry.condition {
                        label(ConditionText.day(c), word, .semibold)
                    }
                    if let line = entry.heroDetailLine {
                        label(line, detail, .medium, minScale: 0.72)
                            .foregroundStyle(secondaryInk)
                    }
                }
                .accessibilityElement(children: .combine)
            }
            Spacer(minLength: 4)
            if let c = entry.todayCertainty {
                certaintyRingView(c, tier: entry.todayCertaintyTier, size: ring, fontSize: ringFont,
                                  labelSize: ringLabel, showLabel: true)
                    .fixedSize()
            }
        }
        .background { measureBounds("hero") }
    }

    /// Today's Certainty ring with "Certainty" centred directly under it in a centre-aligned VStack.
    private func certaintyRingView(_ certainty: Int, tier: CertaintyTier?, size: CGFloat, fontSize: CGFloat,
                                   labelSize: CGFloat = 8.5, showLabel: Bool = true) -> some View {
        VStack(alignment: .center, spacing: 1.5) {
            ZStack {
                if fullColor {
                    Circle().fill(Color(Palette.cardInner))
                }
                CertaintyRing(certainty: certainty, tier: tier, lineWidth: max(2.5, size * 0.095), monochrome: !fullColor)
                    .padding(size * 0.04)
                    .widgetAccentable(!fullColor)
                Text(verbatim: ValueText.percent(certainty))
                    .font(.inter(fontSize, .extraBold))
                    .monospacedDigit()
                    .tracking(-0.3)
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                    .padding(.horizontal, size * 0.14)
            }
            .frame(width: size, height: size)
            .background { measureBounds("certainty-ring") }

            if showLabel {
                Text("Certainty", comment: "Widget hero line: label centred under today's Certainty ring")
                    .font(.inter(labelSize, .semibold))
                    .foregroundStyle(secondaryInk)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                    .fixedSize()
                    .background { measureBounds("certainty-label") }
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.certaintySpoken(certainty, tier: tier)))
    }

    // MARK: Small

    private var small: some View {
        let hasAlert = entry.alert != nil || entry.checkNote != nil
        return VStack(alignment: .leading, spacing: hasAlert ? 2.5 : 3.5) {
            if let event = entry.alert {
                alertStrip(event, extraCount: max(0, entry.alerts.count - 1), checkNote: entry.checkNote, compact: true)
                    .background { measureBounds("warning-0") }
            } else if let note = entry.checkNote {
                notCheckedStrip(note, compact: true)
                    .background { measureBounds("not-checked") }
            }
            VStack(alignment: .leading, spacing: 0) {
                placeLine(hasAlert ? 13 : 14)
                ageLabel(8.5)
            }
            if let lead = entry.leadDay {
                HStack(alignment: .center, spacing: 4) {
                    leadDay(lead)
                    Spacer(minLength: 2)
                    if let c = entry.todayCertainty {
                        certaintyRingView(c, tier: entry.todayCertaintyTier, size: hasAlert ? 28 : 32,
                                          fontSize: hasAlert ? 8.5 : 9.5, showLabel: false)
                            .fixedSize()
                    }
                }
                .background { measureBounds("hero") }
            } else {
                HStack(alignment: .center, spacing: 4) {
                    if let c = entry.condition {
                        ConditionIcon(condition: c, night: entry.night, size: hasAlert ? 18 : 21)
                    }
                    if entry.current != nil {
                        bigTemperature(hasAlert ? 24 : 29)
                    }
                    Spacer(minLength: 2)
                    if let c = entry.todayCertainty {
                        certaintyRingView(c, tier: entry.todayCertaintyTier, size: hasAlert ? 28 : 32,
                                          fontSize: hasAlert ? 8.5 : 9.5, showLabel: false)
                            .fixedSize()
                    }
                }
                .background { measureBounds("hero") }
                if !entry.compactExtrema.isEmpty {
                    label(entry.compactExtrema, 10, .semibold)
                        .foregroundStyle(secondaryInk)
                }
            }
            Spacer(minLength: 2)
            label("Open-Meteo.com", 8.5, .medium)
                .foregroundStyle(secondaryInk)
                .background { measureBounds("credit") }
        }
    }

    // MARK: Medium

    private var medium: some View {
        VStack(alignment: .leading, spacing: 4) {
            topLine(13.5, ageSize: 9.5)
            heroLine(icon: 24, temp: 27, word: 11, detail: 9.5, ring: 30, ringFont: 9, ringLabel: 8)
            Group {
                if let event = entry.alert {
                    alertStrip(event, extraCount: max(0, entry.alerts.count - 1), checkNote: entry.checkNote, compact: false)
                        .frame(maxWidth: .infinity, minHeight: stripHeight, maxHeight: stripHeight)
                        .background { measureBounds("warning-0") }
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .center)
                } else if let note = entry.checkNote {
                    notCheckedStrip(note, compact: false)
                        .frame(maxWidth: .infinity, minHeight: stripHeight, maxHeight: stripHeight)
                        .background { measureBounds("not-checked") }
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .center)
                } else if !entry.dayParts.isEmpty {
                    dayPartsRow(compact: true)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                        .background { measureBounds("day-parts") }
                } else {
                    Spacer(minLength: 0)
                }
            }
            bottomLine
        }
    }

    // MARK: Large

    private var large: some View {
        VStack(alignment: .leading, spacing: 6) {
            topLine(15.5, ageSize: 10)
            heroLine(icon: 30, temp: 34, word: 12.5, detail: 10.5, ring: 36, ringFont: 10.5, ringLabel: 8.5)
            largeMiddleStrip
            if !entry.dayParts.isEmpty {
                dayPartsRow(compact: false)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background { measureBounds("day-parts") }
            }
            if !entry.days.isEmpty {
                dayRowsPanel(Array(entry.days.prefix(3)))
                    .background { measureBounds("day-rows") }
            }
            if entry.dayParts.isEmpty { Spacer(minLength: 0) }
            bottomLine
        }
    }

    // MARK: Portrait (iPad and Mac tall)

    private var portrait: some View {
        VStack(alignment: .leading, spacing: 7) {
            topLine(17, ageSize: 10.5)
            heroLine(icon: 32, temp: 38, word: 13.5, detail: 11, ring: 38, ringFont: 11, ringLabel: 8.5)
            largeMiddleStrip
            if !entry.dayParts.isEmpty {
                dayPartsRow(compact: false)
                    .frame(maxWidth: .infinity, minHeight: 68, maxHeight: 82)
                    .background { measureBounds("day-parts") }
            }
            if !entry.days.isEmpty {
                twoColumnDaysPanel(entry.days)
                    .background { measureBounds("day-rows") }
            }
            Spacer(minLength: 0)
            bottomLine
        }
    }

    // MARK: Mac Extra Large

    #if os(macOS)
    private var extraLarge: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .top, spacing: 12) {
                VStack(alignment: .leading, spacing: 7) {
                    topLine(16, ageSize: 10)
                    heroLine(icon: 32, temp: 36, word: 13, detail: 10.5, ring: 38, ringFont: 11, ringLabel: 8.5)
                    largeMiddleStrip
                    if !entry.dayParts.isEmpty {
                        dayPartsRow(compact: false)
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                            .background { measureBounds("day-parts") }
                    } else {
                        Spacer(minLength: 0)
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                if !entry.days.isEmpty {
                    twoColumnDaysPanel(entry.days)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                        .background { measureBounds("day-rows") }
                }
            }
            bottomLine
        }
    }
    #endif

    // MARK: Section 3: Stats row or single-line warning / alerts-not-checked strip

    /// Fixed-height slot so switching between the stats row and a warning or not-checked strip never shifts or clips.
    private var largeMiddleStrip: some View {
        Group {
            if let event = entry.alert {
                alertStrip(event, extraCount: max(0, entry.alerts.count - 1), checkNote: entry.checkNote, compact: false)
                    .background { measureBounds("warning-0") }
            } else if let note = entry.checkNote {
                notCheckedStrip(note, compact: false)
                    .background { measureBounds("not-checked") }
            } else {
                statsRow
                    .background { measureBounds("stats") }
            }
        }
        .frame(maxWidth: .infinity, minHeight: stripHeight, maxHeight: stripHeight)
    }

    private var statsRow: some View {
        HStack(spacing: 6) {
            if let wind = entry.windText {
                statItem(symbol: "wind", tint: Palette.windTint, text: wind, spoken: entry.windSpoken ?? wind)
            }
            if let rain = entry.rain24hText {
                if entry.windText != nil { Spacer(minLength: 2) }
                statItem(symbol: entry.rain24hSnow ? "snowflake" : "drop.fill",
                         tint: entry.rain24hSnow ? Palette.white : Palette.rain,
                         text: rain, spoken: entry.rain24hSpoken ?? rain)
            }
            if let sun = entry.sunText {
                if entry.windText != nil || entry.rain24hText != nil { Spacer(minLength: 2) }
                statItem(symbol: entry.sunSymbol, tint: ConditionIcon.sun, text: sun, spoken: sun)
            }
        }
        .padding(.horizontal, 8)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 8, style: .continuous).fill(panel))
        .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(Color.white.opacity(fullColor ? 0.08 : 0)))
    }

    private func statItem(symbol: String, tint: RGB, text: String, spoken: String) -> some View {
        HStack(spacing: 3) {
            Image(systemName: symbol)
                .font(.system(size: 10, weight: .semibold))
                .foregroundStyle(fullColor ? Color(tint) : .primary)
                .accessibilityHidden(true)
            label(text, 10, .semibold, minScale: 0.72)
                .foregroundStyle(primaryInk)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }

    private func alertStrip(_ e: EcccAlerts.Event, extraCount: Int, checkNote: WidgetCheckNote?, compact: Bool) -> some View {
        let text = e.description ?? ""
        let fontSize: CGFloat = compact ? 8.5 : 10
        let spokenParts = ["Environment Canada · " + text,
                           extraCount > 0 ? WidgetForecast.extraAlertsText(extraCount) : nil,
                           checkNote?.full].compactMap { $0 }
        return HStack(spacing: 4) {
            Image(systemName: "exclamationmark.triangle.fill")
                .font(.system(size: compact ? 8 : 9.5, weight: .bold))
                .accessibilityHidden(true)
            Text(verbatim: text)
                .font(.inter(fontSize, .bold))
                .lineLimit(1)
                .minimumScaleFactor(compact ? 0.5 : 0.55)
                .frame(maxWidth: .infinity, alignment: .leading)
            if extraCount > 0 {
                Text(verbatim: WidgetForecast.extraAlertsText(extraCount))
                    .font(.inter(compact ? 8 : 9.5, .extraBold))
                    .lineLimit(1)
                    .fixedSize()
            }
            if let note = checkNote {
                Text(verbatim: note.short)
                    .font(.inter(compact ? 7.5 : 9, .semibold))
                    .lineLimit(1)
                    .fixedSize()
                    .opacity(0.9)
            }
        }
        .padding(.horizontal, compact ? 5 : 8)
        .padding(.vertical, compact ? 2 : 0)
        .frame(maxWidth: .infinity, maxHeight: compact ? nil : .infinity, alignment: .leading)
        .foregroundStyle(mode == .fullColor ? Color(e.level.text) : .primary)
        .background(mode == .fullColor ? Color(e.level.fill) : .primary.opacity(0.15),
                    in: RoundedRectangle(cornerRadius: compact ? 5 : 8, style: .continuous))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spokenParts.joined(separator: ". ")))
    }

    private func notCheckedStrip(_ note: WidgetCheckNote, compact: Bool) -> some View {
        let level = AlertLevel.other
        let fontSize: CGFloat = compact ? 8.5 : 10
        return ViewThatFits(in: .horizontal) {
            notCheckedRow(note.full, fontSize: fontSize, compact: compact, fixed: true)
            notCheckedRow(note.compact, fontSize: fontSize, compact: compact, fixed: true)
            notCheckedRow(note.short, fontSize: fontSize, compact: compact, fixed: true)
            notCheckedRow(note.short, fontSize: fontSize, compact: compact, fixed: false)
        }
        .padding(.horizontal, compact ? 5 : 8)
        .padding(.vertical, compact ? 2 : 0)
        .frame(maxWidth: .infinity, maxHeight: compact ? nil : .infinity, alignment: .leading)
        .foregroundStyle(mode == .fullColor ? Color(level.text) : .primary)
        .background(mode == .fullColor ? Color(level.fill) : .primary.opacity(0.15),
                    in: RoundedRectangle(cornerRadius: compact ? 5 : 8, style: .continuous))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: note.full))
    }

    private func notCheckedRow(_ text: String, fontSize: CGFloat, compact: Bool, fixed: Bool) -> some View {
        HStack(spacing: 4) {
            Image(systemName: "exclamationmark.circle.fill")
                .font(.system(size: compact ? 8 : 9.5, weight: .bold))
                .accessibilityHidden(true)
            if fixed {
                Text(verbatim: text)
                    .font(.inter(fontSize, .bold))
                    .lineLimit(1)
                    .fixedSize()
            } else {
                Text(verbatim: text)
                    .font(.inter(fontSize, .bold))
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
            }
        }
    }

    // MARK: Section 4: Next 24 hours (four compact day-part tiles)

    private func dayPartsRow(compact: Bool) -> some View {
        HStack(spacing: 5) {
            ForEach(entry.dayParts) { part in
                dayPartTile(part, compact: compact)
            }
        }
    }

    private func dayPartTile(_ part: DayPart, compact: Bool) -> some View {
        let sky = DayPartLook.sky(part.slot)
        let total = part.total ?? 0
        let wet = total >= 0.05
        let snow = part.isSnow
        let shape = RoundedRectangle(cornerRadius: compact ? 8 : 10, style: .continuous)
        return ZStack {
            if fullColor {
                LinearGradient(colors: [sky.top.color, sky.bottom.color], startPoint: .top, endPoint: .bottom)
            } else {
                Color.primary.opacity(0.12)
            }
            if wet {
                GeometryReader { g in
                    let waterH = Self.tileWaterHeight(amount: total, tileHeight: g.size.height)
                    if fullColor {
                        WaterFill(slot: part.slot, snow: snow, plain: contrast == .increased)
                            .frame(height: waterH + CGFloat(DayPartLook.surfaceInset(snow: snow)))
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
                    } else {
                        Rectangle()
                            .fill(Color.primary.opacity(0.22))
                            .frame(height: waterH)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
                    }
                }
                .accessibilityHidden(true)
            }
            VStack(spacing: compact ? 1 : 2.5) {
                label(part.name, compact ? 8 : 9, .bold, minScale: 0.72)
                    .foregroundStyle(fullColor ? Color.white.opacity(0.95) : .primary)
                Spacer(minLength: 0)
                label(entry.temp(part.temp), compact ? 11 : 12.5, .extraBold, minScale: 0.75)
                    .foregroundStyle(primaryInk)
                    .padding(.horizontal, compact ? 5 : 6)
                    .padding(.vertical, compact ? 0.5 : 1)
                    .background(Capsule().fill(fullColor ? DayPartLook.pill.color.opacity(DayPartLook.pillAlpha) : .clear))
                    .overlay(Capsule().strokeBorder(Color.white.opacity(fullColor ? DayPartLook.tempBorderAlpha(part.slot) : 0)))
                Spacer(minLength: 0)
                label(entry.dayPartAmount(part), compact ? 8 : 9, .bold, minScale: 0.72)
                    .foregroundStyle(primaryInk)
                    .padding(.horizontal, compact ? 4 : 5)
                    .padding(.vertical, compact ? 0.5 : 1)
                    .background(RoundedRectangle(cornerRadius: 5, style: .continuous)
                        .fill(fullColor ? DayPartLook.pill.color.opacity(DayPartLook.pillAlpha) : .clear))
                    .overlay(RoundedRectangle(cornerRadius: 5, style: .continuous)
                        .strokeBorder(Color.white.opacity(fullColor ? 0.25 : 0)))
            }
            .padding(.horizontal, 3)
            .padding(.vertical, compact ? 3 : 5)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .clipShape(shape)
        .overlay(shape.strokeBorder(Color.white.opacity(fullColor ? 0.14 : 0.2)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.dayPartSpoken(part)))
    }

    // MARK: Section 5: Three day rows (and two-column 14-day panel for Portrait / Extra Large)

    private func dayRowsPanel(_ items: [WidgetDay], compact: Bool = false) -> some View {
        let hasCertainty = items.contains { $0.certainty != nil }
        return VStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                if index > 0 {
                    Rectangle()
                        .fill(Color.white.opacity(fullColor ? 0.08 : 0.15))
                        .frame(height: 1)
                }
                dayRow(item, showCertaintyColumn: hasCertainty, compact: compact)
            }
        }
        .padding(.horizontal, compact ? 6 : 9)
        .padding(.vertical, compact ? 2 : 3)
        .background(panelBackground)
    }

    private func twoColumnDaysPanel(_ items: [WidgetDay]) -> some View {
        let split = (items.count + 1) / 2
        let firstHalf = Array(items.prefix(split))
        let secondHalf = Array(items.dropFirst(split))
        return HStack(alignment: .top, spacing: 6) {
            dayRowsPanel(firstHalf, compact: true)
            if !secondHalf.isEmpty {
                dayRowsPanel(secondHalf, compact: true)
            }
        }
    }

    private func dayRow(_ item: WidgetDay, showCertaintyColumn: Bool, compact: Bool) -> some View {
        let d = item.day
        let heading = ValueText.dayHeading(d.date, at: entry.date, in: entry.zone)
        let dayLabel = compact ? ValueText.weekday(d.date) : heading
        let amount = DayRowText.amount(d, unit: entry.units.rain)
        let amountText = amount.snowText.map { "\(amount.text) · \($0)" } ?? amount.text
        return HStack(spacing: compact ? 2.5 : 6) {
            label(dayLabel, compact ? 9.5 : 11.5, .bold)
                .frame(width: compact ? 25 : 62, alignment: .leading)
            ConditionIcon(condition: d.condition, size: compact ? 13 : 16)
            HStack(spacing: compact ? 1 : 2) {
                label(entry.temp(d.high), compact ? 10 : 11.5, .bold)
                label("/", compact ? 9 : 10.5, .medium).foregroundStyle(secondaryInk)
                label(entry.temp(d.low), compact ? 9.5 : 11, .medium).foregroundStyle(secondaryInk)
            }
            .monospacedDigit()
            Spacer(minLength: 2)
            if amount.kind != .unknown {
                label(amountText, compact ? 9 : 10.5, .medium)
                    .foregroundStyle(secondaryInk)
                    .monospacedDigit()
            }
            if showCertaintyColumn {
                if let c = item.certainty {
                    label(ValueText.percent(c), compact ? 9.5 : 11.5, .bold)
                        .monospacedDigit()
                        .foregroundStyle(fullColor ? Color(Palette.tierText(d.certaintyTier)) : .primary)
                        .frame(width: compact ? 24 : 34, alignment: .trailing)
                } else {
                    Color.clear.frame(width: compact ? 24 : 34, height: 1)
                }
            }
        }
        .padding(.vertical, compact ? 2.5 : 4.5)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.dayRowSpoken(item)))
    }

    // MARK: Section 6: Bottom line (Weather Consensus branding and Open-Meteo.com link)

    private var bottomLine: some View {
        HStack(alignment: .center, spacing: 6) {
            HStack(spacing: 4) {
                ThreeCircles(monochrome: !fullColor)
                    .frame(width: 13, height: 10)
                label(String(localized: "Weather Consensus", comment: "Widget footer: app name"), 10, .semibold)
                    .foregroundStyle(primaryInk)
            }
            .accessibilityElement(children: .combine)
            .background { measureBounds("brand") }
            Spacer(minLength: 4)
            Link(destination: URL(string: "https://open-meteo.com/")!) {
                label("Open-Meteo.com", 9.5, .medium)
                    .foregroundStyle(secondaryInk)
            }
            #if os(macOS)
            .buttonStyle(.plain)
            #endif
            .accessibilityLabel(Text("Weather data by Open-Meteo.com", comment: "Footer: VoiceOver label on the Open-Meteo link"))
            .background { measureBounds("credit") }
        }
    }

    // MARK: No right-now values fallback

    /// The small widget where there are no right-now values: the next day, never dashes.
    private func leadDay(_ item: WidgetDay) -> some View {
        let d = item.day
        return VStack(alignment: .leading, spacing: 1) {
            label(ValueText.dayHeading(d.date, at: entry.date, in: entry.zone), 12, .bold)
            label("\(entry.temp(d.high)) / \(entry.temp(d.low))", 20, .extraBold).widgetAccentable()
            let amount = DayRowText.amount(d, unit: entry.units.rain)
            if amount.kind != .unknown {
                label(amount.text, 10.5).foregroundStyle(secondaryInk)
            }
        }
        .accessibilityElement(children: .combine)
    }

    private func leadDayHero(_ item: WidgetDay, tempSize: CGFloat) -> some View {
        let d = item.day
        return HStack(alignment: .center, spacing: 6) {
            if let c = d.condition {
                ConditionIcon(condition: c, size: 24)
            }
            VStack(alignment: .leading, spacing: 1) {
                label(ValueText.dayHeading(d.date, at: entry.date, in: entry.zone), 11.5, .bold)
                label("\(entry.temp(d.high)) / \(entry.temp(d.low))", tempSize, .extraBold).widgetAccentable()
            }
        }
        .accessibilityElement(children: .combine)
    }

    // MARK: Lock Screen (iOS accessory families)

    #if os(iOS)
    private var extrema: String {
        // Only the values there are: never "H 6°  L –".
        let range = [entry.high.map { "H " + entry.temp($0) }, entry.low.map { "L " + entry.temp($0) }]
            .compactMap { $0 }.joined(separator: "  ")
        return entry.extremaSoFar ? range + " so far" : range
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

    /// Lock Screen: the short note ahead of the age, with the same symbol.
    private func noteAndAge(_ note: String, _ size: CGFloat) -> some View {
        HStack(spacing: 2) {
            Image(systemName: "exclamationmark.circle.fill").font(.system(size: size - 1, weight: .semibold))
            label(note + " · " + entry.age, size, .semibold)
        }
        .accessibilityElement(children: .combine)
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
    #endif
}
