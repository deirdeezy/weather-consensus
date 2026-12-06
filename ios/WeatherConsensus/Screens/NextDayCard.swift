import SwiftUI

// The next 24 hours at a glance (owner, 28 Nov 2026):
// - DaySummaryCard: one plain sentence for the next 12 hours, written on the phone from the hour-by-hour data.
// - NextDayCard: the next four parts of the day (night, morning, afternoon, evening) as small windows of sky:
//   the temperature at its own height with a dotted line threading through all four, and rain or snow filling
//   each window from the bottom like rising water, with the amount and chance on it.
// Both are a beta built from the beta hour-by-hour data: no accuracy claim, no promise of when it changes.

/// One part of the day: night (0 to 6), morning (6 to 12), afternoon (12 to 18) or evening (18 to 24), at the
/// place's local time.
nonisolated struct DayPart: Identifiable, Equatable {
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
        return k.isEmpty ? wettest.flatMap(HourlyText.rate) : k.compactMap(HourlyText.rate).max()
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
        let start = HourlyText.time(next[firstI], timeZone: timeZone)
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
        let peak = wet.compactMap { HourlyText.rate($0) }.max() ?? 0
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

    /// Amount scale for one window of about 6 hours (owner, 3 Dec 2026): mm of rain, or cm of snow (the app's 10 to 1
    /// rule makes the cm figure equal the water mm). Straight lines between these points, so it rises steadily:
    /// 0.2 barely visible, 1 low, 2.5 a quarter, 5 half, 10 three quarters, 20 nearly full, 40 or more full.
    /// The points are the owner's design. ECCC publishes no amount scale for a 6-hour window (its numeric alert
    /// criteria were replaced by Weather Impact Guides; canada.ca "Weather Impact Guides", modified 21 Oct 2026).
    /// For scale: MANOBS 6.6.2.5.2 calls rain light up to 2.5 mm/h and heavy from 7.6 mm/h (`SkyLook`), so a quarter
    /// fill is about one hour of moderate rain or six hours of drizzle, and full needs hours of heavy rain.
    static let scale: [(amount: Double, fraction: Double)] = [
        (0, 0), (0.2, 0.05), (1, 0.13), (2.5, 0.25), (5, 0.5), (10, 0.75), (20, 0.92), (40, 1)]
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
        for (a, b) in zip(scale, scale.dropFirst()) where amount <= b.amount {
            return a.fraction + (b.fraction - a.fraction) * (amount - a.amount) / (b.amount - a.amount)
        }
        return 1
    }

    /// Water height, pt (`scale`); a thin sliver at least when wet.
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

/// The summary sentence on its own small card.
struct DaySummaryCard: View {
    let forecast: PlaceForecast
    let now: Date
    @Environment(\.unitChoice) private var units

    var body: some View {
        if DaySummaryLine.sentence(forecast, now: now, unit: units.rain) != nil {
            Card(padding: EdgeInsets(top: 0, leading: 0, bottom: 0, trailing: 0)) {
                DaySummaryLine(forecast: forecast, now: now)
            }
        }
    }
}

/// The plain sentence in its own darker inset tile inside the Now card (owner, 5 Dec 2026, to-do #92). The Beta
/// mark is the card header's.
struct DaySummaryLine: View {
    let forecast: PlaceForecast
    let now: Date
    @Environment(\.unitChoice) private var units

    static func sentence(_ forecast: PlaceForecast, now: Date, unit: RainUnit) -> String? {
        DaySummary.sentence(HourlyText.upcoming(forecast.hourlyStrip, now: now), unit: unit, timeZone: forecast.place.timeZone)
    }

    var body: some View {
        if let sentence = Self.sentence(forecast, now: now, unit: units.rain) {
            HStack(alignment: .firstTextBaseline, spacing: 10) {
                Image(systemName: "text.bubble.fill").foregroundStyle(Color(Palette.link))
                    .accessibilityHidden(true)
                Text(verbatim: sentence)
                    .font(.inter(15, .semibold, relativeTo: .body))
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(Color.black.opacity(0.3)))
        }
    }
}

/// Falling rain or snow in a window (owner audit, 3 Dec 2026): single straight streaks at one slant, or soft round
/// flakes, spread over the whole width and height by a seeded sequence, from under the icon down to the water. Density, length
/// and size step up with the amount. Static. Drawn behind the temperature pills and the dotted line.
nonisolated enum PrecipLook {
    /// Light under 1.5 mm in the 6 hours, moderate under 5 mm, heavy from 5 mm.
    enum Step: Int, CaseIterable { case light, moderate, heavy }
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

    struct Mark: Equatable {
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
    /// Seeded by slot, so a window looks the same on every draw.
    static func marks(slot: Int, total: Double, snow: Bool, width: Double, surface: Double, fog: Bool = false) -> [Mark] {
        let step = step(total)
        let n = count(step, snow: snow)
        let top = Self.top(fog: fog)
        let bottom = surface - DayPartLook.waveAmplitude - DayPartLook.meniscusWidthIncreased / 2 - clearance
        let tan = Foundation.tan(slantDegrees * .pi / 180)
        let base = snow ? flake(step) : length(step)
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
    let fog: Bool

    var body: some View {
        Canvas { ctx, size in
            let step = PrecipLook.step(total)
            let surface = size.height - DayPartLook.waterHeight(total)
            let marks = PrecipLook.marks(slot: slot, total: total, snow: snow, width: size.width, surface: surface, fog: fog)
            let alpha = PrecipLook.opacity(step, strong: strong)
            // A faint navy halo keeps white marks readable on the light day skies; barely visible on dark ones.
            ctx.addFilter(.shadow(color: Color(DayPartLook.pill).opacity(strong ? 0.6 : 0.35), radius: 0.8))
            let tan = Foundation.tan(PrecipLook.slantDegrees * .pi / 180)
            // Leave out marks behind the amount pill: its fill is slightly see-through, so they would ghost through.
            let pill = PrecipLook.amountPillArea(size: size, water: DayPartLook.waterHeight(total))
            for m in marks {
                let box = snow ? CGRect(x: m.x - m.size / 2, y: m.y - m.size / 2, width: m.size, height: m.size)
                    : CGRect(x: m.x - m.size * tan, y: m.y, width: m.size * tan, height: m.size)
                if box.insetBy(dx: -1.5, dy: -1.5).intersects(pill) { continue }
                let color = Color.white.opacity(alpha * m.fade)
                if snow {
                    let r = m.size / 2
                    ctx.fill(Path(ellipseIn: CGRect(x: m.x - r, y: m.y - r, width: m.size, height: m.size)), with: .color(color))
                } else {
                    var line = Path()
                    line.move(to: CGPoint(x: m.x, y: m.y))
                    line.addLine(to: CGPoint(x: m.x - m.size * tan, y: m.y + m.size))
                    ctx.stroke(line, with: .color(color), style: StrokeStyle(lineWidth: PrecipLook.width(step, strong: strong), lineCap: .round))
                }
            }
        }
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

/// The next four parts of the day as windows of sky.
struct NextDayCard: View {
    let forecast: PlaceForecast
    let now: Date

    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.colorSchemeContrast) private var contrast
    static func height(fog: Bool = false) -> CGFloat { CGFloat(DayPartLook.windowHeight(fog: fog)) }
    static let gap: CGFloat = 6

    private var timeZone: TimeZone { forecast.place.timeZone }

    private var parts: [DayPart] {
        DayPart.split(HourlyText.upcoming(forecast.hourlyStrip, now: now), timeZone: timeZone)
    }

    /// Environment Canada's fog or mist sentences that cover this part of the day (its local date and slot).
    private func fog(_ p: DayPart) -> [FogForecast.Mention] {
        guard let fog = forecast.fog, let first = p.hours.first else { return [] }
        return fog.mentions(date: LocalDate.of(first.time, in: timeZone), slot: p.slot, now: now)
    }

    var body: some View {
        let parts = self.parts
        if !parts.isEmpty {
            let anyFog = parts.contains { !fog($0).isEmpty }
            Card(padding: EdgeInsets(top: 16, leading: 12, bottom: 14, trailing: 12), stretch: true) {
                VStack(alignment: .leading, spacing: 12) {
                    HStack(spacing: 8) {
                        Text("Next 24 hours").font(.inter(18, .extraBold, relativeTo: .headline))
                            .accessibilityAddTraits(.isHeader)
                        BetaPill()
                    }
                    .padding(.horizontal, 4)
                    if dynamicTypeSize.isAccessibilitySize {
                        VStack(spacing: 8) { ForEach(parts) { listRow($0) } }
                    } else {
                        windows(parts, fog: anyFog).frame(minHeight: Self.height(fog: anyFog), maxHeight: .infinity)
                        agreementRow(parts)
                    }
                    if let fog = forecast.fog, anyFog {
                        Label {
                            Text(verbatim: FogText.issued(fog, timeZone: timeZone) + ". " + fog.credit)
                        } icon: {
                            Image(systemName: "cloud.fog.fill")
                        }
                        .font(.inter(11.5, .regular, relativeTo: .caption2))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                        .padding(.horizontal, 4)
                    }
                }
            }
        }
    }

    private func windows(_ parts: [DayPart], fog anyFog: Bool) -> some View {
        GeometryReader { g in
            let n = CGFloat(parts.count)
            let w = (g.size.width - Self.gap * (n - 1)) / n
            let temps = parts.compactMap(\.temp)
            let lo = (temps.min() ?? 0) - 1.5, hi = (temps.max() ?? 1) + 1.5
            // Temperature height: 76 to 95 pt from the top (plus wordBand, and fogBand when any part has fog),
            // warmer higher, clear of the tallest water (to-do #69, #82).
            let top = DayPartLook.tempTop(fog: anyFog), bottom = DayPartLook.tempBottom(fog: anyFog)
            let band = bottom - top
            let y: (Double?) -> CGFloat = { t in bottom - band * CGFloat(((t ?? lo) - lo) / max(hi - lo, 0.1)) }
            let pts = parts.enumerated().map { i, p in CGPoint(x: (w + Self.gap) * CGFloat(i) + w / 2, y: y(p.temp)) }
            ZStack(alignment: .topLeading) {
                HStack(spacing: Self.gap) {
                    ForEach(parts) { window($0, fog: anyFog).frame(width: w) }
                }
                Path { path in
                    guard let f = pts.first else { return }
                    path.move(to: f)
                    for i in pts.indices.dropFirst() {
                        let a = pts[i - 1], b = pts[i]
                        path.addCurve(to: b, control1: CGPoint(x: (a.x + b.x) / 2, y: a.y), control2: CGPoint(x: (a.x + b.x) / 2, y: b.y))
                    }
                }
                .stroke(Color.white.opacity(0.85), style: StrokeStyle(lineWidth: 2, lineCap: .round, dash: [2, 4]))
                .shadow(color: .black.opacity(0.25), radius: 2)
                .accessibilityHidden(true)
                // Temperatures on top of the line, on a solid backing, so the line runs behind them.
                ForEach(Array(parts.enumerated()), id: \.element.id) { i, p in
                    Text(verbatim: ValueText.shortTemperature(p.temp, in: units.temperature))
                        .font(.inter(17, .extraBold, relativeTo: .headline))
                        .padding(.horizontal, 8).padding(.vertical, 2)
                        .background(Capsule().fill(DayPartLook.pill.color))
                        .overlay(Capsule().strokeBorder(Color.white.opacity(DayPartLook.tempBorderAlpha(p.slot))))
                        .position(pts[i])
                        .accessibilityHidden(true)
                }
            }
        }
    }

    /// Model agreement of each part (to-do #93), counted from the hourly values the part is made of: a small badge under
    /// each window, with one caption above the row. No badge for a part with fewer than 3 models or an older file.
    @ViewBuilder private func agreementRow(_ parts: [DayPart]) -> some View {
        let details = parts.map(agreement)
        if details.contains(where: { $0 != nil }) {
            VStack(alignment: .leading, spacing: 0) {
                Text("Model agreement", comment: "Caption over the row of agreement badges under the Next 24 hours windows")
                    .font(.inter(11.5, .semibold, relativeTo: .caption2))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .padding(.horizontal, 4)
                HStack(spacing: Self.gap) {
                    ForEach(Array(parts.enumerated()), id: \.element.id) { i, _ in
                        HStack {
                            if let detail = details[i] { AgreementButton(detail: detail) }
                        }
                        .frame(maxWidth: .infinity, minHeight: 26)
                    }
                }
            }
        }
    }

    private func agreement(_ p: DayPart) -> Agreement.Detail? {
        guard let first = p.hours.first, let last = p.hours.last else { return nil }
        let style = Date.FormatStyle(timeZone: timeZone).hour()
        let range = String(localized: "\(first.time.formatted(style)) to \(last.time.addingTimeInterval(3600).formatted(style))",
                           comment: "Agreement popup: the hours a part of the day covers, start then end")
        return Agreement.detail(p.hours, title: "\(p.name), \(range)", sources: forecast.sources)
    }

    private func sky(_ slot: Int) -> [Color] {
        let s = DayPartLook.sky(slot)
        return [s.top.color, s.bottom.color]
    }

    private func amountText(_ p: DayPart) -> String {
        guard let total = p.total else { return ValueText.missing }
        guard total >= 0.05 else { return String(localized: "Dry", comment: "Next 24 hours: no precipitation in this part") }
        if p.isSnow {
            switch units.rain {
            case .millimetres: return "≈" + max(Int(total.rounded()), 1).formatted() + "\u{00A0}cm"
            case .inches: return "≈" + (total / 2.54).formatted(.number.precision(.fractionLength(1))) + "\u{00A0}in"
            }
        }
        return ValueText.precipitation(total, in: units.rain)
    }

    private func window(_ p: DayPart, fog anyFog: Bool) -> some View {
        let total = p.total ?? 0
        let wet = total >= 0.05
        let water = CGFloat(DayPartLook.waterHeight(total))
        let snow = p.isSnow
        let mid = p.hours[p.hours.count / 2].time
        return ZStack(alignment: .top) {
            LinearGradient(colors: sky(p.slot), startPoint: .top, endPoint: .bottom)
            if wet {
                PrecipMarks(slot: p.slot, total: total, snow: snow, strong: contrast == .increased, fog: anyFog)
                    .accessibilityHidden(true)
            }
            if wet {
                WaterFill(slot: p.slot, snow: snow, plain: contrast == .increased)
                    .frame(height: water + DayPartLook.surfaceInset(snow: snow))
                    .frame(maxHeight: .infinity, alignment: .bottom)
                    .accessibilityHidden(true)
            }
            VStack(spacing: 4) {
                Text(verbatim: p.name).font(.inter(12, .bold, relativeTo: .caption))
                    .foregroundStyle(.white.opacity(0.9)).lineLimit(1).minimumScaleFactor(0.8)
                ConditionIcon(condition: p.condition, night: Daylight.isNight(mid, place: forecast.place), size: 32,
                              cloudPct: p.hours.compactMap(\.cloudPct).max(), rate: p.peakRate)
                // The word for the icon's condition, in its own two-line band so every window keeps one height.
                Text(verbatim: p.word ?? "")
                    .font(.inter(10.5, .semibold, relativeTo: .caption2))
                    .foregroundStyle(Color(Palette.textBody))
                    .multilineTextAlignment(.center)
                    .lineLimit(2).minimumScaleFactor(0.75)
                    .padding(.horizontal, 5).padding(.vertical, 1)
                    .background(RoundedRectangle(cornerRadius: 6).fill(Color.black.opacity(DayPartLook.wordBackingAlpha)))
                    .opacity(p.word == nil ? 0 : 1)
                    .frame(maxWidth: .infinity)
                    .frame(height: DayPartLook.wordBand, alignment: .top)
                    .padding(.horizontal, 3)
                    .padding(.top, -2)
                if anyFog {
                    let fog = self.fog(p)
                    ZStack(alignment: .top) {
                        if !fog.isEmpty {
                            HStack(spacing: 3) {
                                Image(systemName: "cloud.fog.fill").font(.system(size: 9, weight: .bold))
                                Text(verbatim: FogText.short(fog)).font(.inter(10.5, .extraBold, relativeTo: .caption2))
                            }
                            .foregroundStyle(.white)
                            .padding(.horizontal, 6).padding(.vertical, 2)
                            .background(Capsule().fill(Color.black.opacity(0.3)))
                            .lineLimit(1)
                        }
                    }
                    .frame(height: DayPartLook.fogBand, alignment: .top)
                }
            }
            .padding(.top, 8)
            VStack(spacing: 0) {
                Text(verbatim: amountText(p))
                    .font(.inter(11.5, .extraBold, relativeTo: .caption))
                    .foregroundStyle(.white)
                Text(verbatim: ValueText.percent(p.chance)).font(.inter(10, .bold, relativeTo: .caption2))
                    .foregroundStyle(.white.opacity(DayPartLook.chanceAlpha))
            }
            .lineLimit(1).minimumScaleFactor(0.7)
            .padding(.horizontal, 7)
            .frame(height: DayPartLook.amountPillHeight)
            // The temperature pill's navy, slightly see-through, so it reads on any sky or water (to-do #69).
            .background(RoundedRectangle(cornerRadius: 8).fill(DayPartLook.pill.color.opacity(DayPartLook.pillAlpha)))
            .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(Color.white.opacity(0.25)))
            .frame(maxHeight: .infinity, alignment: .bottom)
            .padding(.bottom, DayPartLook.amountPillBottom(water: water))
        }
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken(p)))
    }

    /// Largest text sizes: a plain list, so nothing squeezes.
    private func listRow(_ p: DayPart) -> some View {
        HStack(spacing: 10) {
            HStack(spacing: 10) {
                ConditionIcon(condition: p.condition, night: Daylight.isNight(p.hours[p.hours.count / 2].time, place: forecast.place),
                              rate: p.peakRate)
                VStack(alignment: .leading, spacing: 2) {
                    Text(verbatim: p.name).font(.inter(15, .bold, relativeTo: .body))
                    if let word = p.word {
                        Text(verbatim: word).font(.inter(14, .semibold, relativeTo: .body))
                            .foregroundStyle(Color(Palette.textBody))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    Text(verbatim: "\(ValueText.shortTemperature(p.temp, in: units.temperature)) · \(amountText(p)) · \(ValueText.percent(p.chance))")
                        .font(.inter(14, .regular, relativeTo: .body))
                        .foregroundStyle(Color(Palette.textBody))
                        .fixedSize(horizontal: false, vertical: true)
                    ForEach(fog(p)) { m in
                        Text(verbatim: FogText.sentence(m))
                            .font(.inter(14, .regular, relativeTo: .body))
                            .foregroundStyle(Color(Palette.textBody))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                Spacer(minLength: 0)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: spoken(p)))
            if let detail = agreement(p) { AgreementButton(detail: detail) }
        }
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 14).fill(CardFill.tileColor))
    }

    private func spoken(_ p: DayPart) -> String {
        Self.spoken(p, temperature: units.temperature, amount: amountText(p), fog: fog(p))
    }

    /// The tile's VoiceOver label: part, condition word (to-do #98), temperature, amount, chance, then any fog.
    static func spoken(_ p: DayPart, temperature: TemperatureUnit, amount: String, fog: [FogForecast.Mention]) -> String {
        let temp = ValueText.shortTemperature(p.temp, in: temperature)
        let text = p.word.map {
            String(localized: "\(p.name), \($0): \(temp), \(amount), chance \(ValueText.percent(p.chance)).",
                   comment: "VoiceOver, Next 24 hours: part of the day, condition word, temperature, amount, chance")
        } ?? String(localized: "\(p.name): \(temp), \(amount), chance \(ValueText.percent(p.chance)).",
                    comment: "VoiceOver, Next 24 hours: part of the day, temperature, amount, chance")
        return fog.isEmpty ? text : text + " " + FogText.spoken(fog)
    }
}

#if DEBUG
#Preview("Summary and next 24 hours") {
    let model = ForecastScreenModel.previewFixture(beta: true)
    ScrollView {
        VStack(spacing: 14) {
            DaySummaryCard(forecast: model.forecast!, now: PreviewClock.beta)
            NextDayCard(forecast: model.forecast!, now: PreviewClock.beta)
            HourlyCard(forecast: model.forecast!, now: PreviewClock.beta)
        }
        .padding(16)
    }
    .background { SkyView(style: SkyStyle(time: .night, weather: .cloudy)) }
}
#endif
