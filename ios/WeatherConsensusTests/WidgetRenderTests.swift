import SwiftUI
import UIKit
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

    @MainActor func testLargeWidgetNeverClipsAlerts() async throws {
        let base = try BlendFixture.forecast()
        let t = base.issuedAt
        let bounds = CGRect(origin: .zero, size: CGSize(width: 338, height: 354))
        let rainfall = EcccAlerts.Event(type: "warning", priority: "high", colour: "yellow",
                                        description: "SAMPLE - YELLOW WARNING - RAINFALL",
                                        issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        let snowfall = EcccAlerts.Event(type: "warning", priority: "high", colour: "orange",
                                        description: "SAMPLE - ORANGE WARNING - HEAVY SNOWFALL AND STRONG WINDS FOR NORTH COAST",
                                        issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        func withAlerts(_ events: [EcccAlerts.Event], checkedAt: Date) -> PlaceForecast {
            var copy = base
            copy.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil,
                                     siteName: "Kitimat", pageURL: nil, checkedAt: checkedAt, staleAfterMinutes: 90,
                                     events: events)
            return copy
        }

        // 1. No warning: unchanged layout, place and Updated inside bounds.
        let noWarn = try await measureLarge(withAlerts([], checkedAt: t), date: t, name: "large-bounds-no-warning")
        _ = try assertInside(noWarn["place"], "place", in: bounds, scenario: "no-warning")
        _ = try assertInside(noWarn["updated"], "updated", in: bounds, scenario: "no-warning")
        XCTAssertNil(noWarn["warning-0"])
        XCTAssertNil(noWarn["not-checked"])

        // 2. One warning (good check): place, Updated and warning inside bounds.
        let oneWarn = try await measureLarge(withAlerts([rainfall], checkedAt: t), date: t, name: "large-bounds-one-warning")
        let p1 = try assertInside(oneWarn["place"], "place", in: bounds, scenario: "one-warning")
        _ = try assertInside(oneWarn["updated"], "updated", in: bounds, scenario: "one-warning")
        let w1 = try assertInside(oneWarn["warning-0"], "warning-0", in: bounds, scenario: "one-warning")
        _ = try assertInside(oneWarn["credit"], "credit", in: bounds, scenario: "one-warning")
        XCTAssertLessThanOrEqual(p1.maxY, w1.minY + 0.5)
        XCTAssertNil(oneWarn["warning-1"])
        XCTAssertNil(oneWarn["not-checked"])

        // 3. One warning plus not-checked: place, Updated, warning and not-checked inside bounds.
        let stale = t.addingTimeInterval(-100 * 60)
        let onePlusNC = try await measureLarge(withAlerts([rainfall], checkedAt: stale), date: t, name: "large-bounds-one-warning-not-checked")
        let p2 = try assertInside(onePlusNC["place"], "place", in: bounds, scenario: "one-warning-not-checked")
        _ = try assertInside(onePlusNC["updated"], "updated", in: bounds, scenario: "one-warning-not-checked")
        let w2 = try assertInside(onePlusNC["warning-0"], "warning-0", in: bounds, scenario: "one-warning-not-checked")
        let nc2 = try assertInside(onePlusNC["not-checked"], "not-checked", in: bounds, scenario: "one-warning-not-checked")
        _ = try assertInside(onePlusNC["credit"], "credit", in: bounds, scenario: "one-warning-not-checked")
        XCTAssertLessThanOrEqual(p2.maxY, w2.minY + 0.5)
        XCTAssertLessThanOrEqual(w2.maxY, nc2.minY + 0.5)

        // 4. Two warnings plus not-checked: place, Updated, both warnings and not-checked inside bounds.
        let twoPlusNC = try await measureLarge(withAlerts([snowfall, rainfall], checkedAt: stale), date: t,
                                               name: "large-bounds-two-warnings-not-checked")
        let p3 = try assertInside(twoPlusNC["place"], "place", in: bounds, scenario: "two-warnings-not-checked")
        _ = try assertInside(twoPlusNC["updated"], "updated", in: bounds, scenario: "two-warnings-not-checked")
        let w3a = try assertInside(twoPlusNC["warning-0"], "warning-0", in: bounds, scenario: "two-warnings-not-checked")
        let w3b = try assertInside(twoPlusNC["warning-1"], "warning-1", in: bounds, scenario: "two-warnings-not-checked")
        let nc3 = try assertInside(twoPlusNC["not-checked"], "not-checked", in: bounds, scenario: "two-warnings-not-checked")
        _ = try assertInside(twoPlusNC["credit"], "credit", in: bounds, scenario: "two-warnings-not-checked")
        XCTAssertLessThanOrEqual(p3.maxY, w3a.minY + 0.5)
        XCTAssertLessThanOrEqual(w3a.maxY, w3b.minY + 0.5)
        XCTAssertLessThanOrEqual(w3b.maxY, nc3.minY + 0.5)
    }

    @MainActor private func measureLarge(_ f: PlaceForecast, date: Date, name: String) async throws -> [String: CGRect] {
        let size = CGSize(width: 338, height: 354)
        let entry = WidgetForecast(layout: .large, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let baseView = WidgetFace(entry: entry)
            .frame(width: size.width, height: size.height)
            .coordinateSpace(name: WidgetFace.boundsSpace)
            .background { WidgetSky(entry: entry) }
            .environment(\.colorScheme, .dark)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, .medium)

        let renderer = ImageRenderer(content: baseView)
        renderer.scale = 3
        let png = try XCTUnwrap(renderer.uiImage?.pngData())
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)

        let collector = WidgetBoundsCollector()
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        defer { window.isHidden = true }
        let host = UIHostingController(rootView: baseView.environment(\.widgetBoundsCollector, collector))
        host.safeAreaRegions = []
        window.frame = CGRect(origin: .zero, size: size)
        window.rootViewController = host
        window.makeKeyAndVisible()
        host.view.frame = window.bounds
        host.view.layoutIfNeeded()
        try await Task.sleep(for: .milliseconds(200))
        return collector.frames
    }

    private func assertInside(_ rect: CGRect?, _ label: String, in bounds: CGRect, scenario: String) throws -> CGRect {
        let frame = try XCTUnwrap(rect, "\(scenario): missing \(label) frame")
        XCTAssertGreaterThan(frame.width, 0, "\(scenario): \(label) width")
        XCTAssertGreaterThan(frame.height, 0, "\(scenario): \(label) height")
        XCTAssertGreaterThanOrEqual(frame.minX, bounds.minX - 0.5, "\(scenario): \(label) clipped on left (\(frame))")
        XCTAssertGreaterThanOrEqual(frame.minY, bounds.minY - 0.5, "\(scenario): \(label) clipped on top (\(frame))")
        XCTAssertLessThanOrEqual(frame.maxX, bounds.maxX + 0.5, "\(scenario): \(label) clipped on right (\(frame))")
        XCTAssertLessThanOrEqual(frame.maxY, bounds.maxY + 0.5, "\(scenario): \(label) clipped on bottom (\(frame))")
        return frame
    }
}
