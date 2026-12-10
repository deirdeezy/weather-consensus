import SwiftUI

// The next 24 hours at a glance (owner, 28 Nov 2026):
// - DaySummaryCard: one plain sentence for the next 12 hours, written on the phone from the hour-by-hour data.
// - NextDayCard: the next four parts of the day (night, morning, afternoon, evening) as small windows of sky:
//   the temperature at its own height with a dotted line threading through all four, and rain or snow filling
//   each window from the bottom like rising water, with the amount and chance on it.
// Both are a beta built from the beta hour-by-hour data: no accuracy claim, no promise of when it changes.

// `DayPart`, `DaySummary`, `DayPartLook` and `WaterFill` live in `ForecastShared/Screens/DayParts.swift`
// so the app and widgets share them.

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
