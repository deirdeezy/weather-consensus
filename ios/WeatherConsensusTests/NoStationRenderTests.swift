#if os(iOS)
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// The no-station look (to-do #70), rendered for review: Terrace's real model-only file (29 Nov 2026,
/// `preview-terrace-2026-11-29T1948Z.json`) in the 14-day card with day 1 open, the info text and a day's consensus,
/// at the default and the largest accessibility text size, light and dark. Export with `xcresulttool export attachments`.
final class NoStationRenderTests: XCTestCase {
    @MainActor func testRenderNoStationCards() throws {
        let forecast = try XCTUnwrap(ForecastScreenModel.previewPlain().forecast)
        XCTAssertTrue(forecast.place.consensusOnly)
        let day = try XCTUnwrap(forecast.days.first)
        for size in [DynamicTypeSize.medium, .accessibility3] {
            for scheme in [ColorScheme.light, .dark] {
                let tag = "\(size == .medium ? "default" : "ax3")-\(scheme == .dark ? "dark" : "light")"
                try render(ForecastCard(forecast: forecast, expandedDay: .constant(day.day), now: PreviewClock.places,
                                        openConsensus: {}),
                           size, scheme, "nostation-14day-\(tag)")
                try render(Card { NoStationInfo(forecast: forecast) }, size, scheme, "nostation-info-\(tag)")
                try render(ModelNowCard(forecast: forecast, now: PreviewClock.places), size, scheme, "nostation-top-daily-\(tag)")
                // SAMPLE: no no-station file has hours yet, so the hourly case uses Kitimat's real beta hours (28 Nov 2026).
                let hours = try XCTUnwrap(ForecastScreenModel.previewFixture(beta: true).forecast)
                try render(ModelNowCard(forecast: hours, now: PreviewClock.betaMidday), size, scheme,
                           "nostation-top-hourly-SAMPLE-kitimat-hours-\(tag)")
                // The sheet scrolls, so it gets a fixed height (a ScrollView has no height of its own here).
                try render(DayConsensusSheet(day: day, names: SourceNames(forecast), noStation: true)
                            .frame(height: size == .medium ? 760 : 1500)
                            .background(Color(Palette.card)),
                           size, scheme, "nostation-day-consensus-\(tag)")
            }
        }
    }

    @MainActor private func render(_ content: some View, _ size: DynamicTypeSize, _ scheme: ColorScheme, _ name: String) throws {
        let view = content
            .padding(16)
            .frame(width: 402)
            .background { SkyView(style: SkyStyle(time: .night, weather: nil)) }
            .environment(\.colorScheme, scheme)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, size)
        let renderer = ImageRenderer(content: view)
        renderer.scale = size.isAccessibilitySize ? 1 : 2 // the 14 days at AX3 are too tall for a 2x bitmap
        let image = try XCTUnwrap(renderer.uiImage, name)
        XCTAssertGreaterThan(image.size.height, 100, name)
        let attachment = XCTAttachment(data: try XCTUnwrap(image.pngData(), name), uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
#endif
