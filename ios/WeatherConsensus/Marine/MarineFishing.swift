#if os(iOS)
import SwiftUI

nonisolated enum MarineLinks {
    static let buoy = URL(string: "https://www.ndbc.noaa.gov/station_page.php?station=46181")!
    static let msc = URL(string: "https://eccc-msc.github.io/open-data/licence/readme_en/")!
    static let om = URL(string: "https://creativecommons.org/licenses/by/4.0/")!
    static let rules = URL(string: "https://www.pac.dfo-mpo.gc.ca/fm-gp/rec/tidal-maree/a-s6-eng.html")!
    static let notices = URL(string: "https://www-ops2.pac.dfo-mpo.gc.ca/fns-sap/index-eng.cfm")!
    static let study = URL(string: "https://doi.org/10.1186/s40462-017-0094-0")!
    static let troll = URL(string: "https://www.fisheries.noaa.gov/marine-mammal-protection/ca-or-wa-salmon-troll-fishery-mmpa-list-fisheries")!
    static let local = URL(string: "https://kitimatlodge.com/index.php/tours")!
    static func allowed(_ url: URL) -> Bool {
        let sources = ["weather.gc.ca", "www.ndbc.noaa.gov", "open-meteo.com", "eccc-msc.github.io",
                       "tides.gc.ca", "www.tides.gc.ca", "creativecommons.org", "www.pac.dfo-mpo.gc.ca",
                       "www-ops2.pac.dfo-mpo.gc.ca", "doi.org", "www.fisheries.noaa.gov", "kitimatlodge.com",
                       "gml.noaa.gov", "science.nasa.gov", "open.canada.ca"]
        return url.scheme == "https" && (url.port == nil || url.port == 443) && url.user == nil &&
            url.password == nil && sources.contains(url.host ?? "")
    }
}

struct MarineFishing: View {
    let area: CoastalArea
    @Environment(\.marineWindUnit) private var windUnit
    let doc: MarineForecast?
    let launch: Date
    let now: Date
    @State private var chinook = true
    @Environment(\.unitChoice) private var units

    var body: some View {
        MarineCard(title: "What to try", beta: true) {
            Picker("Species", selection: $chinook) {
                Text("Chinook").tag(true)
                Text("Coho").tag(false)
            }.pickerStyle(.segmented)
            if chinook {
                Text("Look for bait schools in deeper open water. Vary the depth as you troll.")
                Text("Tagged Chinook averaged 142 ft (43.4 m) in Pacific studies.")
            } else {
                Text("Look for bait schools in the upper water column. Try trolling a lure through feeding fish.")
                Text("Tagged coho averaged 31 ft (9.4 m) in Pacific studies.")
            }
            Text("Summer and autumn research on adult fish across Pacific waters. These depths describe fish habitat. Local depth and timing vary.").font(.footnote)
            Link("Pacific salmon depth study · Movement Ecology", destination: MarineLinks.study).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            Link("Pacific salmon trolling · NOAA Fisheries", destination: MarineLinks.troll).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            Link("Local saltwater season guide · Kitimat Lodge", destination: MarineLinks.local).foregroundStyle(.cyan).multilineTextAlignment(.leading)
        }
        MarineCard(title: "Conditions at launch", beta: true) {
            Text(verbatim: MarineFormat.time(launch, area.zone)).bold()
            let h = doc?.hour(for: launch, now: now)
            Text("Grid wind \(MarineFormat.wind(h?.wind, direction: h?.direction, unit: windUnit)) · Gust \(MarineFormat.wind(h?.gust, unit: windUnit))")
            switch SolarTimes(date: launch, latitude: 53.9806, longitude: -128.652, timeZone: area.zone).kind {
            case let .normal(rise, set):
                Text("Daylight \(MarineFormat.time(rise, area.zone, day: false)) to \(MarineFormat.time(set, area.zone, day: false)) · MK Bay")
            default: Text("Daylight unavailable.")
            }
            let moon = MoonPhase(date: launch)
            Label { Text(verbatim: moon.name) } icon: { Image(systemName: moon.symbol) }
            Text("Moon phase is trip context. Tide movement at launch is available on the CHS station page.").font(.footnote)
            Link("Check the tide at CHS", destination: area.tideURL).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            MarineModelCredit()
        }
        MarineCard(title: "Measured water temperature") {
            if let o = doc?.buoy, let t = o.water, o.observed.isRecent(at: now, hours: 3) {
                Text(verbatim: ValueText.temperature(t, in: units.temperature)).font(.title2.bold())
                Text("Observed \(MarineFormat.time(o.observed, area.zone)) · \(MarineFormat.age(o.observed, at: now))")
            } else {
                Text("No recent water temperature.")
                if let o = doc?.buoy { Text("Last observation \(MarineFormat.time(o.observed, area.zone))") }
            }
            Link("Nanakwa Shoal · ECCC buoy 46181 via NOAA NDBC", destination: MarineLinks.buoy).foregroundStyle(.cyan).multilineTextAlignment(.leading)
        }
        MarineCard(title: "Before you fish") {
            Text("Kitimat Arm and MK Bay are in subarea 6-1. Check the map for each fishing spot and any in-season notices.")
            Link("DFO · Area 6 rules and subarea map", destination: MarineLinks.rules).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            Link("DFO · Fishery Notices", destination: MarineLinks.notices).foregroundStyle(.cyan).multilineTextAlignment(.leading)
        }
    }
}
#endif
