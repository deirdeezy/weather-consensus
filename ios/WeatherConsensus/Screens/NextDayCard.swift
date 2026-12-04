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

    /// The part's condition: the wettest hour's when it has rain or snow, otherwise the most common one.
    var condition: WeatherCondition? {
        if let w = wettest, w.condition?.isPrecipitation == true, (w.precipMM ?? 0) >= 0.1 { return w.condition }
        let counts = Dictionary(grouping: hours.compactMap(\.condition), by: { $0 })
        return counts.max { $0.value.count < $1.value.count }?.key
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
    static func kindWords(_ wet: [ForecastHour]) -> String {
        let snow = wet.filter { $0.condition == .snow }.count
        let mixed = wet.contains { $0.condition == .mixed } || (snow > 0 && snow < wet.count)
        if mixed { return String(localized: "Rain and snow", comment: "Condition: rain and snow mixed (the mixed condition)") }
        if snow == wet.count { return String(localized: "Snow", comment: "Summary line: kind") }
        let peak = wet.compactMap { HourlyText.rate($0) }.max() ?? 0
        if peak >= SkyLook.heavyRainMin { return String(localized: "Heavy rain at times", comment: "Summary line: kind") }
        if peak > SkyLook.lightRainMax { return String(localized: "Rain", comment: "Summary line: kind") }
        return String(localized: "Light rain", comment: "Summary line: kind")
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
    static let windowHeight: Double = 210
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
    static let waveAmplitude: Double = 0.9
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

    /// Water height, pt: full (70) at 6 mm, at least 8 when wet.
    static func waterHeight(_ total: Double) -> Double {
        total >= 0.05 ? max(min(total / 6, 1).squareRoot() * 70, 8) : 0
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
    static func skyAtEdge(_ slot: Int, total: Double, lift: Double = 0) -> RGB {
        let s = sky(slot)
        return s.top.mixed(with: s.bottom, (windowHeight - waterHeight(total) - lift) / windowHeight)
    }

    /// Contrast of the water edge against the sky above it: the better of the meniscus line and the water itself,
    /// at the wave's crest and trough. `increased`: Increase Contrast (solid line).
    static func edgeContrast(_ slot: Int, total: Double, snow: Bool, increased: Bool = false) -> Double {
        let a = snow ? 0 : waveAmplitude
        return [-a, a].map { lift in
            let sky = skyAtEdge(slot, total: total, lift: lift)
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
        if let sentence = DaySummary.sentence(HourlyText.upcoming(forecast.hourlyStrip, now: now), unit: units.rain,
                                               timeZone: forecast.place.timeZone) {
            Card(padding: EdgeInsets(top: 14, leading: 14, bottom: 14, trailing: 14)) {
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: "text.bubble.fill").foregroundStyle(Color(Palette.link))
                        .accessibilityHidden(true)
                    Text(verbatim: sentence)
                        .font(.inter(15, .semibold, relativeTo: .body))
                        .fixedSize(horizontal: false, vertical: true)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    BetaPill()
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
    static let height = CGFloat(DayPartLook.windowHeight)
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
            Card(padding: EdgeInsets(top: 16, leading: 12, bottom: 14, trailing: 12)) {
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
                        windows(parts).frame(height: Self.height)
                    }
                    if let fog = forecast.fog, parts.contains(where: { !self.fog($0).isEmpty }) {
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

    private func windows(_ parts: [DayPart]) -> some View {
        GeometryReader { g in
            let n = CGFloat(parts.count)
            let w = (g.size.width - Self.gap * (n - 1)) / n
            let temps = parts.compactMap(\.temp)
            let lo = (temps.min() ?? 0) - 1.5, hi = (temps.max() ?? 1) + 1.5
            // Temperature height: 96 to 150 pt from the top, warmer higher.
            let y: (Double?) -> CGFloat = { t in 150 - 54 * CGFloat(((t ?? lo) - lo) / max(hi - lo, 0.1)) }
            let pts = parts.enumerated().map { i, p in CGPoint(x: (w + Self.gap) * CGFloat(i) + w / 2, y: y(p.temp)) }
            ZStack(alignment: .topLeading) {
                HStack(spacing: Self.gap) {
                    ForEach(parts) { window($0).frame(width: w) }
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
                        .overlay(Capsule().strokeBorder(Color.white.opacity(0.25)))
                        .position(pts[i])
                        .accessibilityHidden(true)
                }
            }
        }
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

    private func window(_ p: DayPart) -> some View {
        let total = p.total ?? 0
        let wet = total >= 0.05
        let water = CGFloat(DayPartLook.waterHeight(total))   // full at 6 mm
        let snow = p.isSnow
        let mid = p.hours[p.hours.count / 2].time
        return ZStack(alignment: .top) {
            LinearGradient(colors: sky(p.slot), startPoint: .top, endPoint: .bottom)
            if wet {
                Canvas { ctx, size in
                    let n = 4 + Int(min(total * 3, 10))
                    for k in 0..<n {
                        let x = CGFloat((k * 37) % max(Int(size.width - 8), 1)) + 4
                        let y0 = 62 + CGFloat((k * 23) % 60)
                        if p.isSnow {
                            ctx.fill(Path(ellipseIn: CGRect(x: x, y: y0, width: 3, height: 3)), with: .color(.white.opacity(0.8)))
                        } else {
                            var l = Path()
                            l.move(to: CGPoint(x: x + 2, y: y0))
                            l.addLine(to: CGPoint(x: x, y: y0 + 8))
                            ctx.stroke(l, with: .color(.white.opacity(0.45)), style: StrokeStyle(lineWidth: 1.3, lineCap: .round))
                        }
                    }
                }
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
                              cloudPct: p.hours.compactMap(\.cloudPct).max(), rate: p.wettest.flatMap(HourlyText.rate))
                let fog = self.fog(p)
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
            .padding(.top, 8)
            VStack(spacing: 0) {
                Text(verbatim: amountText(p))
                    .font(.inter(12, .extraBold, relativeTo: .caption))
                    .foregroundStyle(.white)
                Text(verbatim: ValueText.percent(p.chance)).font(.inter(10.5, .bold, relativeTo: .caption2))
                    .foregroundStyle(.white.opacity(DayPartLook.chanceAlpha))
            }
            .padding(.horizontal, 8).padding(.vertical, 3)
            // The temperature pill's navy, slightly see-through, so it reads on any sky or water (to-do #69).
            .background(RoundedRectangle(cornerRadius: 8).fill(DayPartLook.pill.color.opacity(DayPartLook.pillAlpha)))
            .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(Color.white.opacity(0.25)))
            .frame(maxHeight: .infinity, alignment: .bottom)
            .padding(.bottom, 6)
        }
        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 16, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken(p)))
    }

    /// Largest text sizes: a plain list, so nothing squeezes.
    private func listRow(_ p: DayPart) -> some View {
        HStack(spacing: 10) {
            ConditionIcon(condition: p.condition, night: Daylight.isNight(p.hours[p.hours.count / 2].time, place: forecast.place))
            VStack(alignment: .leading, spacing: 2) {
                Text(verbatim: p.name).font(.inter(15, .bold, relativeTo: .body))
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
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 14).fill(Color(Palette.heroPanel)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken(p)))
    }

    private func spoken(_ p: DayPart) -> String {
        let text = String(localized: "\(p.name): \(ValueText.shortTemperature(p.temp, in: units.temperature)), \(amountText(p)), chance \(ValueText.percent(p.chance)).",
                          comment: "VoiceOver, Next 24 hours: part of the day, temperature, amount, chance")
        let fog = self.fog(p)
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
