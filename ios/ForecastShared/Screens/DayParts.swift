import Foundation
import SwiftUI

// Shared views and day-part models used by both the app screens and the iOS/Mac widgets.

/// The Certainty ring: track plus an arc for Certainty %, in the tier colour (canvas: app track white at 15%).
struct CertaintyRing: View {
    @Environment(\.cedarTheme) private var theme
    let certainty: Int?
    let tier: CertaintyTier?
    var lineWidth: CGFloat = 3
    var monochrome = false

    var body: some View {
        ZStack {
            Circle()
                .stroke(monochrome ? Color.primary.opacity(0.24) : (theme == nil ? Color.white.opacity(0.18) : CedarSkyTheme.hairline), lineWidth: lineWidth)
            Circle()
                .trim(from: 0, to: Double(certainty ?? 0) / 100)
                .stroke(monochrome ? Color.primary : Color(theme?.ring(tier) ?? Palette.tier(tier)),
                        style: StrokeStyle(lineWidth: lineWidth, lineCap: .round))
                .rotationEffect(.degrees(-90))
        }
        .padding(lineWidth / 2)
    }
}

/// The three-circle mark, small, in the brand colours (Settings "How Consensus works", About tile, share image,
/// widgets). Owner, 10 Dec 2026: the old canvas red, blue and green were missed in the branding pass.
struct ThreeCircles: View {
    var monochrome = false

    var body: some View {
        Canvas { context, size in
            let scale = min(size.width / 28, size.height / 22)
            let colours = [BrandCircles.yellow, BrandCircles.coral, BrandCircles.cyan]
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

/// A plain white "i": nothing is missing here, so not the no-station red.
struct TownBlendInfoGlyph: View {
    var size: CGFloat = 20
    var monochrome = false

    var body: some View {
        Group {
            if monochrome {
                Image(systemName: "info.circle.fill")
                    .foregroundStyle(.primary)
            } else {
                Image(systemName: "info.circle.fill")
                    .symbolRenderingMode(.palette)
                    .foregroundStyle(Color(Palette.ink), Color.white)
            }
        }
        .font(.system(size: size, weight: .semibold))
        .accessibilityHidden(true)
    }
}

/// The filled "i" in the soft no-station red, cedar green dot and stem.
struct NoStationInfoGlyph: View {
    var size: CGFloat = 20
    var monochrome = false

    var body: some View {
        Group {
            if monochrome {
                Image(systemName: "info.circle.fill")
                    .foregroundStyle(.primary)
            } else {
                Image(systemName: "info.circle.fill")
                    .symbolRenderingMode(.palette)
                    .foregroundStyle(Color(Palette.ink), Color(Palette.noStationInfo))
            }
        }
        .font(.system(size: size, weight: .semibold))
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
        let sky = hours.compactMap(\.condition)
        let counts = Dictionary(grouping: sky, by: { $0 }).mapValues(\.count)
        // On a tie the first in the part wins, as on the web; a dictionary's own order changes at every launch.
        return sky.first { counts[$0] == counts.values.max() }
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

    /// Highest hourly cloud cover in this part, percent: drives `ConditionIcon`'s sky look.
    var peakCloudPct: Int? { hours.compactMap(\.cloudPct).max() }

    /// Whether the middle of this part falls at night at `place`: drives `ConditionIcon`'s sun vs moon.
    func isNight(at place: PlaceForecast.Place) -> Bool {
        guard !hours.isEmpty else { return false }
        return Daylight.isNight(hours[hours.count / 2].time, place: place)
    }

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
        let allSnow = wet.allSatisfy { $0.condition == .snow }
        let total = wet.compactMap { allSnow ? $0.snowCM ?? $0.precipMM : $0.precipMM }.reduce(0, +)
        let kind = kindWords(wet)
        let amount = amountWords(total, snow: allSnow, unit: unit)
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
                if cm / 2.54 < 0.1 { return String(localized: "under 0.1\u{00A0}in", comment: "Summary line: a very small snow amount") }
                return String(localized: "about \((cm / 2.54).formatted(.number.precision(.fractionLength(1))))\u{00A0}in",
                              comment: "Summary line: snow amount")
            }
        }
        switch unit {
        case .millimetres:
            return mm < 1 ? String(localized: "under 1\u{00A0}mm", comment: "Summary line: rain amount")
                : String(localized: "about \(Int(mm.rounded()))\u{00A0}mm", comment: "Summary line: rain amount")
        case .inches:
            if (mm / 25.4 * 100).rounded() == 0 { return String(localized: "under 0.01\u{00A0}in", comment: "Summary line: a very small rain amount") }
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
/// temperature pill's cedar green. Colours are fixed per part of the day, the same in light and dark mode.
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
    static let pill = RGB(0x0E3132)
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

    /// Centres of the temperature pills across a row of day-part tiles, warmer higher, within `top...bottom`.
    static func tempPoints(for parts: [DayPart], rowWidth: Double, gap: Double,
                           top: Double, bottom: Double) -> [CGPoint] {
        guard !parts.isEmpty else { return [] }
        let n = Double(parts.count)
        let w = max(0, (rowWidth - gap * (n - 1)) / n)
        let temps = parts.compactMap(\.temp)
        let lo = (temps.min() ?? 0) - 1.5
        let hi = (temps.max() ?? 1) + 1.5
        let span = max(hi - lo, 0.1)
        let band = bottom - top
        return parts.enumerated().map { i, p in
            let y = bottom - band * (((p.temp ?? lo) - lo) / span)
            return CGPoint(x: (w + gap) * Double(i) + w / 2, y: y)
        }
    }

    /// Smooth cubic curve threading through `points` (the dashed white line behind the temperature pills).
    static func tempCurvePath(through points: [CGPoint]) -> Path {
        Path { path in
            guard points.count >= 2, let first = points.first else { return }
            path.move(to: first)
            for i in points.indices.dropFirst() {
                let a = points[i - 1], b = points[i]
                let midX = (a.x + b.x) / 2
                path.addCurve(to: b, control1: CGPoint(x: midX, y: a.y), control2: CGPoint(x: midX, y: b.y))
            }
        }
    }
    /// Temperature pill border, by part of the day: brighter where the cedar green fill alone does not stand apart from the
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

    /// The meniscus line: white, except cedar green on snow under a light sky (white on white would vanish).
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

/// Falling rain or snow in a window (owner audit, 3 Dec 2026): single straight streaks at one slant, or soft round
/// flakes, spread over the whole width and height by a seeded sequence, from under the icon down to the water. Density, length
/// and size step up with the amount. Static. Drawn behind the temperature pills and the dotted line.
nonisolated enum PrecipLook {
    /// Light under 1.5 mm in the 6 hours, moderate under 5 mm, heavy from 5 mm.
    enum Step: Int, CaseIterable, Sendable { case light, moderate, heavy }
    static func step(_ total: Double) -> Step { total < 1.5 ? .light : total < 5 ? .moderate : .heavy }

    /// Lean of the streaks: top right to bottom left, as the icon's drops.
    static let slantDegrees = 12.0
    /// Marks start under the condition icon, its word and any fog pill.
    static func top(fog: Bool = false) -> Double { 62.0 + DayPartLook.wordBand + (fog ? DayPartLook.fogBand : 0) }
    /// Gap kept above the water's highest crest.
    static let clearance = 2.0
    /// Marks within this distance of the water fade toward `fadeFloor` of their opacity.
    static let fadeDistance = 12.0
    static let fadeFloor = 0.5

    /// Where the amount pill sits in a window of `size` (its widest, about 64 pt, centred), so marks can avoid it.
    static func amountPillArea(size: CGSize, water: Double) -> CGRect {
        let w = min(64, size.width - 8), bottom = DayPartLook.amountPillBottom(water: water)
        return CGRect(x: (size.width - w) / 2, y: size.height - bottom - DayPartLook.amountPillHeight,
                      width: w, height: DayPartLook.amountPillHeight)
    }

    struct Mark: Equatable, Sendable {
        /// Top point of a streak, or the centre of a flake.
        let x: Double
        let y: Double
        /// Streak length or flake diameter, pt.
        let size: Double
        /// 0 to 1, opacity factor from the fade near the water.
        let fade: Double
    }

    static func count(_ step: Step, snow: Bool) -> Int {
        switch step {
        case .light: snow ? 9 : 8
        case .moderate: snow ? 14 : 13
        case .heavy: snow ? 20 : 19
        }
    }
    static func length(_ step: Step) -> Double { [7, 10, 13][step.rawValue] }
    static func flake(_ step: Step) -> Double { [2.6, 3.2, 3.8][step.rawValue] }
    static func opacity(_ step: Step, strong: Bool) -> Double { strong ? 0.95 : [0.72, 0.78, 0.85][step.rawValue] }
    static func width(_ step: Step, strong: Bool) -> Double { [1.1, 1.25, 1.4][step.rawValue] + (strong ? 0.4 : 0) }

    /// Deterministic 0..<1 numbers from a seed (SplitMix64), so a window looks the same on every draw.
    struct Random {
        var state: UInt64
        mutating func next() -> Double {
            state &+= 0x9E3779B97F4A7C15
            var z = state
            z = (z ^ (z >> 30)) &* 0xBF58476D1CE4E5B9
            z = (z ^ (z >> 27)) &* 0x94D049BB133111EB
            return Double((z ^ (z >> 31)) >> 11) / Double(1 << 53)
        }
    }

    /// The marks for a window `width` wide whose water surface (mean level) sits at `surface` pt from the top.
    /// Seeded by slot, so a window looks the same on every draw. `topOverride` and `sizeScale` let shorter widget
    /// tiles reuse the exact same placement and seeding.
    static func marks(slot: Int, total: Double, snow: Bool, width: Double, surface: Double,
                      fog: Bool = false, top topOverride: Double? = nil, sizeScale: Double = 1) -> [Mark] {
        let step = step(total)
        let n = sizeScale == 1 ? count(step, snow: snow) : max(3, Int((Double(count(step, snow: snow)) * sizeScale).rounded()))
        let top = topOverride ?? Self.top(fog: fog)
        let bottom = surface - DayPartLook.waveAmplitude - DayPartLook.meniscusWidthIncreased / 2 - clearance
        let tan = Foundation.tan(slantDegrees * .pi / 180)
        let base = (snow ? flake(step) : length(step)) * sizeScale
        guard bottom - top > base + 2, width > 12 else { return [] }
        var rng = Random(state: UInt64(slot + 1) &* 0x2545F4914F6CDD1D &+ (snow ? 77 : 0))
        // Streaks lean left as they fall: start the area one full lean in, so the lower end stays inside the window.
        let left = 4 + (snow ? 0 : base * 1.25 * tan)
        let span = width - 4 - left
        let band = (bottom - top) / Double(n)
        let start = rng.next()
        var out: [Mark] = []
        for i in 0..<n {
            let size = snow ? base * (0.8 + 0.4 * rng.next()) : base * (0.75 + 0.5 * rng.next())
            let room = snow ? size / 2 : size
            // One mark per horizontal band, top to bottom, so they reach the water with no gap and no empty middle.
            // Across: the golden-ratio sequence from a seeded start, with a little jitter. Neighbours land far apart
            // and no two marks share a column (what made the old streaks stack into zigzags).
            let u = (start + Double(i) * 0.618_033_988_75 + (rng.next() - 0.5) * 0.06).truncatingRemainder(dividingBy: 1)
            let x = left + (u < 0 ? u + 1 : u) * span
            let y = min(top + (Double(i) + rng.next()) * band, bottom - room)
            let lowest = y + room
            let fade = max(fadeFloor, min(1, 1 - (1 - fadeFloor) * (1 - (bottom - lowest) / fadeDistance)))
            out.append(Mark(x: x, y: y, size: size, fade: fade))
        }
        return out
    }
}

struct PrecipMarks: View {
    let slot: Int
    let total: Double
    let snow: Bool
    /// Increase Contrast: stronger, wider marks.
    let strong: Bool
    var fog = false
    /// Custom top inset, water height and amount pill bounds for shorter widget tiles; nil keeps the app's geometry.
    var topInset: CGFloat? = nil
    var waterHeight: CGFloat? = nil
    var pillHeight: CGFloat? = nil
    var pillBottom: CGFloat? = nil
    var markScale: Double = 1
    var monochrome = false

    var body: some View {
        Canvas { ctx, size in
            let step = PrecipLook.step(total)
            let water = waterHeight.map(Double.init) ?? DayPartLook.waterHeight(total)
            let surface = Double(size.height) - water
            let marks = PrecipLook.marks(slot: slot, total: total, snow: snow, width: Double(size.width),
                                         surface: surface, fog: fog, top: topInset.map(Double.init),
                                         sizeScale: markScale)
            let alpha = PrecipLook.opacity(step, strong: strong)
            // A faint cedar green halo keeps white marks readable on the light day skies; barely visible on dark ones.
            if !monochrome {
                ctx.addFilter(.shadow(color: Color(DayPartLook.pill).opacity(strong ? 0.6 : 0.35), radius: 0.8))
            }
            let tan = Foundation.tan(PrecipLook.slantDegrees * .pi / 180)
            // Leave out marks behind the amount pill: its fill is slightly see-through, so they would ghost through.
            let pill: CGRect
            if let pillHeight, let pillBottom {
                let w = min(64, size.width - 8)
                pill = CGRect(x: (size.width - w) / 2, y: size.height - pillBottom - pillHeight,
                              width: w, height: pillHeight)
            } else {
                pill = PrecipLook.amountPillArea(size: size, water: water)
            }
            let lineWidth = PrecipLook.width(step, strong: strong) * (markScale < 1 ? max(0.85, markScale) : 1)
            for m in marks {
                let box = snow ? CGRect(x: m.x - m.size / 2, y: m.y - m.size / 2, width: m.size, height: m.size)
                    : CGRect(x: m.x - m.size * tan, y: m.y, width: m.size * tan, height: m.size)
                if box.insetBy(dx: -1.5, dy: -1.5).intersects(pill) { continue }
                let color = monochrome
                    ? Color.primary.opacity(alpha * m.fade * 0.6)
                    : Color.white.opacity(alpha * m.fade)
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
