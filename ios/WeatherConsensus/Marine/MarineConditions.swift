import SwiftUI

// MARK: - Warnings

/// ECCC marine warnings at the top, in the app's alert style.
/// As on Weather (#68): a complete, recent, verified check with nothing listed shows nothing at all.
/// Known warnings always show in orange with ECCC's words as sent. Any check that is over 90 minutes old,
/// incomplete, missing, or whose source update is over 12 hours old also shows a grey banner alongside any
/// listed warnings, so an active warning is never hidden and the screen never implies there are no warnings.
struct MarineWarning: View {
    let area: CoastalArea
    let bulletin: MarineForecast.Bulletin?
    let now: Date

    static func isShown(_ bulletin: MarineForecast.Bulletin?, now: Date) -> Bool {
        !shownEvents(bulletin).isEmpty || showsNotChecked(bulletin, now: now)
    }

    /// Active warnings from the bulletin are never hidden, even when the check is stale or incomplete.
    static func shownEvents(_ bulletin: MarineForecast.Bulletin?) -> [MarineForecast.Event] {
        bulletin?.events ?? []
    }

    /// Whether the grey banner is shown alongside any listed warnings.
    static func showsNotChecked(_ bulletin: MarineForecast.Bulletin?, now: Date) -> Bool {
        !(bulletin?.warningsVerified(at: now) ?? false)
    }

    /// The grey banner's first line: why the warning status is not known.
    static func notCheckedLine(_ bulletin: MarineForecast.Bulletin?, now: Date, zone: TimeZone) -> String {
        guard let bulletin else { return String(localized: "Marine warnings not checked") }
        let since = MarineFormat.clock(bulletin.checked, now: now, zone)
        if !bulletin.checked.isRecent(at: now, hours: 1.5) {
            if now < bulletin.checked { return String(localized: "Marine warnings not checked") }
            return String(localized: "Marine warnings not checked since \(since)")
        }
        if !bulletin.complete { return String(localized: "Marine warning check incomplete at \(since)") }
        if !bulletin.updated.isRecent(at: now, hours: 12) {
            if now < bulletin.updated { return String(localized: "Marine warnings not checked") }
            let updated = MarineFormat.clock(bulletin.updated, now: now, zone)
            return String(localized: "ECCC marine warnings not updated since \(updated)")
        }
        return String(localized: "Marine warnings not checked since \(since)")
    }

    var body: some View {
        if Self.isShown(bulletin, now: now) {
            VStack(spacing: 10) {
                if let b = bulletin {
                    ForEach(Array(Self.shownEvents(b).enumerated()), id: \.offset) { _, e in warning(e, checked: b.checked) }
                }
                if Self.showsNotChecked(bulletin, now: now) {
                    notChecked
                }
            }
        }
    }

    private func warning(_ e: MarineForecast.Event, checked: Date) -> some View {
        let level = AlertLevel.orange
        return VStack(alignment: .leading, spacing: 4) {
            Label {
                Text(verbatim: e.name).font(.inter(16, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
            } icon: { Image(systemName: "exclamationmark.triangle.fill") }
            Text(verbatim: [e.location, e.status].joined(separator: " · "))
                .font(.inter(13.5, .semibold, relativeTo: .footnote))
            Text("ECCC, checked \(MarineFormat.clock(checked, now: now, area.zone))")
                .font(.inter(13, .medium, relativeTo: .footnote))
            Link(destination: area.warningsURL) {
                Text("Read it on weather.gc.ca").font(.inter(13.5, .bold, relativeTo: .footnote)).underline()
                    .frame(minHeight: 44, alignment: .leading)
            }
        }
        .foregroundStyle(level.text.color)
        .padding(.horizontal, 16).padding(.top, 13).padding(.bottom, 2)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(level.fill.color))
        .shadow(color: Color(Palette.ink).opacity(0.22), radius: 10, y: 8)
        .accessibilityElement(children: .contain)
    }

    private var notChecked: some View {
        let level = AlertLevel.other
        return VStack(alignment: .leading, spacing: 6) {
            Label {
                Text(verbatim: Self.notCheckedLine(bulletin, now: now, zone: area.zone))
                    .font(.inter(15, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
            } icon: { Image(systemName: "exclamationmark.circle.fill") }
            Text("Warnings may be in effect. Check ECCC before you go out.")
                .font(.inter(13.5, .medium, relativeTo: .footnote))
                .fixedSize(horizontal: false, vertical: true)
            Link(destination: area.warningsURL) {
                Text("Check marine warnings on weather.gc.ca").font(.inter(13.5, .bold, relativeTo: .footnote)).underline()
                    .frame(minHeight: 44, alignment: .leading)
            }
        }
        .foregroundStyle(level.text.color)
        .padding(.horizontal, 16).padding(.top, 13).padding(.bottom, 2)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(level.fill.color))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Color.white.opacity(0.35)))
        .accessibilityElement(children: .contain)
    }
}

typealias MarineWarningSection = MarineWarning

// MARK: - Right now (buoy)

/// The buoy's latest reading in big tiles. Hidden behind a clear stale panel once it is over 3 hours old.
struct MarineNowCard: View {
    let area: CoastalArea
    let buoy: MarineForecast.Buoy?
    let now: Date
    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var typeSize

    static let freshHours = 3.0

    var body: some View {
        MarineCard(title: "Right now", icon: "dot.radiowaves.left.and.right") {
            if let o = buoy {
                VStack(alignment: .leading, spacing: 2) {
                    Text("\(area.buoyName) buoy").font(.inter(14, .bold, relativeTo: .subheadline))
                    Text("Measured \(MarineFormat.clock(o.observed, now: now, area.zone)) · \(MarineFormat.age(o.observed, at: now))")
                        .font(.inter(13, .semibold, relativeTo: .footnote))
                        .foregroundStyle(Color(Palette.textBody))
                }
                .fixedSize(horizontal: false, vertical: true)
                if o.observed.isRecent(at: now, hours: Self.freshHours) { tiles(o) } else { stale(o) }
            } else {
                MarineEmpty(icon: "dot.radiowaves.left.and.right", text: String(localized: "No buoy reading in the latest marine file."))
            }
            MarineSourceLine(title: String(localized: "ECCC buoy \(area.buoy) via NOAA NDBC"), url: MarineLinks.buoy)
        }
    }

    @ViewBuilder private func tiles(_ o: MarineForecast.Buoy) -> some View {
        let wind = o.windMS.map { $0 * 3.6 }
        let gust = o.gustMS.map { $0 * 3.6 }
        let feet = units.rain == .inches
        let windTile = MarineTile(title: String(localized: "Wind"), icon: "wind",
                                  value: MarineWind.knotsText(wind),
                                  notes: [windNote(o, gust: gust), MarineWind.appUnitText(wind, units.wind)],
                                  strength: MarineStrength(kmh: wind),
                                  gust: MarineStrength.gustCaution(gustKmh: gust, windKmh: wind),
                                  arrow: MarineWind.arrow(from: o.direction, kmh: wind), compass: true)
        let waves = MarineTile(title: String(localized: "Waves"), icon: "water.waves",
                               value: MarineFormat.height(o.waves, feet: feet),
                               notes: [String(localized: "Significant height"),
                                       o.waves == nil ? nil : MarineFormat.height(o.waves, feet: !feet)].compactMap { $0 })
        let water = MarineTile(title: String(localized: "Water"), icon: "thermometer.medium",
                               value: ValueText.temperature(o.water, in: units.temperature),
                               notes: [String(localized: "Sea surface"),
                                       o.water == nil ? nil : ValueText.temperature(o.water, in: units.temperature == .celsius ? .fahrenheit : .celsius)].compactMap { $0 })
        VStack(spacing: 8) {
            windTile
            if typeSize.isAccessibilitySize {
                waves; water
            } else {
                Grid(horizontalSpacing: 8, verticalSpacing: 8) { GridRow { waves; water } }
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    private func windNote(_ o: MarineForecast.Buoy, gust: Double?) -> String {
        let wind = o.windMS.map { $0 * 3.6 }
        var parts: [String] = []
        if let d = o.direction, MarineWind.arrow(from: d, kmh: wind) != nil {
            parts.append(String(localized: "From \(ValueText.compass(d))"))
        }
        if gust != nil { parts.append(String(localized: "gusts \(MarineWind.knotsText(gust))")) }
        return parts.joined(separator: " · ")
    }

    private func stale(_ o: MarineForecast.Buoy) -> some View {
        MarineEmpty(icon: "clock.badge.exclamationmark",
                    text: String(localized: "Reading is over 3 hours old, so its values are hidden. They may no longer be true."))
    }
}

/// A plain inset panel for a missing or hidden value.
struct MarineEmpty: View {
    let icon: String
    let text: String

    var body: some View {
        Label { Text(verbatim: text).fixedSize(horizontal: false, vertical: true) } icon: { Image(systemName: icon) }
            .font(.inter(14, .semibold, relativeTo: .subheadline))
            .foregroundStyle(Color(Palette.textBody))
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(CardFill.tileColor))
    }
}

/// One tile: icon chip and title, big value, notes, and for wind a compass and the level pill.
/// At large text sizes everything stacks, so values never shrink and pills never truncate.
struct MarineTile: View {
    let title: String
    let icon: String
    let value: String
    var notes: [String] = []
    var strength: MarineStrength? = nil
    /// The gust caution (`MarineStrength.gustCaution`), shown beside the level.
    var gust: MarineStrength? = nil
    var arrow: Double? = nil
    var compass = false
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let large = typeSize.isAccessibilitySize
        HStack(alignment: .center, spacing: 12) {
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 8) {
                    Image(systemName: icon)
                        .font(.system(size: 11, weight: .semibold))
                        .foregroundStyle(Color(Palette.windTint))
                        .frame(width: 22, height: 22)
                        .background(Circle().fill(Color(Palette.windTint).opacity(0.18)))
                    Text(verbatim: title)
                        .font(.inter(12.5, .bold, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .lineLimit(large ? 2 : 1)
                }
                // The wide wind tile keeps its pill beside the value; narrow tiles and large text put it underneath.
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(verbatim: value)
                        .font(.inter(compass ? 30 : 24, .extraBold, relativeTo: .title))
                        .tracking(-0.3)
                        .lineLimit(large ? 3 : 1)
                        .minimumScaleFactor(large ? 1 : 0.7)
                        .fixedSize(horizontal: false, vertical: large)
                    if compass, !large, gust == nil, let strength { StrengthPill(strength: strength, small: true) }
                }
                if !compass || large || gust != nil, strength != nil || gust != nil {
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 6) { pills }
                        VStack(alignment: .leading, spacing: 4) { pills }
                    }
                }
                ForEach(notes.filter { !$0.isEmpty }, id: \.self) { note in
                    Text(verbatim: note)
                        .font(.inter(12.5, .regular, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            if compass && !large {
                Spacer(minLength: 0)
                MarineCompass(degrees: arrow)
            }
        }
        .padding(12)
        // Tiles in a grid row share the tallest one's height; the lone wind tile keeps its own.
        .frame(maxWidth: .infinity, maxHeight: compass ? nil : .infinity, alignment: .topLeading)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(CardFill.tileColor))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: ([title, value] + notes + [strength?.name, gust?.gustName].compactMap { $0 }).joined(separator: ", ")))
    }

    @ViewBuilder private var pills: some View {
        if let strength { StrengthPill(strength: strength, small: true) }
        if let gust { GustPill(strength: gust, small: true) }
    }
}

/// A compass with the arrow pointing the way the wind blows. Calm or unknown: no arrow.
struct MarineCompass: View {
    let degrees: Double?
    var size: CGFloat = 58

    var body: some View {
        ZStack {
            Circle().stroke(Color.white.opacity(0.25), lineWidth: 1.5)
            Group {
                Text(verbatim: "N").offset(y: -size / 2 + 8)
                Text(verbatim: "E").offset(x: size / 2 - 8)
                Text(verbatim: "S").offset(y: size / 2 - 8)
                Text(verbatim: "W").offset(x: -size / 2 + 8)
            }
            .font(.system(size: 9, weight: .bold))
            .foregroundStyle(Color(Palette.textSecondary))
            if let degrees {
                Image(systemName: "arrow.up").font(.system(size: 22, weight: .bold))
                    .foregroundStyle(Color(Palette.windTint))
                    .rotationEffect(.degrees(degrees))
            }
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}

// MARK: - ECCC forecast

/// ECCC's own forecast for the channel, word for word, with its top wind turned into a level pill.
struct MarineOfficialCard: View {
    let area: CoastalArea
    let bulletin: MarineForecast.Bulletin?
    let now: Date
    @State private var showsExtended = false

    var body: some View {
        MarineCard(title: "ECCC forecast", icon: "text.bubble") {
            if let bulletin, !bulletin.products.isEmpty {
                ForEach(Array(bulletin.products.enumerated()), id: \.offset) { _, p in
                    let fresh = p.issued.isRecent(at: now, hours: p.kind == "extendedForecast" ? 36 : 12)
                    if p.kind == "extendedForecast" {
                        // A plain button with our own chevron: the system disclosure chevron drew black on navy.
                        Button {
                            withAnimation(.snappy) { showsExtended.toggle() }
                        } label: {
                            HStack(alignment: .center, spacing: 8) {
                                productHeader(p, fresh: fresh, title: String(localized: "Next 3 days"))
                                Spacer(minLength: 0)
                                Image(systemName: "chevron.down")
                                    .font(.system(size: 15, weight: .bold))
                                    .foregroundStyle(Color(Palette.link))
                                    .rotationEffect(.degrees(showsExtended ? 180 : 0))
                                    .frame(width: 44, height: 44)
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityValue(showsExtended ? Text("Shown") : Text("Hidden"))
                        if showsExtended {
                            product(p, fresh: fresh, extended: true)
                        }
                    } else {
                        productHeader(p, fresh: fresh, title: p.kind == "waveForecast" ? String(localized: "Waves") : nil)
                        product(p, fresh: fresh, extended: false)
                    }
                }
            } else {
                MarineEmpty(icon: "text.badge.xmark", text: String(localized: "ECCC forecast unavailable in the latest marine file."))
            }
            MarineSourceLine(title: String(localized: "Full forecast on weather.gc.ca"), url: area.forecastURL,
                             note: String(localized: "Data Source: Environment and Climate Change Canada"))
        }
    }

    private func productHeader(_ p: MarineForecast.Product, fresh: Bool, title: String?) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            if let title {
                Text(verbatim: title).font(.inter(15, .extraBold, relativeTo: .subheadline))
            }
            if fresh, let peak = MarineWind.peakKnots(for: p) {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text("Wind up to \(peak)\u{00A0}kt").font(.inter(title == nil ? 22 : 16, .extraBold, relativeTo: .title3))
                    StrengthPill(strength: MarineStrength(knots: peak), small: title != nil)
                }
            }
            Text("\(p.location) · issued \(MarineFormat.clock(p.issued, now: now, area.zone))")
                .font(.inter(12.5, .semibold, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder
    private func product(_ p: MarineForecast.Product, fresh: Bool, extended: Bool) -> some View {
        if fresh {
            VStack(alignment: .leading, spacing: 8) {
                ForEach(Array(p.lines.enumerated()), id: \.offset) { i, line in
                    if extended, let split = Self.dayLead(line) {
                        (Text(verbatim: split.day).font(.inter(14.5, .extraBold, relativeTo: .body))
                         + Text(verbatim: " " + split.rest))
                            .font(.inter(14.5, .regular, relativeTo: .body))
                    } else if i == 0 && !extended && line.count < 40 {
                        Text(verbatim: line).font(.inter(13, .bold, relativeTo: .footnote))
                            .foregroundStyle(Color(Palette.textSecondary))
                    } else {
                        Text(verbatim: line).font(.inter(15, .regular, relativeTo: .body))
                    }
                }
            }
            .foregroundStyle(Color(Palette.textBody))
            .fixedSize(horizontal: false, vertical: true)
        } else {
            MarineEmpty(icon: "clock.badge.exclamationmark",
                        text: String(localized: "This forecast is out of date. Check the full forecast on weather.gc.ca."))
        }
    }

    /// "Saturday Wind ..." reads as the day in bold, then ECCC's words.
    static func dayLead(_ line: String) -> (day: String, rest: String)? {
        let days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        guard let first = line.split(separator: " ").first, days.contains(String(first)) else { return nil }
        return (String(first), String(line.dropFirst(first.count)).trimmingCharacters(in: .whitespaces))
    }
}

// MARK: - Next hours

struct MarineHoursCard: View {
    let area: CoastalArea
    let doc: MarineForecast?
    let hours: [MarineForecast.Hour]
    let now: Date
    @ForecastColumns private var wide
    @Environment(\.unitChoice) private var units

    var body: some View {
        let shown = Array(hours.prefix(wide ? 24 : 12))
        MarineCard(title: wide ? "Next 24 hours" : "Next 12 hours", icon: "wind", beta: true) {
            if shown.isEmpty {
                MarineEmpty(icon: "clock.badge.exclamationmark", text: String(localized: "Model hours unavailable or out of date."))
            } else {
                MarineRangeSummary(hours: shown)
                MarineWindChart(hours: shown, zone: area.zone,
                                markers: [.init(date: now, label: String(localized: "Now"), colour: Palette.nowMarker)])
                MarineChartKey()
                Text(verbatim: MarineRangeSummary.rainLine(shown, unit: units.rain))
                    .font(.inter(13, .medium, relativeTo: .footnote))
                    .foregroundStyle(Color(Palette.textBody))
                Text("Model wind at the \(area.buoyName) grid point. Shore terrain can change it.")
                    .font(.inter(12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let doc {
                Text("Model file updated \(MarineFormat.clock(doc.published, now: now, area.zone))")
                    .font(.inter(12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
            }
            MarineModelCredit()
        }
    }
}

/// "Wind 0 to 4 kt" with its level (and a gust caution when the gusts are higher), gusts and the app's unit underneath.
struct MarineRangeSummary: View {
    let hours: [MarineForecast.Hour]
    @Environment(\.unitChoice) private var units

    var body: some View {
        let winds = hours.compactMap(\.wind)
        let gust = hours.compactMap(\.gust).max()
        VStack(alignment: .leading, spacing: 4) {
            ViewThatFits(in: .horizontal) {
                HStack(alignment: .firstTextBaseline, spacing: 8) { rangeText; pill }
                VStack(alignment: .leading, spacing: 4) { rangeText; pill }
            }
            Text(verbatim: [gust.map { String(localized: "Gusts to \(MarineWind.knotsText($0))") },
                            Self.appRange(winds.min(), winds.max(), units.wind)].compactMap { $0 }.joined(separator: " · "))
                .font(.inter(13.5, .semibold, relativeTo: .subheadline))
                .foregroundStyle(Color(Palette.textBody))
        }
        .accessibilityElement(children: .combine)
    }

    private var rangeText: some View {
        let winds = hours.compactMap(\.wind)
        return Text(verbatim: Self.range(winds.min(), winds.max()))
            .font(.inter(22, .extraBold, relativeTo: .title3))
            .fixedSize(horizontal: false, vertical: true)
    }

    private var pill: some View {
        LevelPills(windKmh: hours.compactMap(\.wind).max(), gustKmh: hours.compactMap(\.gust).max())
    }

    /// "Wind 0 to 4 kt", or "Wind 4 kt" when steady.
    static func range(_ low: Double?, _ high: Double?) -> String {
        guard let lo = MarineWind.knots(low), let hi = MarineWind.knots(high) else { return String(localized: "Wind unavailable") }
        return lo == hi ? String(localized: "Wind \(hi)\u{00A0}kt") : String(localized: "Wind \(lo) to \(hi)\u{00A0}kt")
    }

    static func appRange(_ low: Double?, _ high: Double?, _ unit: WindUnit) -> String? {
        guard let low, let high else { return nil }
        let lo = ValueText.windWhole(low, in: unit), hi = ValueText.windWhole(high, in: unit)
        return lo == hi ? ValueText.windNumber(hi, in: unit) : String(localized: "\(lo) to \(ValueText.windNumber(hi, in: unit))")
    }

    /// Rain over the hours shown, in the app's unit. Text only when none falls (no drop beside dry).
    static func rainLine(_ hours: [MarineForecast.Hour], unit: RainUnit) -> String {
        let amounts = hours.compactMap(\.rain)
        guard !amounts.isEmpty else { return String(localized: "Rain amounts unavailable.") }
        let total = amounts.reduce(0, +)
        if total < 0.1 { return String(localized: "No rain in the model for these hours.") }
        return String(localized: "Rain \(ValueText.precipitation(total, in: unit)) over these hours.")
    }
}

// MARK: - Next days

struct MarineDaysCard: View {
    let area: CoastalArea
    let hours: [MarineForecast.Hour]
    let now: Date

    var body: some View {
        let days = MarineDay.group(hours, zone: area.zone)
        let scale = Double(max(30, (days.compactMap { MarineWind.knots($0.highGust) }.max() ?? 0) + 4))
        MarineCard(title: "Next days", icon: "calendar", beta: true) {
            if days.isEmpty {
                MarineEmpty(icon: "clock.badge.exclamationmark", text: String(localized: "Model outlook unavailable or out of date."))
            } else {
                VStack(spacing: 0) {
                    ForEach(Array(days.enumerated()), id: \.element.id) { i, day in
                        if i > 0 { Divider().overlay(Color.white.opacity(0.12)) }
                        MarineDayRow(day: day, now: now, zone: area.zone, scale: scale)
                    }
                }
                Text("Bar: lowest to highest wind. Orange tick: strongest gust. Yellow line: 20 kt, where strong wind starts. The level follows the highest wind.")
                    .font(.inter(12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .fixedSize(horizontal: false, vertical: true)
            }
            MarineModelCredit()
        }
    }
}

struct MarineDayRow: View {
    let day: MarineDay
    let now: Date
    let zone: TimeZone
    let scale: Double
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.unitChoice) private var units
    /// The direction arrow grows with the text size.
    @ScaledMetric(relativeTo: .body) private var arrowSize: CGFloat = 14

    var body: some View {
        let layout = typeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
            : AnyLayout(HStackLayout(alignment: .center, spacing: 10))
        layout {
            VStack(alignment: .leading, spacing: 1) {
                Text(verbatim: MarineFormat.dayName(day.start, now: now, zone))
                    .font(.inter(15, .extraBold, relativeTo: .body))
                if let part = Self.partial(day, zone: zone) {
                    Text(verbatim: part).font(.inter(11.5, .medium, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                }
            }
            .frame(minWidth: typeSize.isAccessibilitySize ? nil : 78, alignment: .leading)
            Group {
                if let d = MarineWind.arrow(from: day.direction, kmh: day.highWind) {
                    Image(systemName: "arrow.up").rotationEffect(.degrees(d))
                } else {
                    Image(systemName: "circle").font(.system(size: 9))
                }
            }
            .font(.system(size: arrowSize, weight: .semibold))
            .foregroundStyle(Color(Palette.windTint))
            .frame(width: arrowSize + 4)
            VStack(alignment: .leading, spacing: 6) {
                ViewThatFits(in: .horizontal) {
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text(verbatim: Self.range(day)).font(.inter(15, .bold, relativeTo: .body))
                        Spacer(minLength: 4)
                        LevelPills(windKmh: day.highWind, gustKmh: day.highGust, small: true, alignment: .trailing)
                    }
                    VStack(alignment: .leading, spacing: 4) {
                        Text(verbatim: Self.range(day)).font(.inter(15, .bold, relativeTo: .body))
                        LevelPills(windKmh: day.highWind, gustKmh: day.highGust, small: true)
                    }
                }
                MarineRangeBar(low: day.lowWind, high: day.highWind, gust: day.highGust, scale: scale,
                               colour: day.strength?.fill ?? Palette.windTint)
                HStack(spacing: 12) {
                    if let g = MarineWind.knots(day.highGust) {
                        Text("Gusts \(g)\u{00A0}kt").foregroundStyle(Color(Palette.warm))
                    }
                    if let mm = day.rain, mm >= 0.1 {
                        Label { Text(verbatim: ValueText.precipitation(mm, in: units.rain)) } icon: { Image(systemName: "drop.fill") }
                            .foregroundStyle(.white)
                    }
                }
                .font(.inter(12.5, .semibold, relativeTo: .caption))
            }
        }
        .padding(.vertical, 10)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }

    static func range(_ day: MarineDay) -> String {
        guard let lo = MarineWind.knots(day.lowWind), let hi = MarineWind.knots(day.highWind) else { return MarineFormat.missing }
        return lo == hi ? String(localized: "\(hi)\u{00A0}kt") : String(localized: "\(lo) to \(hi)\u{00A0}kt")
    }

    /// "From 2 PM", "Until 1 PM" or "2 PM to 11 PM" when the model covers only part of the day.
    static func partial(_ day: MarineDay, zone: TimeZone) -> String? {
        let first = MarineWindChart.localHour(day.first, zone), last = MarineWindChart.localHour(day.last, zone)
        switch (first != 0, last != 23) {
        case (true, true): return String(localized: "\(MarineFormat.hour(day.first, zone)) to \(MarineFormat.hour(day.last, zone))")
        case (true, false): return String(localized: "From \(MarineFormat.hour(day.first, zone))")
        case (false, true): return String(localized: "Until \(MarineFormat.hour(day.last, zone))")
        case (false, false): return nil
        }
    }

    private var spoken: String {
        var parts = [day.start.formatted(Date.FormatStyle(timeZone: zone).weekday(.wide))]
        if let part = Self.partial(day, zone: zone) { parts.append(part) }
        if let lo = MarineWind.knots(day.lowWind), let hi = MarineWind.knots(day.highWind) {
            parts.append(String(localized: "wind \(lo) to \(hi) knots"))
        }
        if let g = MarineWind.knots(day.highGust) { parts.append(String(localized: "gusts to \(g) knots")) }
        if let d = day.direction, MarineWind.arrow(from: d, kmh: day.highWind) != nil {
            parts.append(String(localized: "from the \(ValueText.spokenCompass(d))"))
        }
        if let s = day.strength { parts.append(s.name) }
        if let mm = day.rain, mm >= 0.1 { parts.append(String(localized: "rain \(ValueText.precipitation(mm, in: units.rain))")) }
        return parts.joined(separator: ", ")
    }
}

/// Lowest to highest wind as a bar on a shared knot scale, the strongest gust as a tick.
struct MarineRangeBar: View {
    let low: Double?
    let high: Double?
    let gust: Double?
    let scale: Double
    let colour: RGB

    var body: some View {
        GeometryReader { g in
            let w = g.size.width
            let x: (Double?) -> CGFloat = { CGFloat(min(($0 ?? 0) / MarineWind.kmhPerKnot / scale, 1)) * w }
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.12))
                // ECCC's strong wind line on the same scale.
                Rectangle().fill(Color(MarineStrength.strong.fill))
                    .frame(width: 2, height: 14).offset(x: CGFloat(20 / scale) * w)
                Capsule().fill(Color(colour))
                    .frame(width: max(x(high) - x(low), 6))
                    .offset(x: min(x(low), w - 6))
                if gust != nil {
                    Capsule().fill(Color(Palette.warm)).frame(width: 3, height: 12).offset(x: min(x(gust), w - 3))
                }
            }
            .frame(height: 12)
        }
        .frame(height: 12)
        .accessibilityHidden(true)
    }
}
