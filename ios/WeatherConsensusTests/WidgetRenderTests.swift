import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Export the retained PNG attachments using xcresulttool export attachments. These are
/// deterministic ImageRenderer surfaces. WidgetKit owns the actual system chrome and tint.
final class WidgetRenderTests: XCTestCase {
    @MainActor func testRenderAllFamilies() throws {
        let f = try BlendFixture.forecast()
        for (layout, size) in Self.sizes {
            for scheme in [ColorScheme.light, .dark] {
                try render(layout, size, scheme, f, f.issuedAt, "\(layout.rawValue)-\(scheme == .dark ? "dark" : "light")")
            }
        }
        let warning = try XCTUnwrap(AlertsPreview.model().forecast)
        try render(.small, CGSize(width: 158, height: 158), .light, warning, AlertsPreview.clock, "small-sample-warning")
        try render(.medium, CGSize(width: 338, height: 158), .dark, f, f.issuedAt.addingTimeInterval(7 * 3600), "medium-stale")
        // Owner decision 3 Dec 2026: an unverified or stale check keeps the warning with a marker; with nothing in
        // effect the larger sizes say "not checked". SAMPLE incomplete check; SAMPLE check 100 minutes old on the fixture.
        let incomplete = try XCTUnwrap(AlertsPreview.model(incomplete: true).forecast)
        var quiet = f
        quiet.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
                                  pageURL: nil, checkedAt: f.issuedAt.addingTimeInterval(-100 * 60),
                                  staleAfterMinutes: 90, events: [])
        for (layout, size) in Self.sizes {
            for scheme in [ColorScheme.light, .dark] {
                let suffix = scheme == .dark ? "dark" : "light"
                try render(layout, size, scheme, incomplete, AlertsPreview.clock, "\(layout.rawValue)-unverified-warning-\(suffix)")
                if layout != .inline && layout != .circular {
                    try render(layout, size, scheme, quiet, f.issuedAt, "\(layout.rawValue)-not-checked-\(suffix)")
                }
            }
        }
    }

    static let sizes: [(ForecastLayout, CGSize)] = [
        (.small, CGSize(width: 158, height: 158)), (.medium, CGSize(width: 338, height: 158)),
        (.large, CGSize(width: 338, height: 354)), (.portrait, CGSize(width: 338, height: 530)),
        (.inline, CGSize(width: 240, height: 24)), (.circular, CGSize(width: 62, height: 62)),
        (.rectangular, CGSize(width: 160, height: 66))]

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
