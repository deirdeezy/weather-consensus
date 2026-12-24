import SwiftUI
import WidgetKit

// Shallow Look H subviews shared across all widget layouts.

struct WidgetLabel: View {
    let value: String
    let size: CGFloat
    var weight: AppFont.Weight = .medium
    var minScale: CGFloat = 0.75

    var body: some View {
        Text(verbatim: value)
            .font(.inter(size, weight))
            .lineLimit(1)
            .minimumScaleFactor(minScale)
    }
}

struct WidgetBoundsReader: View {
    let key: String
    @Environment(\.widgetBoundsCollector) private var boundsCollector

    var body: some View {
        if let collector = boundsCollector {
            let space = WidgetFace.boundsSpace
            Color.clear.onGeometryChange(for: CGRect.self, of: { $0.frame(in: .named(space)) }) { rect in
                if rect.width > 0 && rect.height > 0 {
                    collector.frames[key] = rect
                }
            }
        }
    }
}

struct WidgetPanelBackground: View {
    let fullColor: Bool
    var cornerRadius: CGFloat = 11

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        shape
            .fill(fullColor ? CedarSkyTheme.glass : .clear)
            .overlay(shape.strokeBorder(fullColor ? CedarSkyTheme.hairline : .clear))
    }
}

// MARK: Top line and Hero

struct WidgetPlaceLine: View {
    let entry: WidgetForecast
    let size: CGFloat
    var minScale: CGFloat = 0.75

    var body: some View {
        HStack(spacing: 3) {
            Image(systemName: "location.fill")
                .font(.system(size: size * 0.72, weight: .bold))
                .accessibilityHidden(true)
            WidgetLabel(value: entry.name, size: size, weight: .extraBold, minScale: minScale)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.placeSpoken))
        .background { WidgetBoundsReader(key: "place") }
    }
}

struct WidgetInfoGlyph: View {
    let consensusOnly: Bool
    let size: CGFloat
    let fullColor: Bool

    var body: some View {
        Group {
            if consensusOnly {
                NoStationInfoGlyph(size: size, monochrome: !fullColor)
            } else {
                TownBlendInfoGlyph(size: size, monochrome: !fullColor)
            }
        }
        .fixedSize()
        .accessibilityHidden(true)
        .background { WidgetBoundsReader(key: "info") }
    }
}

struct WidgetTopLine: View {
    let entry: WidgetForecast
    let placeSize: CGFloat
    let staleSize: CGFloat
    let infoSize: CGFloat
    let fullColor: Bool
    var spacing: CGFloat = 5

    var body: some View {
        HStack(alignment: .center, spacing: spacing) {
            WidgetPlaceLine(entry: entry, size: placeSize, minScale: spacing < 5 ? 0.65 : 0.75)
                .layoutPriority(1)
            Spacer(minLength: spacing < 5 ? 2 : 4)
            if entry.isStale {
                WidgetLabel(
                    value: String(localized: "Stale", comment: "Widget top line: forecast data is stale"),
                    size: staleSize,
                    weight: .semibold,
                    minScale: 0.75
                )
                .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
                .fixedSize()
                .background { WidgetBoundsReader(key: "stale") }
            }
            WidgetInfoGlyph(consensusOnly: entry.consensusOnly, size: infoSize, fullColor: fullColor)
        }
    }
}

struct WidgetBigTemperature: View {
    let text: String
    let size: CGFloat

    var body: some View {
        Text(verbatim: text)
            .font(.inter(size, .extraBold))
            .tracking(-size * 0.04)
            .lineLimit(1)
            .minimumScaleFactor(0.6)
            .widgetAccentable()
    }
}

struct WidgetCertaintyBadge: View {
    let entry: WidgetForecast
    let certainty: Int
    let tier: CertaintyTier?
    let size: CGFloat
    let fontSize: CGFloat
    let fullColor: Bool
    var labelSize: CGFloat = 8.5
    var showLabel: Bool = true

    var body: some View {
        VStack(alignment: .center, spacing: 1.5) {
            ZStack {
                if fullColor {
                    Circle().fill(WidgetSkyLook.cardNavy.color)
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
            .background { WidgetBoundsReader(key: "certainty-ring") }

            if showLabel {
                Text("Certainty", comment: "Widget hero line: label centred under today's Certainty ring")
                    .font(.inter(labelSize, .semibold))
                    .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.8)
                    .fixedSize()
                    .background { WidgetBoundsReader(key: "certainty-label") }
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.certaintySpoken(certainty, tier: tier)))
    }
}

struct WidgetLeadDaySmall: View {
    let entry: WidgetForecast
    let item: WidgetDay
    let fullColor: Bool

    var body: some View {
        let d = item.day
        let amount = DayRowText.amount(d, unit: entry.units.rain)
        VStack(alignment: .leading, spacing: 1) {
            WidgetLabel(value: ValueText.dayHeading(d.date, at: entry.date, in: entry.zone), size: 12, weight: .bold)
            WidgetLabel(value: "\(entry.temp(d.high)) / \(entry.temp(d.low))", size: 20, weight: .extraBold)
                .widgetAccentable()
            if amount.kind != .unknown {
                WidgetLabel(value: amount.text, size: 10.5)
                    .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

struct WidgetLeadDayHero: View {
    let entry: WidgetForecast
    let item: WidgetDay
    let tempSize: CGFloat

    var body: some View {
        let d = item.day
        HStack(alignment: .center, spacing: 6) {
            if let c = d.condition {
                ConditionIcon(condition: c, size: 24, sunnyBreaks: d.hasSunnyBreaks)
            }
            VStack(alignment: .leading, spacing: 1) {
                WidgetLabel(value: ValueText.dayHeading(d.date, at: entry.date, in: entry.zone), size: 11.5, weight: .bold)
                WidgetLabel(value: "\(entry.temp(d.high)) / \(entry.temp(d.low))", size: tempSize, weight: .extraBold)
                    .widgetAccentable()
            }
        }
        .accessibilityElement(children: .combine)
    }
}

struct WidgetHeroLine: View {
    let entry: WidgetForecast
    let icon: CGFloat
    let temp: CGFloat
    let word: CGFloat
    let detail: CGFloat
    let ring: CGFloat
    let ringFont: CGFloat
    let ringLabel: CGFloat
    let fullColor: Bool

    var body: some View {
        HStack(alignment: .center, spacing: 6) {
            if let lead = entry.leadDay {
                WidgetLeadDayHero(entry: entry, item: lead, tempSize: temp * 0.72)
            } else {
                currentHero
            }
            Spacer(minLength: 4)
            if let c = entry.todayCertainty {
                WidgetCertaintyBadge(
                    entry: entry, certainty: c, tier: entry.todayCertaintyTier,
                    size: ring, fontSize: ringFont, fullColor: fullColor,
                    labelSize: ringLabel, showLabel: true
                )
                .fixedSize()
            }
        }
        .background { WidgetBoundsReader(key: "hero") }
    }

    @ViewBuilder
    private var currentHero: some View {
        if let c = entry.condition {
            ConditionIcon(condition: c, night: entry.night, size: icon)
        }
        if entry.current != nil {
            WidgetBigTemperature(text: entry.temp(entry.current), size: temp)
                .fixedSize(horizontal: true, vertical: false)
        }
        VStack(alignment: .leading, spacing: 1) {
            if let c = entry.condition {
                WidgetLabel(value: ConditionText.day(c), size: word, weight: .bold)
            }
            if let line = entry.heroDetailLine {
                WidgetLabel(value: line, size: detail, weight: .medium, minScale: 0.72)
                    .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

// MARK: Middle strip (alerts, not-checked, stats)

struct WidgetMiddleStrip: View {
    let entry: WidgetForecast
    let stripHeight: CGFloat
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        Group {
            if let event = entry.alert {
                WidgetAlertStrip(
                    event: event,
                    extraCount: max(0, entry.alerts.count - 1),
                    checkNote: entry.checkNote,
                    compact: false,
                    isFullColorMode: isFullColorMode
                )
                .background { WidgetBoundsReader(key: "warning-0") }
            } else if let note = entry.checkNote {
                WidgetNotCheckedStrip(note: note, compact: false, fullColor: fullColor, isFullColorMode: isFullColorMode)
                    .background { WidgetBoundsReader(key: "not-checked") }
            } else {
                WidgetStatsRow(entry: entry, fullColor: fullColor)
                    .background { WidgetBoundsReader(key: "stats") }
            }
        }
        .frame(maxWidth: .infinity, minHeight: stripHeight, maxHeight: stripHeight)
    }
}

struct WidgetStatsRow: View {
    let entry: WidgetForecast
    let fullColor: Bool

    var body: some View {
        HStack(spacing: 6) {
            if let wind = entry.windText {
                WidgetStatItem(symbol: "wind", tint: Palette.windTint, text: wind,
                               spoken: entry.windSpoken ?? wind, fullColor: fullColor)
            }
            if let rain = entry.rain24hText {
                if entry.windText != nil { Spacer(minLength: 2) }
                WidgetStatItem(symbol: entry.rain24hSnow ? "snowflake" : "drop.fill",
                               tint: entry.rain24hSnow ? Palette.white : Palette.rain,
                               text: rain, spoken: entry.rain24hSpoken ?? rain, fullColor: fullColor)
            }
            if let sun = entry.sunText {
                if entry.windText != nil || entry.rain24hText != nil { Spacer(minLength: 2) }
                WidgetStatItem(symbol: entry.sunSymbol, tint: ConditionIcon.sun,
                               text: sun, spoken: sun, fullColor: fullColor)
            }
        }
        .padding(.horizontal, 8)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
        .background(WidgetPanelBackground(fullColor: fullColor, cornerRadius: 8))
    }
}

private struct WidgetStatItem: View {
    let symbol: String
    let tint: RGB
    let text: String
    let spoken: String
    let fullColor: Bool

    var body: some View {
        HStack(spacing: 3) {
            Image(systemName: symbol)
                .font(.system(size: 10, weight: .semibold))
                .foregroundStyle(fullColor ? Color(tint) : .primary)
                .accessibilityHidden(true)
            WidgetLabel(value: text, size: 10, weight: .semibold, minScale: 0.72)
                .foregroundStyle(fullColor ? .white : .primary)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }
}

struct WidgetAlertStrip: View {
    let event: EcccAlerts.Event
    let extraCount: Int
    let checkNote: WidgetCheckNote?
    let compact: Bool
    let isFullColorMode: Bool

    var body: some View {
        let text = event.description ?? ""
        let fontSize: CGFloat = compact ? 8.5 : 10
        let spokenParts = [
            "Environment Canada · " + text,
            extraCount > 0 ? WidgetForecast.extraAlertsText(extraCount) : nil,
            checkNote?.full,
        ].compactMap { $0 }
        HStack(spacing: 4) {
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
        .foregroundStyle(isFullColorMode ? Color(event.level.text) : .primary)
        .background(
            isFullColorMode ? Color(event.level.fill) : .primary.opacity(0.15),
            in: RoundedRectangle(cornerRadius: compact ? 5 : 8, style: .continuous)
        )
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spokenParts.joined(separator: ". ")))
    }
}

struct WidgetNotCheckedStrip: View {
    let note: WidgetCheckNote
    let compact: Bool
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        let fontSize: CGFloat = compact ? 8.5 : 10
        let shape = RoundedRectangle(cornerRadius: compact ? 5 : 8, style: .continuous)
        ViewThatFits(in: .horizontal) {
            WidgetNotCheckedRow(text: note.full, fontSize: fontSize, compact: compact, fixed: true)
            WidgetNotCheckedRow(text: note.compact, fontSize: fontSize, compact: compact, fixed: true)
            WidgetNotCheckedRow(text: note.short, fontSize: fontSize, compact: compact, fixed: true)
            WidgetNotCheckedRow(text: note.short, fontSize: fontSize, compact: compact, fixed: false)
        }
        .padding(.horizontal, compact ? 5 : 8)
        .padding(.vertical, compact ? 2 : 0)
        .frame(maxWidth: .infinity, maxHeight: compact ? nil : .infinity, alignment: .leading)
        .foregroundStyle(isFullColorMode ? .white : .primary)
        .background(isFullColorMode ? CedarSkyTheme.glass : .primary.opacity(0.15), in: shape)
        .overlay(shape.strokeBorder(isFullColorMode ? Color.white.opacity(fullColor ? 0.32 : 0.2) : .clear))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: note.full))
    }
}

private struct WidgetNotCheckedRow: View {
    let text: String
    let fontSize: CGFloat
    let compact: Bool
    let fixed: Bool

    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: "exclamationmark.circle.fill")
                .font(.system(size: compact ? 8 : 9.5, weight: .bold))
                .accessibilityHidden(true)
            if fixed {
                Text(verbatim: text).font(.inter(fontSize, .bold)).lineLimit(1).fixedSize()
            } else {
                Text(verbatim: text).font(.inter(fontSize, .bold)).lineLimit(1).minimumScaleFactor(0.7)
            }
        }
    }
}

// MARK: Next 24 hours (Look H glass navy day-part tiles)

struct WidgetDayPartsRow: View {
    let entry: WidgetForecast
    let compact: Bool
    let fullColor: Bool

    @Environment(\.colorSchemeContrast) private var contrast
    @ScaledMetric(relativeTo: .body) private var typeScale: CGFloat = 1

    var body: some View {
        if compact {
            HStack(spacing: 5) {
                ForEach(entry.dayParts) { part in
                    WidgetCompactDayPartTile(entry: entry, part: part, fullColor: fullColor, plain: contrast == .increased)
                }
            }
        } else {
            GeometryReader { g in
                WidgetFullDayPartsCanvas(
                    entry: entry,
                    size: g.size,
                    typeScale: typeScale,
                    fullColor: fullColor,
                    increasedContrast: contrast == .increased
                )
            }
        }
    }
}

private struct WidgetFullTileMetrics {
    let tall: Bool
    let topPad: CGFloat
    let vGap: CGFloat
    let nameSize: CGFloat
    let iconSize: CGFloat
    let wordSize: CGFloat
    let wordBandHeight: CGFloat
    let tempSize: CGFloat
    let tempHPad: CGFloat
    let tempVPad: CGFloat
    let amountSize: CGFloat
    let chanceSize: CGFloat
    let bottomPad: CGFloat
    let topBlockHeight: CGFloat
    let bottomPillHeight: CGFloat
    let tempTop: CGFloat
    let tempBottom: CGFloat
    let markScale: Double

    init(height h: CGFloat, typeScale: CGFloat) {
        let s = max(typeScale, 0.85)
        let tall = h >= 165
        let topPad: CGFloat = tall ? 6 : 3.5
        let vGap: CGFloat = tall ? 2 : 1
        let nameSize: CGFloat = tall ? 10 : 8.5
        let iconSize: CGFloat = tall ? 23 : 16
        let wordSize: CGFloat = tall ? 9 : 7.5
        let wordBandHeight = tall ? (wordSize * s * 1.24 * 2 + 3) : (wordSize * s * 1.24 + 2.5)
        let nameHeight = nameSize * s * 1.24
        let iconHeight = iconSize * s
        let topBlockHeight = topPad + nameHeight + vGap + iconHeight + vGap + wordBandHeight

        let bottomPad: CGFloat = tall ? 5 : 3.5
        let amountSize: CGFloat = tall ? 10 : 8.5
        let chanceSize: CGFloat = tall ? 8.5 : 7.5
        let bottomVPad: CGFloat = tall ? 2 : 1
        let bottomPillHeight = (amountSize + chanceSize) * s * 1.24 + bottomVPad * 2
        let bottomBlockHeight = bottomPad + bottomPillHeight

        let tempSize: CGFloat = tall ? 13.5 : 11.5
        let tempHPad: CGFloat = tall ? 7 : 6
        let tempVPad: CGFloat = tall ? 2 : 1
        let tempHeight = tempSize * s * 1.24 + tempVPad * 2
        let halfTemp = tempHeight / 2

        let safeTop = topBlockHeight + halfTemp + 2
        let safeBottom = h - bottomBlockHeight - halfTemp - 2
        let maxTravel: CGFloat = tall ? 24 : 16
        let tempTop: CGFloat
        let tempBottom: CGFloat
        if safeBottom <= safeTop {
            let mid = max(halfTemp, (safeTop + safeBottom) / 2)
            tempTop = mid
            tempBottom = mid
        } else {
            let avail = safeBottom - safeTop
            let travel = min(avail, maxTravel)
            let slack = avail - travel
            tempTop = safeTop + min(slack * 0.25, tall ? 4 : 3)
            tempBottom = tempTop + travel
        }
        let markScale = min(1.0, max(0.65, Double(h) / DayPartLook.windowHeight(fog: false)))
        self.tall = tall
        self.topPad = topPad
        self.vGap = vGap
        self.nameSize = nameSize
        self.iconSize = iconSize
        self.wordSize = wordSize
        self.wordBandHeight = wordBandHeight
        self.tempSize = tempSize
        self.tempHPad = tempHPad
        self.tempVPad = tempVPad
        self.amountSize = amountSize
        self.chanceSize = chanceSize
        self.bottomPad = bottomPad
        self.topBlockHeight = topBlockHeight
        self.bottomPillHeight = bottomPillHeight
        self.tempTop = tempTop
        self.tempBottom = tempBottom
        self.markScale = markScale
    }
}

private struct WidgetFullDayPartsCanvas: View {
    let entry: WidgetForecast
    let size: CGSize
    let typeScale: CGFloat
    let fullColor: Bool
    let increasedContrast: Bool

    var body: some View {
        let parts = entry.dayParts
        let n = CGFloat(parts.count)
        let gap: CGFloat = 5
        let tileW = n > 0 ? max(0, (size.width - gap * (n - 1)) / n) : 0
        let metrics = WidgetFullTileMetrics(height: size.height, typeScale: typeScale)
        let pts = DayPartLook.tempPoints(
            for: parts, rowWidth: Double(size.width), gap: Double(gap),
            top: Double(metrics.tempTop), bottom: Double(metrics.tempBottom)
        )
        ZStack(alignment: .topLeading) {
            HStack(spacing: gap) {
                ForEach(parts) { part in
                    WidgetFullDayPartTile(
                        entry: entry, part: part, metrics: metrics,
                        tileHeight: size.height, fullColor: fullColor,
                        increasedContrast: increasedContrast
                    )
                    .frame(width: tileW, height: size.height)
                }
            }
            if pts.count >= 2 {
                WidgetTempCurve(points: pts, fullColor: fullColor)
            }
            ForEach(Array(parts.enumerated()), id: \.element.id) { index, part in
                WidgetTempPill(
                    text: entry.temp(part.temp),
                    size: metrics.tempSize,
                    hPad: metrics.tempHPad,
                    vPad: metrics.tempVPad,
                    solid: true,
                    fullColor: fullColor
                )
                .position(pts[index])
                .accessibilityHidden(true)
            }
        }
    }
}

private struct WidgetTempCurve: View {
    let points: [CGPoint]
    let fullColor: Bool

    var body: some View {
        ZStack {
            DayPartLook.tempCurvePath(through: points)
                .stroke(
                    fullColor ? Color.white.opacity(0.75) : Color.primary.opacity(0.5),
                    style: StrokeStyle(lineWidth: fullColor ? 1.6 : 1.5, lineCap: .round, dash: [2, 4])
                )
            if !fullColor {
                ForEach(Array(points.enumerated()), id: \.offset) { _, pt in
                    Capsule()
                        .frame(width: 34, height: 18)
                        .position(pt)
                        .blendMode(.destinationOut)
                }
            }
        }
        .compositingGroup()
        .accessibilityHidden(true)
    }
}

private struct WidgetTempPill: View {
    let text: String
    let size: CGFloat
    let hPad: CGFloat
    let vPad: CGFloat
    let solid: Bool
    let fullColor: Bool

    var body: some View {
        WidgetLabel(value: text, size: size, weight: .extraBold, minScale: 0.75)
            .foregroundStyle(fullColor ? .white : .primary)
            .padding(.horizontal, hPad)
            .padding(.vertical, vPad)
            .background(Capsule().fill(fullColor ? WidgetSkyLook.cardNavy.color.opacity(solid ? 0.96 : 0.85) : .clear))
            .overlay(Capsule().strokeBorder(fullColor ? Color.white.opacity(0.28) : Color.primary.opacity(0.3)))
    }
}

private struct WidgetWaterFill: View {
    let snow: Bool
    let plain: Bool
    let fullColor: Bool

    var body: some View {
        if !fullColor {
            Rectangle().fill(Color.primary.opacity(0.22))
        } else {
            Canvas { ctx, size in
                let rect = CGRect(origin: .zero, size: size)
                let colors: [Color] = snow
                    ? [Color.white.opacity(0.55), Color.white.opacity(0.28)]
                    : [WidgetSkyLook.dayRainTop.color.opacity(0.72), WidgetSkyLook.dayRainBottom.color.opacity(0.92)]
                ctx.fill(
                    Path(rect),
                    with: .linearGradient(Gradient(colors: colors), startPoint: .zero, endPoint: CGPoint(x: 0, y: size.height))
                )
                var topLine = Path()
                topLine.move(to: CGPoint(x: 0, y: 0.75))
                topLine.addLine(to: CGPoint(x: size.width, y: 0.75))
                let lineAlpha = plain ? 1.0 : (snow ? 0.85 : 0.75)
                let lineColor = snow ? Color.white.opacity(lineAlpha) : Palette.rain.color.opacity(lineAlpha)
                ctx.stroke(topLine, with: .color(lineColor), style: StrokeStyle(lineWidth: plain ? 1.5 : 1, lineCap: .round))
            }
        }
    }
}

private struct WidgetPrecipMarks: View {
    let slot: Int
    let total: Double
    let snow: Bool
    let strong: Bool
    let topInset: CGFloat
    let waterHeight: CGFloat
    let pillHeight: CGFloat
    let pillBottom: CGFloat
    let markScale: Double
    let monochrome: Bool

    var body: some View {
        Canvas { ctx, size in
            let step = PrecipLook.step(total)
            let surface = Double(size.height) - Double(waterHeight)
            let marks = PrecipLook.marks(
                slot: slot, total: total, snow: snow, width: Double(size.width),
                surface: surface, fog: false, top: Double(topInset), sizeScale: markScale
            )
            let alpha = PrecipLook.opacity(step, strong: strong)
            if !monochrome {
                ctx.addFilter(.shadow(color: WidgetSkyLook.cardNavy.color.opacity(strong ? 0.6 : 0.35), radius: 0.8))
            }
            let tan = Foundation.tan(PrecipLook.slantDegrees * .pi / 180)
            let pillW = min(64, size.width - 8)
            let pill = CGRect(x: (size.width - pillW) / 2, y: size.height - pillBottom - pillHeight,
                              width: pillW, height: pillHeight)
            let lineWidth = PrecipLook.width(step, strong: strong) * (markScale < 1 ? max(0.85, markScale) : 1)
            for m in marks {
                let box = snow
                    ? CGRect(x: m.x - m.size / 2, y: m.y - m.size / 2, width: m.size, height: m.size)
                    : CGRect(x: m.x - m.size * tan, y: m.y, width: m.size * tan, height: m.size)
                if box.insetBy(dx: -1.5, dy: -1.5).intersects(pill) { continue }
                let color = monochrome
                    ? Color.primary.opacity(alpha * m.fade * 0.6)
                    : Color.white.opacity(alpha * m.fade * 0.85)
                if snow {
                    let r = m.size / 2
                    ctx.fill(Path(ellipseIn: CGRect(x: m.x - r, y: m.y - r, width: m.size, height: m.size)), with: .color(color))
                } else {
                    var line = Path()
                    line.move(to: CGPoint(x: m.x, y: m.y))
                    line.addLine(to: CGPoint(x: m.x - m.size * tan, y: m.y + m.size))
                    ctx.stroke(line, with: .color(color), style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                }
            }
        }
    }
}

private struct WidgetCompactDayPartTile: View {
    let entry: WidgetForecast
    let part: DayPart
    let fullColor: Bool
    let plain: Bool

    var body: some View {
        let total = part.total ?? 0
        let wet = total >= 0.05
        let shape = RoundedRectangle(cornerRadius: 8, style: .continuous)
        ZStack {
            fullColor ? CedarSkyTheme.glass : Color.primary.opacity(0.12)
            if wet {
                GeometryReader { g in
                    let waterH = WidgetFace.tileWaterHeight(amount: total, tileHeight: g.size.height)
                    WidgetWaterFill(snow: part.isSnow, plain: plain, fullColor: fullColor)
                        .frame(height: waterH)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
                }
                .accessibilityHidden(true)
            }
            VStack(spacing: 1) {
                WidgetLabel(value: part.name, size: 8, weight: .bold, minScale: 0.72)
                    .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
                Spacer(minLength: 0)
                HStack(spacing: 2.5) {
                    if part.condition != nil {
                        ConditionIcon(
                            condition: part.condition,
                            night: entry.nightDayParts.contains(part.id),
                            size: 13,
                            cloudPct: part.peakCloudPct,
                            rate: part.peakRate
                        )
                    }
                    WidgetTempPill(text: entry.temp(part.temp), size: 10.5, hPad: 5, vPad: 0.5, solid: false, fullColor: fullColor)
                }
                Spacer(minLength: 0)
                WidgetLabel(value: entry.dayPartAmount(part), size: 8, weight: .bold, minScale: 0.72)
                    .foregroundStyle(fullColor ? .white : .primary)
                    .padding(.horizontal, 4)
                    .padding(.vertical, 0.5)
                    .background(RoundedRectangle(cornerRadius: 5, style: .continuous)
                        .fill(fullColor ? WidgetSkyLook.cardNavy.color.opacity(0.85) : .clear))
                    .overlay(RoundedRectangle(cornerRadius: 5, style: .continuous)
                        .strokeBorder(fullColor ? CedarSkyTheme.hairline : Color.primary.opacity(0.25)))
            }
            .padding(.horizontal, 2.5)
            .padding(.vertical, 2.5)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .clipShape(shape)
        .overlay(shape.strokeBorder(fullColor ? CedarSkyTheme.hairline : Color.primary.opacity(0.2)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.dayPartSpoken(part)))
    }
}

private struct WidgetFullDayPartTile: View {
    let entry: WidgetForecast
    let part: DayPart
    let metrics: WidgetFullTileMetrics
    let tileHeight: CGFloat
    let fullColor: Bool
    let increasedContrast: Bool

    var body: some View {
        let total = part.total ?? 0
        let wet = total >= 0.05
        let waterH = WidgetFace.tileWaterHeight(amount: total, tileHeight: tileHeight)
        let shape = RoundedRectangle(cornerRadius: 10, style: .continuous)
        ZStack(alignment: .top) {
            fullColor ? CedarSkyTheme.glass : Color.primary.opacity(0.12)
            if wet {
                WidgetPrecipMarks(
                    slot: part.slot, total: total, snow: part.isSnow, strong: increasedContrast,
                    topInset: metrics.topBlockHeight, waterHeight: waterH,
                    pillHeight: metrics.bottomPillHeight, pillBottom: metrics.bottomPad,
                    markScale: metrics.markScale, monochrome: !fullColor
                )
                .accessibilityHidden(true)
                WidgetWaterFill(snow: part.isSnow, plain: increasedContrast, fullColor: fullColor)
                    .frame(height: waterH)
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
                    .accessibilityHidden(true)
            }
            headerContent
            amountPill
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .clipShape(shape)
        .overlay(shape.strokeBorder(fullColor ? CedarSkyTheme.hairline : Color.primary.opacity(0.2)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.dayPartSpoken(part)))
    }

    private var headerContent: some View {
        VStack(spacing: metrics.vGap) {
            WidgetLabel(value: part.name, size: metrics.nameSize, weight: .bold, minScale: 0.72)
                .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
            ConditionIcon(
                condition: part.condition,
                night: entry.nightDayParts.contains(part.id),
                size: metrics.iconSize,
                cloudPct: part.peakCloudPct,
                rate: part.peakRate
            )
            Text(verbatim: part.word ?? "")
                .font(.inter(metrics.wordSize, .medium))
                .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
                .multilineTextAlignment(.center)
                .lineLimit(metrics.tall ? 2 : 1)
                .minimumScaleFactor(0.62)
                .opacity(part.word == nil ? 0 : 1)
                .frame(maxWidth: .infinity)
                .frame(height: metrics.wordBandHeight, alignment: .top)
        }
        .padding(.top, metrics.topPad)
        .padding(.horizontal, 2.5)
    }

    private var amountPill: some View {
        VStack(spacing: 0) {
            WidgetLabel(value: entry.dayPartAmount(part), size: metrics.amountSize, weight: .extraBold, minScale: 0.7)
                .foregroundStyle(fullColor ? .white : .primary)
            if let chance = part.chance {
                WidgetLabel(value: ValueText.percent(chance), size: metrics.chanceSize, weight: .semibold, minScale: 0.7)
                    .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary.opacity(0.8))
            }
        }
        .padding(.horizontal, metrics.tall ? 6 : 4.5)
        .padding(.vertical, metrics.tall ? 2 : 1)
        .background(RoundedRectangle(cornerRadius: metrics.tall ? 7 : 5.5, style: .continuous)
            .fill(fullColor ? WidgetSkyLook.cardNavy.color.opacity(0.88) : .clear))
        .overlay(RoundedRectangle(cornerRadius: metrics.tall ? 7 : 5.5, style: .continuous)
            .strokeBorder(fullColor ? CedarSkyTheme.hairline : Color.primary.opacity(0.25)))
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
        .padding(.horizontal, 2.5)
        .padding(.bottom, metrics.bottomPad)
    }
}

// MARK: Day rows and two-column 14-day panel

struct WidgetDaysPanel: View {
    let entry: WidgetForecast
    let items: [WidgetDay]
    let fullColor: Bool
    var compact: Bool = false

    var body: some View {
        let hasCertainty = items.contains { $0.certainty != nil }
        VStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                if index > 0 {
                    Rectangle()
                        .fill(fullColor ? CedarSkyTheme.hairline : Color.primary.opacity(0.15))
                        .frame(height: 1)
                }
                WidgetDayRow(entry: entry, item: item, showCertaintyColumn: hasCertainty,
                             compact: compact, fullColor: fullColor)
            }
        }
        .padding(.horizontal, compact ? 6 : 9)
        .padding(.vertical, compact ? 2 : 3)
        .background(WidgetPanelBackground(fullColor: fullColor))
    }
}

struct WidgetTwoColumnDaysPanel: View {
    let entry: WidgetForecast
    let items: [WidgetDay]
    let fullColor: Bool

    var body: some View {
        let split = (items.count + 1) / 2
        let firstHalf = Array(items.prefix(split))
        let secondHalf = Array(items.dropFirst(split))
        HStack(alignment: .top, spacing: 6) {
            WidgetDaysPanel(entry: entry, items: firstHalf, fullColor: fullColor, compact: true)
            if !secondHalf.isEmpty {
                WidgetDaysPanel(entry: entry, items: secondHalf, fullColor: fullColor, compact: true)
            }
        }
    }
}

private struct WidgetDayRow: View {
    let entry: WidgetForecast
    let item: WidgetDay
    let showCertaintyColumn: Bool
    let compact: Bool
    let fullColor: Bool

    var body: some View {
        let d = item.day
        let dayLabel = compact ? ValueText.weekday(d.date) : ValueText.dayHeading(d.date, at: entry.date, in: entry.zone)
        let amount = DayRowText.amount(d, unit: entry.units.rain)
        let amountText = amount.snowText.map { "\(amount.text) · \($0)" } ?? amount.text
        let secondaryInk: Color = fullColor ? CedarSkyTheme.secondary : .primary
        let theme = entry.sky.theme
        HStack(spacing: compact ? 2.5 : 6) {
            WidgetLabel(value: dayLabel, size: compact ? 9.5 : 11.5, weight: .bold)
                .frame(width: compact ? 25 : 62, alignment: .leading)
            ConditionIcon(condition: d.condition, size: compact ? 13 : 16, sunnyBreaks: d.hasSunnyBreaks)
            HStack(spacing: compact ? 1 : 2) {
                WidgetLabel(value: entry.temp(d.high), size: compact ? 10 : 11.5, weight: .bold)
                WidgetLabel(value: "/", size: compact ? 9 : 10.5, weight: .medium).foregroundStyle(secondaryInk)
                WidgetLabel(value: entry.temp(d.low), size: compact ? 9.5 : 11, weight: .medium).foregroundStyle(secondaryInk)
            }
            .monospacedDigit()
            Spacer(minLength: 2)
            if amount.kind != .unknown {
                WidgetLabel(value: amountText, size: compact ? 9 : 10.5, weight: .medium)
                    .foregroundStyle(secondaryInk)
                    .monospacedDigit()
            }
            if showCertaintyColumn {
                certaintyCell(item.certainty, tier: d.certaintyTier, theme: theme)
            }
        }
        .padding(.vertical, compact ? 2.5 : 3.5)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: entry.dayRowSpoken(item)))
    }

    @ViewBuilder
    private func certaintyCell(_ certainty: Int?, tier: CertaintyTier?, theme: CedarSkyTheme) -> some View {
        if compact {
            if let c = certainty {
                WidgetLabel(value: ValueText.percent(c), size: 9.5, weight: .bold)
                    .monospacedDigit()
                    .foregroundStyle(fullColor ? Color(theme.ring(tier)) : .primary)
                    .frame(width: 24, alignment: .trailing)
            } else {
                Color.clear.frame(width: 24, height: 1)
            }
        } else {
            if let c = certainty {
                HStack(spacing: 4) {
                    CertaintyRing(certainty: c, tier: tier, lineWidth: 2, monochrome: !fullColor)
                        .frame(width: 15, height: 15)
                    WidgetLabel(value: ValueText.percent(c), size: 11, weight: .bold)
                        .monospacedDigit()
                        .foregroundStyle(fullColor ? .white : .primary)
                }
                .frame(width: 50, alignment: .trailing)
            } else {
                Color.clear.frame(width: 50, height: 1)
            }
        }
    }
}

// MARK: Footer

struct WidgetFooter: View {
    let fullColor: Bool

    var body: some View {
        HStack(alignment: .center, spacing: 6) {
            HStack(spacing: 4) {
                ThreeCircles(monochrome: !fullColor)
                    .frame(width: 13, height: 10)
                WidgetLabel(
                    value: String(localized: "Cedar Sky", comment: "Widget footer: app name"),
                    size: 10,
                    weight: .semibold
                )
                .foregroundStyle(fullColor ? .white : .primary)
            }
            .accessibilityElement(children: .combine)
            .background { WidgetBoundsReader(key: "brand") }
            Spacer(minLength: 4)
            Link(destination: URL(string: "https://open-meteo.com/")!) {
                WidgetLabel(value: "Open-Meteo.com", size: 9.5, weight: .semibold)
                    .foregroundStyle(fullColor ? CedarSkyTheme.link.color : .primary)
            }
            #if os(macOS)
            .buttonStyle(.plain)
            #endif
            .accessibilityLabel(Text("Weather data by Open-Meteo.com", comment: "Footer: VoiceOver label on the Open-Meteo link"))
            .background { WidgetBoundsReader(key: "credit") }
        }
    }
}

// MARK: Lock Screen (iOS accessory families, system-tinted)

#if os(iOS)
private extension WidgetForecast {
    var accessoryExtrema: String {
        let range = [high.map { "H " + temp($0) }, low.map { "L " + temp($0) }]
            .compactMap { $0 }.joined(separator: "  ")
        return extremaSoFar ? range + " so far" : range
    }
}

struct WidgetInlineView: View {
    let entry: WidgetForecast

    var body: some View {
        Text(verbatim: entry.inlineText)
            .font(.caption)
            .lineLimit(1)
            .minimumScaleFactor(0.8)
    }
}

struct WidgetRectangularView: View {
    let entry: WidgetForecast
    let isFullColorMode: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            if let e = entry.alert {
                WidgetLockBanner(event: e, extra: entry.extraAlerts, isFullColorMode: isFullColorMode)
            } else if entry.leadDay != nil {
                WidgetLabel(value: entry.name, size: 15, weight: .bold)
            } else {
                WidgetLabel(value: entry.nameAndNow, size: 15, weight: .bold)
            }
            if let lead = entry.leadDay {
                WidgetLabel(value: entry.leadLine(lead), size: 12)
            } else {
                WidgetLabel(value: entry.accessoryExtrema + (entry.wetCall.map { " · " + $0 } ?? ""), size: 12)
            }
            if let note = entry.checkNote {
                WidgetLockNoteAndAge(note: note.short, age: entry.age, size: 11)
            } else {
                WidgetLabel(value: entry.age, size: 11, weight: .semibold)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

private struct WidgetLockBanner: View {
    let event: EcccAlerts.Event
    let extra: String?
    let isFullColorMode: Bool

    var body: some View {
        HStack(spacing: 3) {
            Image(systemName: "exclamationmark.triangle.fill").font(.caption2)
            Text(verbatim: event.description ?? "")
                .font(.inter(11, .bold))
                .lineLimit(2)
                .minimumScaleFactor(0.75)
            if let extra {
                Text(verbatim: extra).font(.inter(10, .bold)).lineLimit(1).fixedSize()
            }
        }
        .padding(.horizontal, 5)
        .padding(.vertical, 2)
        .foregroundStyle(isFullColorMode ? Color(event.level.text) : .primary)
        .background(isFullColorMode ? Color(event.level.fill) : .primary.opacity(0.15), in: RoundedRectangle(cornerRadius: 4))
        .accessibilityLabel(Text(verbatim: ["Environment Canada · " + (event.description ?? ""), extra]
            .compactMap { $0 }.joined(separator: ". ")))
    }
}

private struct WidgetLockNoteAndAge: View {
    let note: String
    let age: String
    let size: CGFloat

    var body: some View {
        HStack(spacing: 2) {
            Image(systemName: "exclamationmark.circle.fill")
                .font(.system(size: size - 1, weight: .semibold))
            WidgetLabel(value: note + " · " + age, size: size, weight: .semibold)
        }
        .accessibilityElement(children: .combine)
    }
}

struct WidgetCircularView: View {
    let entry: WidgetForecast

    var body: some View {
        ZStack {
            if let now = entry.current, let low = entry.low, let high = entry.high, high > low, entry.alert == nil {
                let fraction = min(1, max(0, (now - low) / (high - low)))
                Circle().trim(from: 0, to: 0.8)
                    .stroke(.primary.opacity(0.28), style: .init(lineWidth: 3, lineCap: .round))
                    .rotationEffect(.degrees(126))
                Circle().trim(from: 0, to: 0.8 * fraction)
                    .stroke(.primary, style: .init(lineWidth: 3, lineCap: .round))
                    .rotationEffect(.degrees(126))
                    .widgetAccentable()
            }
            centerContent.padding(3)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text(verbatim: [
            entry.name,
            entry.alert?.description ?? entry.leadDay.map(entry.leadLine) ?? entry.current.map(entry.temp),
            entry.extraAlerts,
            entry.checkNote?.short,
            entry.leadDay == nil ? entry.accessoryExtrema : nil,
            entry.age,
        ].compactMap { $0 }.joined(separator: ", ")))
    }

    private var centerContent: some View {
        VStack(spacing: 1) {
            if let e = entry.alert {
                Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(Color(e.level.fill))
                WidgetLabel(value: (e.colour ?? "") + " " + (e.type ?? "Alert"), size: 9, weight: .bold)
                if let headline = e.description {
                    let hazard = headline.components(separatedBy: " - ").last ?? headline
                    WidgetLabel(value: (headline.hasPrefix("SAMPLE") ? "SAMPLE " : "") + hazard, size: 8, weight: .semibold)
                }
                if let note = entry.checkNote { WidgetLabel(value: note.short, size: 8, weight: .bold) }
            } else if let lead = entry.leadDay {
                WidgetLabel(value: ValueText.weekday(lead.day.date), size: 9, weight: .bold)
                WidgetLabel(value: entry.temp(lead.day.high), size: 16, weight: .bold)
                WidgetLabel(value: entry.temp(lead.day.low), size: 9)
            } else if entry.current != nil {
                WidgetLabel(value: entry.temp(entry.current), size: 18, weight: .bold)
                if entry.high != nil || entry.low != nil {
                    WidgetLabel(value: "\(entry.temp(entry.low)) / \(entry.temp(entry.high))", size: 9)
                }
            } else {
                if let high = entry.high { WidgetLabel(value: "H " + entry.temp(high), size: 14, weight: .bold) }
                if let low = entry.low { WidgetLabel(value: "L " + entry.temp(low), size: 11) }
            }
            WidgetLabel(value: entry.age, size: 9, weight: .semibold)
        }
    }
}
#endif
