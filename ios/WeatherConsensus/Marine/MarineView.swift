#if os(iOS)
import SwiftUI

extension EnvironmentValues {
    @Entry var marineWindUnit: WindUnit? = nil
}

struct MarineEntry: View {
    let area: CoastalArea
    let placeID: String
    let style: SkyStyle
    @State private var open = false

    var body: some View {
        Button { open = true } label: {
            Card {
                HStack(spacing: 12) {
                    Image(systemName: "water.waves").foregroundStyle(.cyan)
                    VStack(alignment: .leading, spacing: 3) {
                        Text("Marine & Fishing").font(.inter(17, .bold, relativeTo: .headline))
                        Text(verbatim: area.name).font(.inter(13, .regular, relativeTo: .subheadline))
                    }
                    Spacer()
                    Image(systemName: "chevron.right")
                }
            }
        }
        .buttonStyle(.plain)
        .sheet(isPresented: $open) { MarineView(area: area, placeID: placeID, style: style) }
    }
}

enum MarineSection: CaseIterable { case conditions, trip, fishing }

struct MarineView: View {
    let area: CoastalArea
    let placeID: String
    let style: SkyStyle
    let store: MarineStore
    @Environment(\.nowOverride) private var fixedNow
    @State private var doc: MarineForecast?
    @State private var cached = false
    @AppStorage("marineUseAppWindUnits") private var useAppWind = false
    @Environment(\.unitChoice) private var units
    @State private var loading = true
    @State private var section: MarineSection = .conditions
    @State private var launch = Date()
    @State private var back = Date().addingTimeInterval(4 * 3600)
    @Environment(\.dismiss) private var dismiss
    @Environment(\.horizontalSizeClass) private var width

    init(area: CoastalArea, placeID: String, style: SkyStyle, store: MarineStore = .shared,
         section: MarineSection = .conditions, launch: Date = .now) {
        self.area = area
        self.placeID = placeID
        self.style = style
        self.store = store
        _section = State(initialValue: section)
        _launch = State(initialValue: launch)
        _back = State(initialValue: launch.addingTimeInterval(4 * 3600))
    }

    var body: some View {
        TimelineView(.everyMinute) { clock in
            let now = fixedNow ?? clock.date
            VStack(spacing: 8) {
                HStack {
                    PlaceTitlePill(name: area.name, style: style, showsPin: false)
                    Spacer()
                    Button { dismiss() } label: { Image(systemName: "xmark.circle.fill").font(.title) }
                        .accessibilityLabel(Text("Close")).foregroundStyle(Color(style.headerInk))
                }
                Picker("Marine view", selection: $section) {
                    Text("Conditions").tag(MarineSection.conditions)
                    Text("Trip").tag(MarineSection.trip)
                    Text("Fishing").tag(MarineSection.fishing)
                }.pickerStyle(.segmented)
                    .background(Color(Palette.card), in: RoundedRectangle(cornerRadius: 9))
                    .environment(\.colorScheme, .dark)
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        if cached, doc != nil { Label("Cached marine data", systemImage: "icloud.slash").marineBanner() }
                        if loading && doc == nil { ProgressView("Loading marine data").marineBanner() }
                        if !loading && doc == nil { Text("Marine file unavailable. Official links still work.").marineBanner() }
                        switch section {
                        case .conditions: MarineConditions(area: area, doc: doc, now: now, cached: cached)
                        case .trip: MarineTrip(area: area, placeID: placeID, doc: doc, now: now,
                                               cached: cached, launch: $launch, back: $back)
                        case .fishing: MarineFishing(area: area, doc: doc, launch: launch, now: now)
                        }
                        Toggle("Use app wind units", isOn: $useAppWind).marineBanner()
                        Text("Kitimat local time · Trip planning only. Use official charts for navigation.")
                            .marineBanner()
                    }.padding(.vertical, 4)
                }.refreshable { await refresh() }
            }
            .padding(.horizontal, width == .regular ? 28 : 14)
            .padding(.top, 14)
            .frame(maxWidth: width == .regular ? 760 : .infinity)
            .frame(maxWidth: .infinity)
            .background { SkyView(style: style) }
        }
        .environment(\.marineWindUnit, useAppWind ? units.wind : nil)
        .environment(\.timeZone, area.zone)
        .font(.inter(15, .regular, relativeTo: .body))
        .task(id: area) {
            doc = await store.saved(area)
            cached = doc != nil
            await refresh()
        }
    }

    private func refresh() async {
        let result = await store.load(area)
        guard !Task.isCancelled else { return }
        doc = result.0
        cached = result.cached
        loading = false
    }
}

extension View {
    func marineBanner() -> some View {
        self.font(.inter(13, .semibold, relativeTo: .footnote))
            .foregroundStyle(.white).padding(9)
            .background(Color(Palette.card), in: RoundedRectangle(cornerRadius: 12))
    }
}

struct MarineCard<Content: View>: View {
    let title: LocalizedStringKey
    var beta = false
    @ViewBuilder var content: Content

    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 9) {
                HStack {
                    Text(title).font(.inter(18, .extraBold, relativeTo: .headline))
                    if beta { BetaPill() }
                }
                content
            }
        }.tint(.cyan)
    }
}

enum MarineFormat {
    static func time(_ date: Date, _ zone: TimeZone, day: Bool = true) -> String {
        var format = Date.FormatStyle(date: day ? .abbreviated : .omitted, time: .shortened)
        format.timeZone = zone
        return date.formatted(format)
    }

    static func age(_ date: Date, at now: Date) -> String {
        let format = RelativeDateTimeFormatter()
        format.unitsStyle = .short
        return format.localizedString(for: date, relativeTo: now)
    }

    static var missing: String { String(localized: "Unavailable") }
    static func wind(_ value: Double?, direction: Double? = nil, unit: WindUnit? = nil) -> String {
        guard let value, (0...1000).contains(value) else { return missing }
        let knots = Int((value / 1.852).rounded())
        let speed = unit.map { ValueText.wind(value, in: $0) } ?? String(localized: "\(knots) kt")
        guard let direction, (0...360).contains(direction), knots > 0 else { return speed }
        return String(localized: "\(ValueText.compass(direction)) \(speed)")
    }

    /// Model visibility arrives in metres; shown in km or mi, never as a tide-style height.
    static func visibility(_ metres: Double?, miles: Bool) -> String {
        guard let metres, (0...1_000_000).contains(metres) else { return missing }
        let n = (miles ? metres / 1609.344 : metres / 1000).formatted(.number.precision(.fractionLength(0...1)))
        return miles ? String(localized: "\(n) mi") : String(localized: "\(n) km")
    }

    static func height(_ metres: Double?, feet: Bool) -> String {
        guard let metres else { return missing }
        let n = (feet ? metres / 0.3048 : metres).formatted(.number.precision(.fractionLength(1)))
        return feet ? String(localized: "\(n) ft") : String(localized: "\(n) m")
    }
}

/// "Weather data by Open-Meteo.com", linked, beside every Open-Meteo value (its licence asks for a link
/// wherever its data is shown, and for a note of changes: we average two ECCC models).
struct MarineModelCredit: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Link(destination: AboutText.openMeteoURL) {
                Text(verbatim: "Weather data by Open-Meteo.com").font(.inter(12.5, .bold, relativeTo: .caption))
                    .foregroundStyle(.cyan).frame(minHeight: 44)
            }
            .accessibilityHint(Text("Opens in your browser"))
            Text("ECCC HRDPS and RDPS models, averaged by Weather Consensus").font(.footnote)
        }
    }
}

struct MarineConditions: View {
    let area: CoastalArea
    let doc: MarineForecast?
    let now: Date
    let cached: Bool
    @Environment(\.unitChoice) private var units
    @Environment(\.marineWindUnit) private var windUnit
    @State private var credits = false

    var body: some View {
        MarineWarning(area: area, bulletin: doc?.official, now: now, cached: cached)
        MarineCard(title: "Next hours", beta: true) {
            let rows = Array((doc?.hours(at: now) ?? []).prefix(6))
            Text("Atmospheric grid near Nanakwa Shoal. Shore terrain can affect the grid wind.")
            let hasVisibility = rows.contains { $0.visibility != nil }
            if rows.isEmpty { Text("Model hours unavailable or stale.") }
            else {
                ScrollView(.horizontal) {
                    HStack(alignment: .top, spacing: 14) {
                        ForEach(rows) { h in
                            VStack(alignment: .leading, spacing: 5) {
                                Text(verbatim: MarineFormat.time(h.time, area.zone, day: false)).bold()
                                Text(verbatim: MarineFormat.wind(h.wind, direction: h.direction, unit: windUnit))
                                Text("Gust \(MarineFormat.wind(h.gust, unit: windUnit))")
                                Text("Precip \(h.rain.map { ValueText.precipitation($0, in: units.rain) } ?? MarineFormat.missing)")
                                if hasVisibility {
                                    Text("Visibility \(MarineFormat.visibility(h.visibility, miles: units.rain == .inches))")
                                }
                            }.font(.inter(13, .medium, relativeTo: .footnote))
                        }
                    }
                }
            }
            if !rows.isEmpty && !hasVisibility { Text("Model visibility unavailable. See ECCC’s forecast below.").font(.footnote) }
            if let doc {
                Text("Updated \(MarineFormat.time(doc.published, area.zone))").font(.footnote)
            }
            ForEach(doc?.model.grids ?? [], id: \.id) { g in
                let label = g.id == "gem_hrdps_continental" ? "HRDPS" : "RDPS"
                let point = String(format: "%.3f, %.3f", g.lat, g.lon)
                Text("\(label) · \(point) · Run \(MarineFormat.time(g.run, area.zone))").font(.footnote)
            }
            MarineModelCredit()
        }

        MarineOutlook(hours: doc?.hours(at: now) ?? [], zone: area.zone)
        MarineCard(title: "Official channel forecast") {
            if let bulletin = doc?.official {
                ForEach(Array(bulletin.products.enumerated()), id: \.offset) { _, p in
                    if p.kind == "waveForecast" { Text("Waves").bold() }
                    Text(verbatim: p.location + " · " + MarineFormat.time(p.issued, area.zone)).font(.footnote).bold()
                    if p.issued.isRecent(at: now, hours: p.kind == "extendedForecast" ? 36 : 12) {
                        ForEach(Array(p.lines.enumerated()), id: \.offset) { _, line in Text(verbatim: line) }
                    } else { Text("Forecast stale. Check the official update.") }
                }
            } else { Text("Official forecast unavailable.") }
            Link("ECCC · Douglas Channel forecast", destination: area.forecastURL).foregroundStyle(.cyan).multilineTextAlignment(.leading)
        }
        MarineCard(title: "Nanakwa Shoal buoy") {
            if let o = doc?.buoy {
                Text("Observed \(MarineFormat.time(o.observed, area.zone)) · \(MarineFormat.age(o.observed, at: now))")
                if o.observed.isRecent(at: now, hours: 3) {
                    Text("Waves \(MarineFormat.height(o.waves, feet: units.rain == .inches))")
                    Text("Water temperature \(o.water.map { ValueText.temperature($0, in: units.temperature) } ?? MarineFormat.missing)")
                    Text("Wind \(MarineFormat.wind(o.windMS.map { $0 * 3.6 }, direction: o.direction, unit: windUnit)) · Gust \(MarineFormat.wind(o.gustMS.map { $0 * 3.6 }, unit: windUnit))")
                } else { Text("Buoy observation stale.") }
            } else { Text("Buoy observation unavailable.") }
            Link("ECCC buoy 46181 via NOAA NDBC", destination: MarineLinks.buoy).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            if doc?.official?.products.contains(where: { $0.kind == "waveForecast" && $0.issued.isRecent(at: now, hours: 12) }) != true {
                Text("Wave forecast unavailable for this channel.").font(.footnote)
            }
        }
        MarineCard(title: "Sources") {
            DisclosureGroup("Data and licences", isExpanded: $credits) {
                ForEach(doc?.credits ?? [], id: \.text) { c in
                    VStack(alignment: .leading) {
                        if MarineLinks.allowed(c.url) { Link(destination: c.url) { Text(verbatim: c.text) } }
                        if let licence = c.licence, MarineLinks.allowed(licence) { Link("Source terms", destination: licence).foregroundStyle(.cyan).multilineTextAlignment(.leading) }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 3)
                }
                Link("Data Source: Environment and Climate Change Canada", destination: MarineLinks.msc).foregroundStyle(.cyan).multilineTextAlignment(.leading)
                Link("Open-Meteo · CC BY 4.0", destination: MarineLinks.om).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            }
        }
    }
}

struct MarineWarning: View {
    let area: CoastalArea
    let bulletin: MarineForecast.Bulletin?
    let now: Date
    let cached: Bool

    /// As on Weather (#68): a complete, recent, verified check with nothing listed shows nothing.
    /// Warnings, and any check that is stale, incomplete, cached or missing, stay visible.
    static func isShown(_ bulletin: MarineForecast.Bulletin?, now: Date, cached: Bool) -> Bool {
        guard let bulletin, bulletin.warningsVerified(at: now, cached: cached) else { return true }
        return !bulletin.events.isEmpty
    }

    var body: some View {
        if Self.isShown(bulletin, now: now, cached: cached) { card }
    }

    private var card: some View {
        MarineCard(title: "ECCC marine warnings") {
            if let b = bulletin, b.warningsVerified(at: now, cached: cached) {
                ForEach(Array(b.events.enumerated()), id: \.offset) { _, e in
                    Text(verbatim: [e.location, e.name, e.status].joined(separator: " · ")).bold()
                }
            } else { Text("Current warning status unverified.") }
            if let b = bulletin { Text("Checked \(MarineFormat.time(b.checked, area.zone))").font(.footnote) }
            Link("Check official marine warnings", destination: area.warningsURL).foregroundStyle(.cyan).multilineTextAlignment(.leading)
        }
    }
}
#endif
