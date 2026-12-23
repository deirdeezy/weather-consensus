#if os(iOS)
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Render tests for `ReadingsPanel` at iPhone width 393 (361 pt column with 16 pt horizontal padding).
/// Export PNG attachments with `xcresulttool export attachments` to inspect visually.
final class ReadingsRenderTests: XCTestCase {
    private static let kitimat = PlaceForecast.Place(
        id: "kitimat", name: "Kitimat", lat: 54.0536, lon: -128.6336,
        elevationM: 98, timezone: "America/Vancouver", truthStation: nil, consensusOnly: false
    )

    private static func date(_ iso: String) -> Date {
        ISO8601DateFormatter().date(from: iso)!
    }

    @MainActor func testReadingsPanelIPhoneScenarios() throws {
        // (a) Wind missing at night -> falls back to forecast hour ("Forecast, NE"), hollow sun after sunset.
        let nightDate = Self.date("2026-12-22T04:00:00Z") // Dec 21 8:00 PM PST
        let obsA = StationObservation(
            observedAt: nightDate.addingTimeInterval(-15 * 60),
            temp: 1.2, dewPoint: -4.0, humidity: 96,
            windKMH: nil, windDirDeg: nil, gustKMH: nil,
            pressureKPA: 101.3, pressureTendency: "falling",
            precip1hMM: 0.8, precipSoFarMM: 4.8,
            soFarSince: Self.date("2026-12-21T06:00:00Z")
        )
        let hourA = ForecastHour(
            time: nightDate, hours: 1, condition: .rain, temp: 1.0, feelsLike: 1.0,
            precipChance: 70, precipMM: 0.8, windKMH: 3.0, windDirDeg: 45
        )
        try render(obsA, now: nightDate, hour: hourA, units: .metric, night: true,
                   name: "readings-iphone-a-wind-missing-night")

        // Snow alone in the last hour and today: cm and a drift instead of mm and water.
        var snowing = obsA
        snowing.snow1hCM = 2.8
        snowing.snowSoFarCM = 14.5
        try render(snowing, now: nightDate, hour: hourA, units: .metric, night: true, name: "readings-iphone-snow-only")

        // (b) Daytime with gusts -> sun on the curve, station wind with gusts, rising pressure.
        let dayDate = Self.date("2026-12-21T21:00:00Z") // Dec 21 1:00 PM PST
        let obsB = StationObservation(
            observedAt: dayDate.addingTimeInterval(-10 * 60),
            temp: 4.5, dewPoint: 1.5, humidity: 82,
            windKMH: 22.0, windDirDeg: 290, gustKMH: 38.0,
            pressureKPA: 102.4, pressureTendency: "rising",
            precip1hMM: 2.4, precipSoFarMM: 11.2,
            soFarSince: Self.date("2026-12-21T06:00:00Z")
        )
        try render(obsB, now: dayDate, hour: nil, units: .metric, night: false,
                   name: "readings-iphone-b-daytime-gusts")

        // (c) Imperial units (inHg, inches, mph, Fahrenheit), before sunrise.
        let preDawn = Self.date("2026-12-21T14:30:00Z") // Dec 21 6:30 AM PST
        let obsC = StationObservation(
            observedAt: preDawn.addingTimeInterval(-10 * 60),
            temp: -1.0, dewPoint: -4.0, humidity: 74,
            windKMH: 24.0, windDirDeg: 135, gustKMH: 40.0,
            pressureKPA: 101.325, pressureTendency: "steady",
            precip1hMM: 0.8, precipSoFarMM: 4.8,
            soFarSince: Self.date("2026-12-21T06:00:00Z")
        )
        let imperial = UnitChoice(temperature: .fahrenheit, rain: .inches,
                                  wind: .milesPerHour, pressure: .inchesOfMercury)
        try render(obsC, now: preDawn, hour: nil, units: imperial, night: true,
                   name: "readings-iphone-c-imperial")

        // (d) First quarter moon (~50% lit on the right), calm wind, dry glass, "since 11 PM" restarted day.
        let firstQuarter = Self.date("2024-04-16T06:30:00Z") // Apr 15 11:30 PM PDT
        XCTAssertEqual(MoonPhase(date: firstQuarter).phase, .firstQuarter)
        let obsD = StationObservation(
            observedAt: firstQuarter.addingTimeInterval(-15 * 60),
            temp: 6.0, dewPoint: 2.0, humidity: 76,
            windKMH: 0.0, windDirDeg: 0, gustKMH: nil,
            pressureKPA: 101.8, pressureTendency: "steady",
            precip1hMM: 0.0, precipSoFarMM: 0.2,
            soFarSince: Self.date("2024-04-16T06:00:00Z") // Apr 15 11:00 PM PDT
        )
        try render(obsD, now: firstQuarter, hour: nil, units: .metric, night: true,
                   name: "readings-iphone-d-first-quarter")

        // (e) No station: this hour's forecast in all four dials.
        try render(nil, now: nightDate, hour: hourA, units: .metric, night: true, name: "readings-iphone-e-forecast")

        // Extra check: Dynamic Type .xxLarge (2x2 instruments, moon under sun arc) at width 393.
        try render(obsA, now: nightDate, hour: hourA, units: .metric, night: true,
                   typeSize: .xxLarge, name: "readings-iphone-xxlarge")
    }

    @MainActor private func render(_ observation: StationObservation?, now: Date, hour: ForecastHour?,
                                   units: UnitChoice, night: Bool, typeSize: DynamicTypeSize = .medium,
                                   name: String) throws {
        let style = SkyStyle(time: night ? .night : .day, weather: .cloudy)
        let view = ReadingsPanel(observation: observation, place: Self.kitimat, now: now, hour: hour)
            .padding(.horizontal, 16)
            .padding(.vertical, 16)
            .frame(width: 393)
            .background { BlueSky(style: style) }
            .forecastSurface(style.theme, sky: style)
            .environment(\.unitChoice, units)
            .environment(\.locale, Locale(identifier: "en_US"))
            .environment(\.dynamicTypeSize, typeSize)
        let renderer = ImageRenderer(content: view)
        renderer.scale = 3
        let image = try XCTUnwrap(renderer.uiImage, name)
        XCTAssertGreaterThan(image.size.height, 100, name)
        let attachment = XCTAttachment(data: try XCTUnwrap(image.pngData(), name), uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
#endif
