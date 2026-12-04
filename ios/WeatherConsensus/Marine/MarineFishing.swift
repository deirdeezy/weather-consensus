import SwiftUI

nonisolated enum MarineLinks {
    static let buoy = URL(string: "https://www.ndbc.noaa.gov/station_page.php?station=46181")!
    static let msc = URL(string: "https://eccc-msc.github.io/open-data/licence/readme_en/")!
    static let om = URL(string: "https://creativecommons.org/licenses/by/4.0/")!
    static let rules = URL(string: "https://www.pac.dfo-mpo.gc.ca/fm-gp/rec/tidal-maree/a-s6-eng.html")!
    static let notices = URL(string: "https://www-ops2.pac.dfo-mpo.gc.ca/fns-sap/index-eng.cfm")!
    static let study = URL(string: "https://doi.org/10.1186/s40462-017-0094-0")!
    static let troll = URL(string: "https://www.fisheries.noaa.gov/marine-mammal-protection/ca-or-wa-salmon-troll-fishery-mmpa-list-fisheries")!
    static func allowed(_ url: URL) -> Bool {
        let sources = ["weather.gc.ca", "www.ndbc.noaa.gov", "open-meteo.com", "eccc-msc.github.io",
                       "tides.gc.ca", "www.tides.gc.ca", "creativecommons.org", "www.pac.dfo-mpo.gc.ca",
                       "www-ops2.pac.dfo-mpo.gc.ca", "doi.org", "www.fisheries.noaa.gov",
                       "gml.noaa.gov", "science.nasa.gov", "open.canada.ca", "www.canada.ca"]
        return url.scheme == "https" && (url.port == nil || url.port == 443) && url.user == nil &&
            url.password == nil && sources.contains(url.host ?? "")
    }
}

/// Fishing as tiles: daylight and the moon on the trip day, water temperature, the DFO subarea, what to try,
/// and the DFO rules and notices as links.
struct MarineFishingCard: View {
    let area: CoastalArea
    let buoy: MarineForecast.Buoy?
    /// The trip's launch day.
    let day: Date
    let now: Date
    @State private var chinook = true
    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        MarineCard(title: "Fishing", icon: "fish", beta: true) {
            Text("For \(MarineFormat.dayName(day, now: now, area.zone)), the launch day")
                .font(.inter(12.5, .semibold, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
            tiles
            species
            VStack(spacing: 8) {
                linkRow("DFO · Area 6 rules and subarea map", icon: "list.bullet.rectangle", url: MarineLinks.rules)
                linkRow("DFO · Fishery notices", icon: "bell", url: MarineLinks.notices)
            }
            Text("Check the rules for each spot and any in-season notice before you fish.")
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder private var tiles: some View {
        let sun = SolarTimes(date: day, latitude: area.daylightLatitude, longitude: area.daylightLongitude, timeZone: area.zone)
        let moon = MoonPhase(date: day)
        let daylight: MarineTile = {
            if case let .normal(rise, set) = sun.kind {
                return MarineTile(title: String(localized: "Sunrise"), icon: "sunrise",
                                  value: MarineFormat.time(rise, area.zone, day: false),
                                  notes: [String(localized: "Sunset \(MarineFormat.time(set, area.zone, day: false))"),
                                          String(localized: "At \(area.daylightName)")])
            }
            return MarineTile(title: String(localized: "Daylight"), icon: "sunrise", value: MarineFormat.missing)
        }()
        let moonTile = MarineTile(title: String(localized: "Moon"), icon: moon.symbol, value: moon.name, notes: [moon.litText])
        let fresh = buoy.map { $0.water != nil && $0.observed.isRecent(at: now, hours: MarineNowCard.freshHours) } ?? false
        let water = MarineTile(title: String(localized: "Water"), icon: "thermometer.medium",
                               value: fresh ? ValueText.temperature(buoy?.water, in: units.temperature) : String(localized: "Not recent"),
                               notes: [fresh ? String(localized: "\(area.buoyName) buoy") : String(localized: "No reading in 3 hours")])
        let subarea = MarineTile(title: String(localized: "DFO subarea"), icon: "map", value: area.fishingSubarea,
                                 notes: [String(localized: "Kitimat Arm and MK Bay")])
        if typeSize.isAccessibilitySize {
            VStack(spacing: 8) { daylight; moonTile; water; subarea }
        } else {
            Grid(horizontalSpacing: 8, verticalSpacing: 8) {
                GridRow { daylight; moonTile }
                GridRow { water; subarea }
            }
            .fixedSize(horizontal: false, vertical: true)
        }
    }

    private var species: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("What to try").font(.inter(15, .extraBold, relativeTo: .subheadline))
            Picker("Species", selection: $chinook) {
                Text("Chinook").tag(true)
                Text("Coho").tag(false)
            }
            .pickerStyle(.segmented)
            .environment(\.colorScheme, .dark)
            let depthLayout = typeSize.isAccessibilitySize
                ? AnyLayout(VStackLayout(alignment: .leading, spacing: 8))
                : AnyLayout(HStackLayout(alignment: .top, spacing: 12))
            depthLayout {
                VStack(alignment: .leading, spacing: 2) {
                    Text(verbatim: chinook ? "142 ft" : "31 ft").font(.inter(24, .extraBold, relativeTo: .title2))
                    Text(verbatim: chinook ? "43.4 m" : "9.4 m").font(.inter(12.5, .semibold, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                }
                .frame(minWidth: 74, alignment: .leading)
                VStack(alignment: .leading, spacing: 4) {
                    Text(chinook ? "Average depth of tagged Chinook in Pacific studies."
                                 : "Average depth of tagged coho in Pacific studies.")
                        .font(.inter(13.5, .semibold, relativeTo: .subheadline))
                    Text(chinook ? "Look for bait schools in deeper open water. Vary the depth as you troll."
                                 : "Look for bait schools in the upper water column. Try trolling a lure through feeding fish.")
                        .font(.inter(13.5, .regular, relativeTo: .subheadline))
                        .foregroundStyle(Color(Palette.textBody))
                }
                .fixedSize(horizontal: false, vertical: true)
            }
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Color(Palette.heroPanel)))
            Text("Adult fish in summer and autumn research across Pacific waters. Local depth and timing vary.")
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
            MarineSourceLine(title: "Movement Ecology", url: MarineLinks.study, note: String(localized: "Pacific salmon depth study"))
            MarineSourceLine(title: "NOAA Fisheries", url: MarineLinks.troll, note: String(localized: "Pacific salmon trolling"))
        }
    }

    private func linkRow(_ title: LocalizedStringKey, icon: String, url: URL) -> some View {
        Link(destination: url) {
            HStack(spacing: 10) {
                Image(systemName: icon).font(.system(size: 15, weight: .semibold)).frame(width: 22)
                Text(title).font(.inter(14.5, .bold, relativeTo: .body)).multilineTextAlignment(.leading)
                Spacer(minLength: 0)
                Image(systemName: "arrow.up.right").font(.system(size: 12, weight: .bold))
            }
            .foregroundStyle(Color(Palette.link))
            .padding(.horizontal, 12)
            .frame(maxWidth: .infinity, minHeight: 48, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Color(Palette.heroPanel)))
        }
        .accessibilityHint(Text("Opens in your browser"))
    }
}
