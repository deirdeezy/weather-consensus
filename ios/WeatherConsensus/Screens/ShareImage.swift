import CoreTransferable
import Foundation
import SwiftUI
import UniformTypeIdentifiers
#if canImport(UIKit)
import UIKit
#elseif canImport(AppKit)
import AppKit
#endif

#if canImport(UIKit)
typealias SharePlatformImage = UIImage
#elseif canImport(AppKit)
typealias SharePlatformImage = NSImage
#endif

/// Pure helpers for the 7-day share card: day selection, precipitation formatting, credit and issue time.
nonisolated enum ForecastShareText {
    /// Required CC BY 4.0 licence credit for Open-Meteo (CLAUDE.md).
    static let creditLine = String(localized: "Weather data by Open-Meteo.com",
                                   comment: "Share card footer: required CC BY 4.0 licence credit for Open-Meteo")

    static let subtitle = String(localized: "Next 7 days",
                                 comment: "Share card header: subtitle for the 7-day forecast image")

    static let shareLabel = String(localized: "Share forecast",
                                   comment: "14-day card header: VoiceOver label for the share button")

    /// Days 1 to 7 from the file, in lead-day order (fewer when the file has fewer).
    static func days(from forecast: PlaceForecast) -> [PlaceForecast.Day] {
        Array(forecast.days
            .filter { (1...7).contains($0.day) }
            .sorted { $0.day < $1.day }
            .prefix(7))
    }

    /// Rain or snow amount when 1 mm or more, otherwise "Dry" with no drop icon. Unknown stays a dash.
    static func precipitation(_ day: PlaceForecast.Day, unit: RainUnit = .millimetres) -> DayRowText.Amount {
        guard let mm = day.precipMM else {
            return DayRowText.Amount(kind: .unknown, text: ValueText.missing)
        }
        if mm < 1 {
            return DayRowText.Amount(kind: .dry,
                                     text: String(localized: "Dry",
                                                  comment: "Day row: the forecast precipitation is exactly zero"))
        }
        return DayRowText.amount(day, unit: unit)
    }

    /// Certainty % for a day on the share card: only when the place has a station and the day is scored.
    static func certainty(for day: PlaceForecast.Day, place: PlaceForecast.Place) -> Int? {
        guard !place.consensusOnly, day.highScored else { return nil }
        return day.certainty
    }

    /// "Issued 10 Dec, 3:17 PM" in the place's local time zone.
    static func issuedLine(_ issuedAt: Date, timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> String {
        let date = issuedAt.formatted(Date.FormatStyle(timeZone: timeZone).locale(locale).day().month(.abbreviated))
        let time = issuedAt.formatted(Date.FormatStyle(timeZone: timeZone).locale(locale).hour().minute())
        return String(localized: "Issued \(date), \(time)",
                      comment: "Share card footer: when the forecast was issued, in the place's local time. Values: day and month, time")
    }

    /// "<Place> forecast", used as the ShareLink preview title.
    static func previewTitle(for placeName: String) -> String {
        String(localized: "\(placeName) forecast",
               comment: "Share sheet preview title. Value: place name")
    }
}

/// Fixed-width 390 pt share card for the next 7 days: cedar green card on the app's sky gradient, Inter.
/// Contains no personal data, coordinates or device details.
struct ForecastShareCard: View {
    static let width: CGFloat = 390

    let forecast: PlaceForecast
    var units: UnitChoice = .metric
    var now: Date? = nil
    var livingSky: Bool = true

    private var clock: Date { now ?? forecast.issuedAt }
    private var days: [PlaceForecast.Day] { ForecastShareText.days(from: forecast) }
    private var skyStyle: SkyStyle { SkyStyle.current(for: forecast, now: clock, living: livingSky) }
    private var hasAnyCertainty: Bool {
        days.contains { ForecastShareText.certainty(for: $0, place: forecast.place) != nil }
    }

    var body: some View {
        let cardFill = CardFill.on(skyStyle)
        VStack(alignment: .leading, spacing: 0) {
            header
            ForEach(days) { day in
                row(day)
            }
            footer
        }
        .padding(16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .foregroundStyle(.white)
        .background(CardFillShape(cornerRadius: 24))
        .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).strokeBorder(Color.white.opacity(0.14)))
        .shadow(color: Color(Palette.ink).opacity(0.22), radius: 12, y: 10)
        .environment(\.cardFill, cardFill)
        .padding(16)
        .frame(width: Self.width)
        .background { SkyView(style: skyStyle, staticSky: true) }
        .clipped()
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(verbatim: forecast.place.name)
                .font(.inter(22, .extraBold))
                .foregroundStyle(.white)
                .lineLimit(2)
            Text(verbatim: ForecastShareText.subtitle)
                .font(.inter(13, .semibold))
                .foregroundStyle(Color(Palette.textSecondary))
        }
        .padding(.bottom, 12)
    }

    private func row(_ day: PlaceForecast.Day) -> some View {
        let hours = DayRowText.hours(for: day.date, in: forecast.hourlyStrip, timeZone: forecast.place.timeZone)
        let detail = DayRowText.iconDetail(hours)
        let certainty = ForecastShareText.certainty(for: day, place: forecast.place)
        return HStack(spacing: 8) {
            VStack(alignment: .leading, spacing: 0) {
                Text(verbatim: ValueText.weekday(day.date))
                    .font(.inter(14.5, .bold))
                    .foregroundStyle(.white)
                Text(verbatim: ValueText.dayMonth(day.date))
                    .font(.inter(11.5, .regular))
                    .foregroundStyle(Color(Palette.textSecondary))
            }
            .lineLimit(1)
            .frame(width: 48, alignment: .leading)

            ConditionIcon(condition: day.condition, size: 28, cloudPct: detail.cloud, rate: detail.rate,
                          sunnyBreaks: day.hasSunnyBreaks)

            precipitation(day)
                .frame(maxWidth: .infinity, alignment: .leading)

            VStack(alignment: .trailing, spacing: 1) {
                Text(verbatim: ValueText.shortTemperature(day.high, in: units.temperature))
                    .foregroundStyle(.white)
                Text(verbatim: ValueText.shortTemperature(day.low, in: units.temperature))
                    .foregroundStyle(Color(Palette.textSecondary))
            }
            .font(.inter(14, .extraBold))
            .monospacedDigit()
            .frame(minWidth: 34, alignment: .trailing)

            if hasAnyCertainty {
                certaintyBadge(certainty, tier: day.certaintyTier)
            }
        }
        .padding(.vertical, 8)
        .overlay(alignment: .top) {
            Rectangle().fill(Color.white.opacity(0.1)).frame(height: 1)
        }
    }

    private func precipitation(_ day: PlaceForecast.Day) -> some View {
        let amount = ForecastShareText.precipitation(day, unit: units.rain)
        let font = Font.inter(12, .bold)
        return HStack(spacing: 3) {
            if amount.kind == .rain || amount.kind == .mixed {
                Image(systemName: "drop.fill")
                    .font(.system(size: 9))
                    .foregroundStyle(Color(Palette.rain))
            }
            if let snow = amount.snowText {
                Text(verbatim: amount.text)
                    .font(font)
                    .foregroundStyle(.white)
                Image(systemName: "snowflake")
                    .font(.system(size: 9, weight: .bold))
                    .foregroundStyle(.white)
                    .padding(.leading, 3)
                Text(verbatim: snow)
                    .font(font)
                    .foregroundStyle(.white)
            } else {
                if amount.kind == .snow || amount.kind == .mixed {
                    Image(systemName: "snowflake")
                        .font(.system(size: 9, weight: .bold))
                        .foregroundStyle(.white)
                }
                Text(verbatim: amount.text)
                    .font(font)
                    .foregroundStyle(amount.kind == .snow ? Color.white
                                     : amount.kind == .dry || amount.kind == .unknown ? Color(Palette.textBody)
                                     : Color(Palette.rain))
            }
        }
        .lineLimit(1)
        .monospacedDigit()
    }

    private func certaintyBadge(_ certainty: Int?, tier: CertaintyTier?) -> some View {
        Group {
            if let certainty {
                ZStack {
                    Circle().fill(Color(Palette.cardInner))
                    CertaintyRing(certainty: certainty, tier: tier, lineWidth: 3)
                        .padding(1.5)
                    Text(verbatim: ValueText.percent(certainty))
                        .font(.inter(11, .extraBold))
                        .foregroundStyle(.white)
                        .monospacedDigit()
                        .tracking(-0.3)
                        .lineLimit(1)
                        .minimumScaleFactor(0.7)
                        .padding(.horizontal, 5)
                }
            } else {
                Color.clear
            }
        }
        .frame(width: 38, height: 38)
    }

    private var footer: some View {
        VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 6) {
                ThreeCircles()
                    .frame(width: 16, height: 13)
                Text("Weather Consensus")
                    .font(.inter(12.5, .extraBold))
                    .foregroundStyle(.white)
                Spacer(minLength: 8)
                Text(verbatim: ForecastShareText.issuedLine(forecast.issuedAt, timeZone: forecast.place.timeZone))
                    .font(.inter(11, .semibold))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .lineLimit(1)
                    .minimumScaleFactor(0.85)
            }
            Text(verbatim: ForecastShareText.creditLine)
                .font(.inter(11, .regular))
                .foregroundStyle(Color(Palette.textSecondary))
        }
        .padding(.top, 10)
        .overlay(alignment: .top) {
            Rectangle().fill(Color.white.opacity(0.12)).frame(height: 1)
        }
    }
}

/// Renders `ForecastShareCard` at scale 3 into a platform image and PNG bytes.
@MainActor
enum ForecastShareRenderer {
    static let scale: CGFloat = 3

    static func render(forecast: PlaceForecast, units: UnitChoice = .metric,
                       now: Date? = nil, livingSky: Bool = true) -> SharePlatformImage? {
        let view = ForecastShareCard(forecast: forecast, units: units, now: now, livingSky: livingSky)
            .environment(\.unitChoice, units)
            .environment(\.dynamicTypeSize, .large)
            .environment(\.colorScheme, .dark)
        let renderer = ImageRenderer(content: view)
        renderer.scale = scale
        #if canImport(UIKit)
        return renderer.uiImage
        #elseif canImport(AppKit)
        return renderer.nsImage
        #endif
    }

    static func pngData(for image: SharePlatformImage) -> Data? {
        #if canImport(UIKit)
        return image.pngData()
        #elseif canImport(AppKit)
        guard let tiff = image.tiffRepresentation,
              let rep = NSBitmapImageRep(data: tiff) else { return nil }
        return rep.representation(using: .png, properties: [:])
        #endif
    }

    static func renderPNG(forecast: PlaceForecast, units: UnitChoice = .metric,
                          now: Date? = nil, livingSky: Bool = true) -> Data? {
        guard let image = render(forecast: forecast, units: units, now: now, livingSky: livingSky) else { return nil }
        return pngData(for: image)
    }
}

nonisolated enum ForecastShareError: Error, Sendable {
    case renderFailed
}

/// Lazy Transferable image for `ShareLink`: renders the PNG only when the user shares.
nonisolated struct ForecastShareImage: Transferable, Sendable {
    let forecast: PlaceForecast
    let units: UnitChoice
    let now: Date?
    let livingSky: Bool

    var previewTitle: String {
        ForecastShareText.previewTitle(for: forecast.place.name)
    }

    static var transferRepresentation: some TransferRepresentation {
        DataRepresentation(exportedContentType: .png) { item in
            guard let data = await MainActor.run(body: {
                ForecastShareRenderer.renderPNG(forecast: item.forecast, units: item.units,
                                                now: item.now, livingSky: item.livingSky)
            }) else {
                throw ForecastShareError.renderFailed
            }
            return data
        }
    }
}

#if DEBUG
// Sample preview using the saved Kitimat beta fixture from PreviewContent.
#Preview("Sample share card (Kitimat, metric)") {
    ForecastShareCard(forecast: ForecastScreenModel.previewFixture(beta: true).forecast!,
                      units: .metric,
                      now: PreviewClock.betaMidday)
}

#Preview("Sample share card (Kitimat, imperial)") {
    ForecastShareCard(forecast: ForecastScreenModel.previewFixture(beta: true).forecast!,
                      units: UnitChoice(temperature: .fahrenheit, rain: .inches,
                                        wind: .milesPerHour, pressure: .inchesOfMercury),
                      now: PreviewClock.betaMidday)
}
#endif
