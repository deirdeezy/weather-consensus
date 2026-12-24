import SwiftUI

/// Behind the Marine tab's info button: the wind levels and where they come from, the model details that used to
/// crowd the main view (grid points, model runs, HRDPS and RDPS), the file's clocks and every source and licence.
struct MarineDetailsSheet: View {
    let area: CoastalArea
    let doc: MarineForecast?
    let now: Date
    @Environment(\.forecastSky) private var sky
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    levels
                    model
                    sources
                    Text("Trip planning only. Not for navigation: use official charts, forecasts and warnings.")
                        .font(.inter(13, .semibold, relativeTo: .footnote))
                        .foregroundStyle(Color.white)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .padding(16)
                .frame(maxWidth: 640)
                .frame(maxWidth: .infinity)
            }
            .background { SheetSky(style: sky) }
            .forecastSurface(sky.theme, sky: sky)
            .navigationTitle(Text("Marine details"))
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }.tint(.white)
                }
            }
        }
        .environment(\.colorScheme, .dark)
        .environment(\.timeZone, area.zone)
        #if os(macOS)
        .frame(minWidth: 520, minHeight: 560)
        #endif
    }

    private var levels: some View {
        MarineCard(title: "Wind levels", icon: "wind") {
            VStack(spacing: 8) {
                ForEach(MarineStrength.allCases, id: \.self) { s in
                    HStack {
                        StrengthPill(strength: s)
                        Spacer(minLength: 8)
                        Text(verbatim: s.range).font(.inter(14, .bold, relativeTo: .body))
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            Text("ECCC sets these levels by the mean wind, not gusts. It sets no knot boundary between light and moderate winds, so everything under 20 kt is one band here. When gusts reach 20 kt or more and a higher level than the wind, a gust pill such as Gale-force gusts appears beside the wind level. A level is a word for the wind, not advice to go out.")
                .font(.inter(13, .regular, relativeTo: .footnote))
                .foregroundStyle(Color.white)
                .fixedSize(horizontal: false, vertical: true)
            MarineSourceLine(title: "ECCC · Guide to marine weather forecasts", url: MarineStrength.guide,
                             note: String(localized: "Marine Alerting Program"))
        }
    }

    private var windFixNote: String {
        if doc?.model.wind_fix?.adjusted == true {
            String(localized: "Model winds are adjusted to what buoy 46181 at Nanakwa Shoal has measured, because the raw HRDPS and RDPS winds read low in this channel, most of all in strong wind.")
        } else {
            String(localized: "Model winds are not adjusted in this file and may read low in strong wind.")
        }
    }

    private var model: some View {
        MarineCard(title: "Model details", icon: "cpu") {
            Text("Next hours, Next days and the trip planner average two ECCC models, served by Open-Meteo, hour by hour at the grid point nearest the \(area.buoyName) buoy. Shore terrain can change the real wind.")
                .font(.inter(13.5, .regular, relativeTo: .subheadline))
                .foregroundStyle(Color.white)
                .fixedSize(horizontal: false, vertical: true)
            Text(verbatim: windFixNote)
                .font(.inter(13.5, .regular, relativeTo: .subheadline))
                .foregroundStyle(Color.white)
                .fixedSize(horizontal: false, vertical: true)
            ForEach(doc?.model.grids ?? [], id: \.id) { g in
                VStack(alignment: .leading, spacing: 2) {
                    Text(verbatim: Self.modelName(g.id)).font(.inter(14.5, .extraBold, relativeTo: .body))
                    Text("Grid point \(String(format: "%.3f, %.3f", g.lat, g.lon))")
                    Text("Model run \(MarineFormat.time(g.run, area.zone))")
                }
                .font(.inter(13, .medium, relativeTo: .footnote))
                .foregroundStyle(Color.white)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(10)
                .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(CardFill.tileColor))
            }
            if let doc {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Marine forecast updated \(MarineFormat.time(doc.published, area.zone))")
                    if let b = doc.official {
                        Text("ECCC page updated \(MarineFormat.time(b.updated, area.zone)), checked \(MarineFormat.time(b.checked, area.zone))")
                    }
                    Text("Model hours are hidden when the file is over 6 hours old or a model run is over 18 hours old. Buoy values are hidden after 3 hours.")
                }
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(CedarSkyTheme.secondary)
                .fixedSize(horizontal: false, vertical: true)
            } else {
                Text("No marine file yet.").foregroundStyle(CedarSkyTheme.secondary)
            }
            MarineModelCredit()
        }
    }

    private var sources: some View {
        MarineCard(title: "Sources and licences", icon: "doc.text") {
            ForEach(doc?.credits ?? [], id: \.text) { c in
                VStack(alignment: .leading, spacing: 0) {
                    if MarineLinks.allowed(c.url) {
                        MarineSourceLine(title: c.text, url: c.url)
                    } else {
                        Text(verbatim: c.text).font(.inter(12.5, .regular, relativeTo: .caption))
                    }
                    if let licence = c.licence, MarineLinks.allowed(licence) {
                        MarineSourceLine(title: String(localized: "Source terms"), url: licence)
                    }
                }
            }
            MarineSourceLine(title: "Data Source: Environment and Climate Change Canada", url: MarineLinks.msc)
            MarineSourceLine(title: "Open-Meteo · CC BY 4.0", url: MarineLinks.om)
        }
    }

    static func modelName(_ id: String) -> String {
        switch id {
        case "gem_hrdps_continental": String(localized: "ECCC HRDPS (high resolution)")
        case "gem_regional": String(localized: "ECCC RDPS (regional)")
        default: id
        }
    }
}
