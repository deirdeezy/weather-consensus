import SwiftUI

/// An Environment Canada fog advisory for the place, shown only while it is in effect (owner proposal 7,
/// 29 Nov 2026). The description is ECCC's own, unaltered (the licence asks that alerts are not changed), and the
/// full text is on ECCC's page, one tap away. Not ours: credited, no accuracy claim.
struct FogAlertCard: View {
    let fog: FogForecast
    let now: Date
    let timeZone: TimeZone

    var body: some View {
        let alerts = fog.activeAlerts(now: now)
        if !alerts.isEmpty {
            Card(padding: EdgeInsets(top: 12, leading: 14, bottom: 12, trailing: 14)) {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(alerts) { alert in row(alert) }
                    Text(verbatim: fog.credit)
                        .font(.inter(11.5, .regular, relativeTo: .caption2))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }

    private func row(_ alert: FogForecast.Alert) -> some View {
        HStack(alignment: .top, spacing: 10) {
            RoundedRectangle(cornerRadius: 2).fill(Self.colour(alert.colour)).frame(width: 4)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 4) {
                Label {
                    Text(verbatim: alert.description ?? "")
                        .font(.inter(15, .extraBold, relativeTo: .headline))
                        .fixedSize(horizontal: false, vertical: true)
                } icon: {
                    Image(systemName: "cloud.fog.fill").foregroundStyle(Self.colour(alert.colour))
                }
                if let expires = alert.expiresAt {
                    Text(verbatim: FogText.until(expires, timeZone: timeZone))
                        .font(.inter(12.5, .semibold, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textBody))
                }
                if let link = EcccLink.page(alert.url) {
                    Link(destination: link) {
                        Text("Read the alert on weather.gc.ca", comment: "Fog advisory: opens Environment Canada's page for the alert")
                            .font(.inter(13, .bold, relativeTo: .footnote))
                            .foregroundStyle(Color(Palette.link))
                            .frame(minHeight: 44, alignment: .leading)
                    }
                }
            }
        }
        .fixedSize(horizontal: false, vertical: true)
        .accessibilityElement(children: .contain)
    }

    /// ECCC's alert colour level, as a stripe.
    static func colour(_ level: String?) -> Color {
        switch level?.lowercased() {
        case "yellow": Color(RGB(0xF5C542))
        case "orange": Color(RGB(0xF08A3C))
        case "red": Color(RGB(0xE5484D))
        default: Color(Palette.textSecondary)
        }
    }
}

/// Popover for the Now card's "Possible fog" chip (owner, 13 Dec 2026): shows the station reading section
/// (when rule D2 fired), Environment Canada's forecast sentences (when present), or both, station first.
struct FogNowPopover: View {
    let fogHint: StationObservation.FogHint?
    let mentions: [FogForecast.Mention]
    let fog: FogForecast?
    let timeZone: TimeZone
    let units: UnitChoice

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(verbatim: FogText.possibleFog)
                .font(.inter(17, .extraBold, relativeTo: .headline))
                .accessibilityAddTraits(.isHeader)
            if let fogHint {
                Text(verbatim: FogText.stationReadingHeading)
                    .font(.inter(13, .bold, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .accessibilityAddTraits(.isHeader)
                Text(verbatim: FogText.stationReading(fogHint, units: units))
                    .font(.inter(15, .semibold, relativeTo: .body))
                    .fixedSize(horizontal: false, vertical: true)
                Text(verbatim: FogText.stationHintExplainer)
                    .font(.inter(12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !mentions.isEmpty, let fog {
                if fogHint != nil {
                    Divider().overlay(Color.white.opacity(0.14))
                }
                ForEach(mentions) { m in
                    Text(verbatim: FogText.sentence(m))
                        .font(.inter(15, .semibold, relativeTo: .body))
                        .fixedSize(horizontal: false, vertical: true)
                }
                VStack(alignment: .leading, spacing: 1) {
                    Text(verbatim: FogText.issued(fog, timeZone: timeZone))
                    Text(verbatim: fog.credit)
                }
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
            }
        }
        .foregroundStyle(.white)
        .padding(16)
        .frame(idealWidth: 300, maxWidth: 340, alignment: .leading)
        .presentationBackground(Color(Palette.card))
        .presentationCompactAdaptation(.popover)
    }
}

#if DEBUG
/// SAMPLE for previews only: a real file published 29 Nov 2026 16:16 UTC from the `data` branch, with its real
/// `fog` block (Kitimat: no fog named) replaced by one built from real ECCC text for other places that day:
/// Burns Lake BC's fog patches and Sault Ste. Marie ON's fog advisory, relabelled as Kitimat. Not Kitimat's
/// forecast. File: `PreviewContent/preview-sample-fog-kitimat-2026-11-29T1616Z.json`.
enum FogPreview {
    static func model(sampleFog: Bool) -> ForecastScreenModel {
        ForecastScreenModel.previewFile(sampleFog ? "preview-sample-fog-kitimat-2026-11-29T1616Z"
                                                  : "preview-normals-kitimat-2026-11-29T1616Z")
    }
    /// 29 Nov 2026 16:30 UTC, 9:30 AM in Kitimat.
    static let clock = ISO8601DateFormatter().date(from: "2026-11-29T16:30:00Z")!
}

#Preview("SAMPLE fog: Weather tab") {
    WeatherScreen(model: FogPreview.model(sampleFog: true))
        .environment(\.nowOverride, FogPreview.clock)
}

#Preview("SAMPLE fog: day opened") {
    let model = FogPreview.model(sampleFog: true)
    let forecast = model.forecast!
    ScrollView {
        VStack(spacing: 14) {
            Text(verbatim: "SAMPLE: fog text from other places' ECCC forecasts, shown as Kitimat")
                .font(.caption.bold()).foregroundStyle(.yellow)
            FogAlertCard(fog: forecast.fog!, now: FogPreview.clock, timeZone: TimeZone(identifier: "America/Vancouver")!)
            NextDayCard(forecast: forecast, now: FogPreview.clock)
            ForecastCard(forecast: forecast, expandedDay: .constant(1), now: FogPreview.clock)
        }
        .padding(16)
    }
    .background { SkyView(style: SkyStyle(time: .day, weather: .cloudy)) }
}

#Preview("Normals: day opened (real file)") {
    let model = FogPreview.model(sampleFog: false)
    ScrollView {
        ForecastCard(forecast: model.forecast!, expandedDay: .constant(2), now: FogPreview.clock)
            .padding(16)
    }
    .background { SkyView(style: SkyStyle(time: .day, weather: .cloudy)) }
}

#Preview("Normals and fog, imperial, largest text") {
    let model = FogPreview.model(sampleFog: true)
    ScrollView {
        ForecastCard(forecast: model.forecast!, expandedDay: .constant(1), now: FogPreview.clock)
            .padding(16)
    }
    .background { SkyView(style: SkyStyle(time: .day, weather: .cloudy)) }
    .environment(\.unitChoice, UnitChoice(temperature: .fahrenheit, rain: .inches))
    .dynamicTypeSize(.accessibility2)
}
#endif
