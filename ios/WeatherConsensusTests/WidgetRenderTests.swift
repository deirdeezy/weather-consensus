import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Export the retained PNG attachments using xcresulttool export attachments. These are
/// deterministic ImageRenderer surfaces. WidgetKit owns the actual system chrome and tint.
final class WidgetRenderTests: XCTestCase {
    @MainActor func testRenderAllFamilies() throws {
        let f = try BlendFixture.forecast()
        for (layout, size) in [(ForecastLayout.small, CGSize(width: 158, height: 158)),
                               (.medium, CGSize(width: 338, height: 158)), (.large, CGSize(width: 338, height: 354)),
                               (.portrait, CGSize(width: 338, height: 530)), (.inline, CGSize(width: 240, height: 24)),
                               (.circular, CGSize(width: 62, height: 62)), (.rectangular, CGSize(width: 160, height: 66))] {
            for scheme in [ColorScheme.light, .dark] {
                try render(layout, size, scheme, f, f.issuedAt, "\(layout.rawValue)-\(scheme == .dark ? "dark" : "light")")
            }
        }
        let warning = try XCTUnwrap(AlertsPreview.model().forecast)
        try render(.small, CGSize(width: 158, height: 158), .light, warning, AlertsPreview.clock, "small-sample-warning")
        try render(.medium, CGSize(width: 338, height: 158), .dark, f, f.issuedAt.addingTimeInterval(7 * 3600), "medium-stale")
    }

    @MainActor private func render(_ layout: ForecastLayout, _ size: CGSize, _ scheme: ColorScheme,
                                   _ f: PlaceForecast, _ date: Date, _ name: String) throws {
        let entry = WidgetForecast(layout: layout, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let view = WidgetFace(entry: entry)
            .frame(width: size.width, height: size.height)
            .background {
                if layout.accessory { (scheme == .dark ? Color.black : .white) }
                else { WidgetSky(entry: entry) }
            }
            .environment(\.colorScheme, scheme)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, .medium)
        let renderer = ImageRenderer(content: view)
        renderer.scale = 3
        let png = try XCTUnwrap(renderer.uiImage?.pngData())
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
