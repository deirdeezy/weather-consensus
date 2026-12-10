import Foundation
import SwiftUI

// Shared views and day-part models used by both the app screens and the iOS/Mac widgets.

/// The Certainty ring: track plus an arc for Certainty %, in the tier colour (canvas: track white at 18%).
struct CertaintyRing: View {
    let certainty: Int?
    let tier: CertaintyTier?
    var lineWidth: CGFloat = 3
    var monochrome = false

    var body: some View {
        ZStack {
            Circle()
                .stroke(monochrome ? Color.primary.opacity(0.24) : Color.white.opacity(0.18), lineWidth: lineWidth)
            Circle()
                .trim(from: 0, to: Double(certainty ?? 0) / 100)
                .stroke(monochrome ? Color.primary : Color(Palette.tier(tier)),
                        style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                .rotationEffect(.degrees(-90))
        }
        .padding(lineWidth / 2)
    }
}

/// The three-circle mark, small, in the canvas colours (Settings "How Consensus works", About tile, widgets).
struct ThreeCircles: View {
    var monochrome = false

    var body: some View {
        Canvas { context, size in
            let scale = min(size.width / 28, size.height / 22)
            let colours = [RGB(0xFF5A5F), RGB(0x4C8DFF), RGB(0x3DD68C)]
            for (index, centre) in [(9.0, 8.0), (19.0, 8.0), (14.0, 15.0)].enumerated() {
                let rect = CGRect(x: (centre.0 - 6.2) * scale, y: (centre.1 - 6.2) * scale,
                                  width: 12.4 * scale, height: 12.4 * scale)
                let fill: GraphicsContext.Shading = monochrome
                    ? .color(Color.primary.opacity(0.75))
                    : .color(Color(colours[index]).opacity(0.9))
                context.fill(Path(ellipseIn: rect), with: fill)
            }
        }
        .aspectRatio(28 / 22, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// One part of the day: night (0 to 6), morning (6 to 12), afternoon (12 to 18) or evening (18 to 24), at the
/// place's local time.
nonisolated struct DayPart: Identifiable, Equatable, Sendable {
    let id: String
    let slot: Int
    let hours: [ForecastHour]

    var name: String {
        switch slot {
        case 0: String(localized: "Night", comment: "Part of the day, midnight to 6 AM")
        case 1: String(localized: "Morning", comment: "Part of the day, 6 AM to noon")
        case 2: String(localized: "Afternoon", comment: "Part of the day, noon to 6 PM")
        default: String(localized: "Evening", comment: "Part of the day, 6 PM to midnight")
        }
    }

    /// Mean temperature of its hours, deg C.
    var temp: Double? {
        let t = hours.compactMap(\.temp)
        return t.isEmpty ? nil : t.reduce(0, +) / Double(t.count)
    }

    /// Total precipitation, mm. Nil when any hour has no amount: unknown is never "Dry" (to-do #58).
    var total: Double? {
        let amounts = hours.compactMap(\.precipMM)
        guard !hours.isEmpty, amounts.count == hours.count else { return nil }
        return amounts.reduce(0, +)
    }
    var chance: Int? { hours.compactMap(\.precipChance).max() }
    var wettest: ForecastHour? { hours.max { ($0.precipMM ?? 0) < ($1.precipMM ?? 0) } }

    /// Hours with rain or snow of at least 0.1 mm: what makes the part wet.
    var wetHours: [ForecastHour] {
        hours.filter { $0.condition?.isPrecipitation == true && ($0.precipMM ?? 0) >= 0.1 }
    }

    /// The part's condition: when it is wet, the kind of its wet hours as the summary line classes them (all snow is
    /// snow, any mix is rain and snow, otherwise rain); when dry, the most common one.
    var condition: WeatherCondition? {
        let wet = wetHours
        if !wet.isEmpty { return DaySummary.kind(wet) }
        let counts = Dictionary(grouping: hours.compactMap(\.condition), by: { $0 })
        return counts.max { $0.value.count < $1.value.count }?.key
    }

    /// The hours the word and the icon's rain band are read from: the wet hours, or, for a part whose most common
    /// condition is rain or snow with under 0.1 mm in any hour, the hours of that condition.
    private var kindHours: [ForecastHour] {
        let wet = wetHours
        guard wet.isEmpty, let c = condition, c.isPrecipitation else { return wet }
        return hours.filter { $0.condition == c }
    }

    /// Peak hourly rate of those hours, mm/h: picks the icon's rain band, as `word` does.
    var peakRate: Double? {
        let k = kindHours
        return k.isEmpty ? wettest.flatMap(DaySummary.rate) : k.compactMap(DaySummary.rate).max()
    }

    /// The tile's word (to-do #98): the summary line's kind when wet ("Light rain", "Heavy rain at times", "Snow"),
    /// otherwise the app's sky word ("Clear", "Partly cloudy", "Cloudy"). Nil with no condition.
    var word: String? {
        guard let c = condition else { return nil }
        guard c.isPrecipitation else { return ConditionText.day(c) }
        return DaySummary.kindWords(kindHours)
    }

    var isSnow: Bool { condition == .snow }

    /// The next four parts from the given one-hour entries, split at the place's local 6-hour marks.
    static func split(_ hours: [ForecastHour], timeZone: TimeZone) -> [DayPart] {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = timeZone
        var out: [DayPart] = []
        for h in hours where h.hours == 1 {
            let slot = cal.component(.hour, from: h.time) / 6
            let key = "\(cal.startOfDay(for: h.time).timeIntervalSince1970)-\(slot)"
            if let i = out.firstIndex(where: { $0.id == key }) {
                out[i] = DayPart(id: key, slot: slot, hours: out[i].hours + [h])
            } else {
                out.append(DayPart(id: key, slot: slot, hours: [h]))
            }
        }
        return Array(out.prefix(4))
    }
}

nonisolated enum DaySummary {
    static let window = 12
    static let wetChance = 30

    /// Rain in mm per hour: a block's total spread over its hours. Nil when the file has no amount.
    static func rate(_ entry: ForecastHour) -> Double? {
        entry.precipMM.map { $0 / Double(max(entry.hours, 1)) }
    }

    /// One plain sentence for the next 12 hours: when it is wet, what kind, about how much, and the sky.
    /// Examples: "Light rain from 8 AM to 11 AM, under 1 mm. Then dry, cloudy."
    ///           "Dry for the next 12 hours, partly cloudy."
    /// "Dry" needs every hour it covers known (amount and chance): fewer than 12 hours, or a gap, and there is no dry
    /// claim (to-do #58). Times on the place's clock.
    static func sentence(_ entries: [ForecastHour], unit: RainUnit, timeZone: TimeZone) -> String? {
        let next = Array(entries.filter { $0.hours == 1 }.prefix(window))
        guard !next.isEmpty else { return nil }
        func known(_ hours: ArraySlice<ForecastHour>) -> Bool {
            hours.allSatisfy { $0.precipMM != nil && $0.precipChance != nil }
        }
        let wetIndex = next.indices.filter { (next[$0].precipChance ?? 0) >= wetChance && (next[$0].precipMM ?? 0) >= 0.05 }
        guard let firstI = wetIndex.first, let lastI = wetIndex.last else {
            guard next.count == window, known(next[...]) else { return nil }
            return String(localized: "Dry for the next 12 hours, \(sky(next)).",
                          comment: "Summary line when no hour is wet. Value: one of the app's sky words, 'clear', 'partly cloudy' or 'cloudy'")
        }
        let wet = wetIndex.map { next[$0] }
        let start = next[firstI].time.formatted(Date.FormatStyle(timeZone: timeZone).hour())
        let end = next[lastI].time.addingTimeInterval(3600).formatted(Date.FormatStyle(timeZone: timeZone).hour())
        let continuous = wetIndex.count == lastI - firstI + 1
        let total = wet.compactMap(\.precipMM).reduce(0, +)
        let kind = kindWords(wet)
        let amount = amountWords(total, snow: wet.allSatisfy { $0.condition == .snow }, unit: unit)
        var text = continuous
            ? String(localized: "\(kind) from \(start) to \(end), \(amount).",
                     comment: "Summary line. Values: kind ('Light rain'), start time, end time, amount words")
            : String(localized: "\(kind) on and off from \(start) to \(end), \(amount).",
                     comment: "Summary line, broken spells. Values: kind, start time, end time, amount")
        if lastI < next.count - 1, known(next[(lastI + 1)...]) {
            let after = Array(next[(lastI + 1)...])
            text += " " + String(localized: "Then dry, \(sky(after)).", comment: "Summary line, after the wet spell. Value: sky words")
        }
        return text
    }

    /// "Light rain", "Rain", "Heavy rain at times", "Snow", "Rain and snow", by ECCC's rain rate bands (`SkyLook`).
    /// Shared with the Next 24 hours tiles (`DayPart.word`), so the tile and the line never disagree.
    static func kindWords(_ wet: [ForecastHour]) -> String {
        switch kind(wet) {
        case .mixed: return String(localized: "Rain and snow", comment: "Condition: rain and snow mixed (the mixed condition)")
        case .snow: return String(localized: "Snow", comment: "Summary line: kind")
        default: break
        }
        let peak = wet.compactMap { rate($0) }.max() ?? 0
        if peak >= SkyLook.heavyRainMin { return String(localized: "Heavy rain at times", comment: "Summary line: kind") }
        if peak > SkyLook.lightRainMax { return String(localized: "Rain", comment: "Summary line: kind") }
        return String(localized: "Light rain", comment: "Summary line: kind")
    }

    /// The kind of a set of wet hours: snow when all are snow, rain and snow when any is mixed or snow and rain meet,
    /// otherwise rain.
    static func kind(_ wet: [ForecastHour]) -> WeatherCondition {
        let snow = wet.filter { $0.condition == .snow }.count
        if wet.contains(where: { $0.condition == .mixed }) || (snow > 0 && snow < wet.count) { return .mixed }
        return !wet.isEmpty && snow == wet.count ? .snow : .rain
    }

    /// "under 1 mm", "about 4 mm", "about 0.16 in"; snow as a rough depth, "about 3 cm".
    static func amountWords(_ mm: Double, snow: Bool, unit: RainUnit) -> String {
        if snow {
            let cm = mm   // 10 to 1 snow-to-water rule of thumb
            switch unit {
            case .millimetres:
                return cm < 1 ? String(localized: "under 1\u{00A0}cm", comment: "Summary line: snow amount")
                    : String(localized: "about \(Int(cm.rounded()))\u{00A0}cm", comment: "Summary line: snow amount")
            case .inches:
                return String(localized: "about \((cm / 2.54).formatted(.number.precision(.fractionLength(1))))\u{00A0}in",
                              comment: "Summary line: snow amount")
            }
        }
        switch unit {
        case .millimetres:
            return mm < 1 ? String(localized: "under 1\u{00A0}mm", comment: "Summary line: rain amount")
                : String(localized: "about \(Int(mm.rounded()))\u{00A0}mm", comment: "Summary line: rain amount")
        case .inches:
            return String(localized: "about \(ValueText.precipitation(mm, in: .inches))", comment: "Summary line: rain amount")
        }
    }

    /// The app's sky words only (owner, 29 Nov 2026): "cloudy" (70% or more), "partly cloudy" (30 to 70%), "clear"
    /// (under 30%), by mean cloud cover, as the backend classes the sky (docs/JSON_SCHEMA.md, `now.condition`).
    static func sky(_ hours: [ForecastHour]) -> String {
        let c = hours.compactMap(\.cloudPct)
        guard !c.isEmpty else { return String(localized: "cloud unknown", comment: "Summary line: no cloud data") }
        let mean = Double(c.reduce(0, +)) / Double(c.count)
        if mean >= 70 { return String(localized: "cloudy", comment: "Summary line: sky, the Cloudy condition") }
        if mean >= 30 { return String(localized: "partly cloudy", comment: "Summary line: sky, the Partly cloudy condition") }
        return String(localized: "clear", comment: "Summary line: sky, the Clear condition")
    }
}

/// Colours of the Next 24 hours windows (to-do #69, owner 3 Dec 2026). The water must stand apart from any sky:
/// on light skies (morning, afternoon, evening) it is a deep, saturated blue; on the dark night sky it keeps the light
/// water. A thin bright line (the meniscus) marks the water level on every window, and the amount pill uses the
/// temperature pill's navy. Colours are fixed per part of the day, the same in light and dark mode.
/// Targets (tested in NextDayLookTests): the edge, the better of the line or the water against the sky right above
/// it, at least 3:1 for every part and amount; pill text at least 4.5:1 on any background.
nonisolated enum DayPartLook {
    /// Room under the icon for the condition word, two short lines (to-do #98). Everything below the icon sits this
    /// much lower than before, so the temperature line, the marks and the water keep their spacing.
    static let wordBand: Double = 26
    /// Room under the condition word for the fog pill when any part in the card has fog (to-do #82).
    static let fogBand: Double = 22
    static func windowHeight(fog: Bool = false) -> Double { 210 + wordBand + (fog ? fogBand : 0) }
    /// The word's band starts about here, pt from the window's top (under the part name and the 32 pt icon).
    static let wordTop: Double = 60
    /// The word sits on a soft dark backing, as the fog pill does: the morning and afternoon skies are too light for
    /// near-white text alone (tested 4.5:1).
    static let wordBackingAlpha = 0.3

    /// Worst contrast of the word's text over its backing, anywhere in the word band of this part's sky.
    static func wordContrast(_ slot: Int, fog: Bool = false) -> Double {
        let s = sky(slot)
        let h = windowHeight(fog: fog)
        return stride(from: wordTop, through: wordTop + wordBand, by: 1).map { y in
            let back = RGB(0x000000).over(s.top.mixed(with: s.bottom, y / h), alpha: wordBackingAlpha)
            return Palette.textBody.contrast(with: back)
        }.min() ?? 1
    }
    static let pill = RGB(0x13264A)
    static let pillAlpha = 0.85
    static let chanceAlpha = 0.85
    /// The surface line: thin and soft (owner, 3 Dec 2026); Increase Contrast keeps it 1.5 pt and solid.
    static let meniscusWidth: Double = 1
    static let meniscusAlpha = 0.7
    static let meniscusWidthIncreased: Double = 1.5
    static let snowTop = (RGB(0xFFFFFF), 0.85), snowBottom = (RGB(0xFFFFFF), 0.55)
    /// Water texture (owner follow-up, 3 Dec 2026): a gentle wave on the surface, one faint highlight line that follows
    /// it, and faint wave bands in the body. Static: nothing moves, so Reduce Motion needs nothing more. With Increase
    /// Contrast only the plain fill and a solid line are drawn. Snow keeps a flat top and no texture.
    /// Flat water surface (owner, 3 Dec 2026): no wave on top; the faint bands inside the water keep theirs.
    static let waveAmplitude: Double = 0
    static let waveLength: Double = 26
    /// Highlights: offset below the surface line's centre, opacity, width. The first starts well below the line, so a
    /// band of plain water always borders the edge (tested), and the texture never touches the contrast at the edge.
    static let highlights: [(offset: Double, alpha: Double, width: Double)] = [(4, 0.12, 0.8)]
    static let causticAlpha = 0.06
    static let causticTop: Double = 13
    /// Space above the mean water level that the surface needs: the wave's crest plus half the line.
    static func surfaceInset(snow: Bool) -> Double { (snow ? 0 : waveAmplitude) + meniscusWidthIncreased / 2 }

    /// Deeper water at the bottom of light-sky windows: the top colour mixed this far toward the deep navy.
    private static let deep = RGB(0x081C48)

    static func sky(_ slot: Int) -> (top: RGB, bottom: RGB) {
        switch slot {
        case 0: (RGB(0x0A1430), RGB(0x1A2B57))
        case 1: (RGB(0x2D5A9E), RGB(0xE9A46B))
        case 2: (RGB(0x3B7BD0), RGB(0x9CCBFF))
        default: (RGB(0x27306B), RGB(0xD9785E))
        }
    }

    /// Amount scale for one window of about 6 hours (owner, 10 Dec 2026): mm of rain, or cm of snow (the app's 10 to 1
    /// rule makes the cm figure equal the water mm). Square root of the amount over `fullAmount`, so twice the rain is
    /// clearly taller and light rain still shows: 1 mm 16%, 5 mm 35%, 10 mm half, 20 mm 71%, 40 mm or more full.
    /// Replaces the 3 Dec points, which bunched heavy rain near the top (13, 16 and 30 mm all looked nearly full).
    /// ECCC publishes no amount scale for a 6-hour window (its numeric alert criteria were replaced by Weather Impact
    /// Guides; canada.ca "Weather Impact Guides", modified 21 Oct 2026).
    static let fullAmount: Double = 40
    /// Tallest fill, pt: a real gauge, 46% of the window (lead audit, 3 Dec 2026), up to just under the lowest
    /// temperature pill (tested). The thinnest wet fill is 4 pt, high enough that the rounded corners leave most of
    /// its line showing.
    static let maxFill: Double = 96
    static let minFill: Double = 4
    /// Temperature pills: centre from `tempTop` (warmest) to `tempBottom` (coldest), pt from the window's top, between
    /// the condition icon (plus word, and any fog pill) and the fullest water. Half a pill is about 13 pt.
    static func tempTop(fog: Bool = false) -> Double { 76 + wordBand + (fog ? fogBand : 0) }
    static func tempBottom(fog: Bool = false) -> Double { 95 + wordBand + (fog ? fogBand : 0) }
    static let tempPillHalf: Double = 13
    /// Temperature pill border, by part of the day: brighter where the navy fill alone does not stand apart from the
    /// sky (night, evening; morning for margin), so every pill reads as a pill, not an outline (tested 3:1).
    /// Evening is brighter still (0.8): with a fog band the line sits lower, on the lighter part of its sky (to-do #82).
    static func tempBorderAlpha(_ slot: Int) -> Double { slot == 2 ? 0.25 : slot == 3 ? 0.8 : 0.7 }

    /// The amount pill: fixed height, two short lines. It never covers the water line (tested): in the water at the
    /// bottom when the water is tall enough to clear it, otherwise resting just above the water line.
    static let amountPillHeight: Double = 30
    static let amountPillInset: Double = 5
    static let amountPillGap: Double = 4
    /// Distance from the window's bottom to the amount pill's bottom, for a fill of `water` pt (0 when dry).
    static func amountPillBottom(water: Double) -> Double {
        let line = water + meniscusWidthIncreased / 2
        guard water > 0, line < amountPillInset + amountPillHeight + amountPillGap else { return amountPillInset }
        return line + amountPillGap
    }

    static func fillFraction(_ amount: Double) -> Double {
        guard amount > 0 else { return 0 }
        return min(amount, fullAmount).squareRoot() / fullAmount.squareRoot()
    }

    /// Water height, pt (`fullAmount`); a thin sliver at least when wet.
    static func waterHeight(_ total: Double) -> Double {
        total >= 0.05 ? max(fillFraction(total) * maxFill, minFill) : 0
    }

    /// Rain water, top and bottom of the gradient, each with its opacity.
    static func water(_ slot: Int) -> (top: RGB, topAlpha: Double, bottom: RGB, bottomAlpha: Double) {
        switch slot {
        case 0: (RGB(0x6FC1FF), 0.9, RGB(0x2F6FD6), 0.95)          // night: as before
        case 2: (RGB(0x12409A), 1, RGB(0x12409A).mixed(with: deep, 0.4), 1)
        // Evening: deepest, so the edge holds 3:1 from the water itself with the softer line (owner, 3 Dec 2026).
        case 3: (RGB(0x08205A), 1, RGB(0x08205A).mixed(with: deep, 0.4), 1)
        default: (RGB(0x0E3282), 1, RGB(0x0E3282).mixed(with: deep, 0.4), 1)
        }
    }

    /// The meniscus line: white, except navy on snow under a light sky (white on white would vanish).
    static func meniscus(_ slot: Int, snow: Bool) -> (color: RGB, alpha: Double) {
        snow && slot != 0 ? (Palette.ink, 0.9) : (Palette.white, meniscusAlpha)
    }

    /// The sky colour right above the water line, as the window's gradient draws it.
    static func skyAtEdge(_ slot: Int, total: Double, lift: Double = 0, fog: Bool = false) -> RGB {
        let s = sky(slot)
        let h = windowHeight(fog: fog)
        return s.top.mixed(with: s.bottom, (h - waterHeight(total) - lift) / h)
    }

    /// Contrast of the water edge against the sky above it: the better of the meniscus line and the water itself,
    /// at the wave's crest and trough. `increased`: Increase Contrast (solid line).
    static func edgeContrast(_ slot: Int, total: Double, snow: Bool, increased: Bool = false, fog: Bool = false) -> Double {
        let a = snow ? 0 : waveAmplitude
        return [-a, a].map { lift in
            let sky = skyAtEdge(slot, total: total, lift: lift, fog: fog)
            let m = meniscus(slot, snow: snow)
            let line = m.color.over(sky, alpha: increased ? 1 : m.alpha)
            let w = water(slot)
            let top = snow ? snowTop.0.over(sky, alpha: snowTop.1) : w.top.over(sky, alpha: w.topAlpha)
            return max(line.contrast(with: sky), top.contrast(with: sky))
        }.min() ?? 1
    }

    /// Plain water between the surface line and the first highlight, pt.
    static var plainBand: Double {
        (highlights.map(\.offset).min() ?? 0) - meniscusWidth / 2 - (highlights.map(\.width).max() ?? 0) / 2
    }

    /// The worst contrast of the pill's two lines of white text, over any colour the pill can sit on in this window.
    static func pillTextContrast(_ slot: Int, snow: Bool) -> Double {
        let s = sky(slot), w = water(slot)
        var below = [s.top, s.bottom, s.top.mixed(with: s.bottom, 0.5)]
        below += snow ? [snowTop.0.over(s.bottom, alpha: snowTop.1), snowBottom.0.over(s.bottom, alpha: snowBottom.1)]
                      : [w.top.over(s.bottom, alpha: w.topAlpha), w.bottom.over(s.bottom, alpha: w.bottomAlpha),
                         Palette.white.over(w.top.over(s.bottom, alpha: w.topAlpha), alpha: highlights.map(\.alpha).max() ?? 0)]
        return below.map { bg in
            let back = pill.over(bg, alpha: pillAlpha)
            return min(Palette.white.contrast(with: back), Palette.white.over(back, alpha: chanceAlpha).contrast(with: back))
        }.min() ?? 1
    }
}

/// The rain or snow in a window, drawn in a Canvas (no image assets): a gently waved surface with its bright line,
/// a light to deeper gradient, one faint highlight line under the surface and faint wave bands below. Static (to-do #69).
struct WaterFill: View {
    let slot: Int
    let snow: Bool
    /// Increase Contrast: plain fill and a solid line, no texture.
    let plain: Bool

    var body: some View {
        Canvas { ctx, size in
            let w = size.width, h = size.height
            let amp = snow ? 0 : DayPartLook.waveAmplitude
            let mid = DayPartLook.surfaceInset(snow: snow) // the surface line's centre
            func wave(_ y: Double, amp: Double, length: Double = DayPartLook.waveLength, phase: Double = 0) -> Path {
                var path = Path()
                path.move(to: CGPoint(x: 0, y: y + amp * sin(phase)))
                for x in stride(from: 2.0, through: w + 2, by: 2) {
                    path.addLine(to: CGPoint(x: x, y: y + amp * sin(2 * .pi * x / length + phase)))
                }
                return path
            }
            let surface = wave(mid, amp: amp)
            var body = surface
            body.addLine(to: CGPoint(x: w + 2, y: h))
            body.addLine(to: CGPoint(x: 0, y: h))
            body.closeSubpath()
            let look = DayPartLook.water(slot)
            let colors = snow
                ? [DayPartLook.snowTop.0.color.opacity(DayPartLook.snowTop.1), DayPartLook.snowBottom.0.color.opacity(DayPartLook.snowBottom.1)]
                : [look.top.color.opacity(look.topAlpha), look.bottom.color.opacity(look.bottomAlpha)]
            ctx.fill(body, with: .linearGradient(Gradient(colors: colors), startPoint: CGPoint(x: 0, y: 0), endPoint: CGPoint(x: 0, y: h)))
            if !snow && !plain {
                ctx.drawLayer { inner in
                    inner.clip(to: body)
                    // Highlights follow the surface; only where they fit above the bottom.
                    for hl in DayPartLook.highlights where mid + hl.offset + amp < h - 2 {
                        inner.stroke(wave(mid + hl.offset, amp: amp), with: .color(.white.opacity(hl.alpha)),
                                     style: StrokeStyle(lineWidth: hl.width, lineCap: .round))
                    }
                    // Faint wave bands: offset phases so they read as light moving through water, not stripes.
                    var y = mid + DayPartLook.causticTop, row = 0.0
                    while y < h - 2 {
                        inner.stroke(wave(y, amp: 1.2, length: 18, phase: row * 1.9), with: .color(.white.opacity(DayPartLook.causticAlpha)),
                                     style: StrokeStyle(lineWidth: 1.4, lineCap: .round, dash: [9, 13], dashPhase: row * 11))
                        y += 11; row += 1
                    }
                }
            }
            let m = DayPartLook.meniscus(slot, snow: snow)
            ctx.stroke(surface, with: .color(m.color.color.opacity(plain ? 1 : m.alpha)),
                       style: StrokeStyle(lineWidth: plain ? DayPartLook.meniscusWidthIncreased : DayPartLook.meniscusWidth,
                                          lineCap: .round, lineJoin: .round))
        }
    }
}
