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
        let noStation = try ForecastDecoder.decode(AlertSafetyFixture.data())
        try render(.large, CGSize(width: 338, height: 354), .dark, noStation, noStation.issuedAt, "large-no-station")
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

    private static let homeSizes: [(ForecastLayout, CGSize)] = [
        (.small, CGSize(width: 158, height: 158)),
        (.medium, CGSize(width: 338, height: 158)),
        (.large, CGSize(width: 338, height: 354)),
    ]

    @MainActor private func render(_ layout: ForecastLayout, _ size: CGSize, _ scheme: ColorScheme,
                                   _ f: PlaceForecast, _ date: Date, _ name: String,
                                   typeSize: DynamicTypeSize = .medium) throws {
        let entry = WidgetForecast(layout: layout, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let view = WidgetFace(entry: entry)
            .frame(width: size.width, height: size.height)
            .background {
                if layout.accessory { (scheme == .dark ? Color.black : .white) }
                else { WidgetSky(entry: entry) }
            }
            .environment(\.colorScheme, scheme)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, typeSize)
        let renderer = ImageRenderer(content: view)
        renderer.scale = 3
        let png = try XCTUnwrap(renderer.uiImage?.pngData())
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    @MainActor func testAllSizesRenderWithoutClippingAcrossScenarios() async throws {
        let base = try BlendFixture.forecast()
        let t = base.issuedAt
        let rainfall = EcccAlerts.Event(type: "warning", priority: "high", colour: "yellow",
                                        description: "SAMPLE - YELLOW WARNING - RAINFALL",
                                        issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        let snowfall = EcccAlerts.Event(type: "warning", priority: "high", colour: "orange",
                                        description: "SAMPLE - ORANGE WARNING - SNOWFALL",
                                        issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        let wind = EcccAlerts.Event(type: "warning", priority: "high", colour: "red",
                                    description: "SAMPLE - RED WARNING - WIND",
                                    issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        func withAlerts(_ events: [EcccAlerts.Event], checkedAt: Date) -> PlaceForecast {
            var copy = base
            copy.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil,
                                     siteName: "Kitimat", pageURL: nil, checkedAt: checkedAt, staleAfterMinutes: 90,
                                     events: events)
            return copy
        }

        let staleCheck = t.addingTimeInterval(-100 * 60)
        let scenarios: [(name: String, forecast: PlaceForecast, date: Date, typeSize: DynamicTypeSize, hasWarning: Bool, hasNotChecked: Bool)] = [
            ("normal", withAlerts([], checkedAt: t), t, .medium, false, false),
            ("one-warning", withAlerts([rainfall], checkedAt: t), t, .medium, true, false),
            ("three-warnings", withAlerts([rainfall, wind, snowfall], checkedAt: t), t, .medium, true, false),
            ("alerts-not-checked", withAlerts([], checkedAt: staleCheck), t, .medium, false, true),
            ("stale-data", withAlerts([], checkedAt: t.addingTimeInterval(7 * 3600)), t.addingTimeInterval(7 * 3600), .medium, false, false),
            ("largest-text", withAlerts([], checkedAt: t), t, WidgetFace.maxDynamicTypeSize, false, false),
        ]

        var largeStripHeights: [String: CGFloat] = [:]

        for (layout, size) in Self.homeSizes {
            let bounds = CGRect(origin: .zero, size: size)
            for scenario in scenarios {
                let tag = "\(layout.rawValue)-\(scenario.name)"
                let frames = try await measure(layout: layout, size: size, forecast: scenario.forecast,
                                               date: scenario.date, typeSize: scenario.typeSize, name: "bounds-\(tag)")
                let place = try assertInside(frames["place"], "place", in: bounds, scenario: tag)
                XCTAssertNil(frames["updated"], "\(tag): no Updated label on Home Screen widgets")
                let info = try assertInside(frames["info"], "info", in: bounds, scenario: tag)
                XCTAssertLessThanOrEqual(place.maxX, info.minX + 0.5, "\(tag): info glyph right of place")
                if scenario.name == "stale-data" {
                    let stale = try assertInside(frames["stale"], "stale", in: bounds, scenario: tag)
                    XCTAssertLessThanOrEqual(place.maxX, stale.minX + 0.5, "\(tag): stale right of place")
                    XCTAssertLessThanOrEqual(stale.maxX, info.minX + 0.5, "\(tag): stale left of info glyph")
                } else {
                    XCTAssertNil(frames["stale"], "\(tag): no Stale label when fresh")
                }
                _ = try assertInside(frames["hero"], "hero", in: bounds, scenario: tag)
                _ = try assertInside(frames["credit"], "credit", in: bounds, scenario: tag)

                if layout != .small {
                    _ = try assertInside(frames["brand"], "brand", in: bounds, scenario: tag)
                }

                if scenario.hasWarning {
                    let warn = try assertInside(frames["warning-0"], "warning-0", in: bounds, scenario: tag)
                    XCTAssertNil(frames["not-checked"], "\(tag): never both warning and not-checked rows")
                    XCTAssertNil(frames["stats"], "\(tag): never both warning and stats rows")
                    if layout == .small {
                        XCTAssertLessThanOrEqual(warn.maxY, place.minY + 0.5, "\(tag): warning strip above place")
                    } else if layout == .medium {
                        XCTAssertNil(frames["day-parts"], "\(tag): warning replaces tiles on medium")
                    } else if layout == .large && scenario.typeSize == .medium {
                        largeStripHeights[scenario.name] = warn.height
                    }
                } else if scenario.hasNotChecked {
                    let nc = try assertInside(frames["not-checked"], "not-checked", in: bounds, scenario: tag)
                    XCTAssertNil(frames["warning-0"], "\(tag): no warning when alerts not checked")
                    XCTAssertNil(frames["stats"], "\(tag): never both not-checked and stats rows")
                    if layout == .small {
                        XCTAssertLessThanOrEqual(nc.maxY, place.minY + 0.5, "\(tag): not-checked strip above place")
                    } else if layout == .medium {
                        XCTAssertNil(frames["day-parts"], "\(tag): not-checked replaces tiles on medium")
                    } else if layout == .large && scenario.typeSize == .medium {
                        largeStripHeights[scenario.name] = nc.height
                    }
                } else {
                    XCTAssertNil(frames["warning-0"], "\(tag): no warning in normal state")
                    XCTAssertNil(frames["not-checked"], "\(tag): no not-checked in normal state")
                    if layout == .medium {
                        _ = try assertInside(frames["day-parts"], "day-parts", in: bounds, scenario: tag)
                    } else if layout == .large {
                        let stats = try assertInside(frames["stats"], "stats", in: bounds, scenario: tag)
                        _ = try assertInside(frames["day-parts"], "day-parts", in: bounds, scenario: tag)
                        _ = try assertInside(frames["day-rows"], "day-rows", in: bounds, scenario: tag)
                        if scenario.typeSize == .medium {
                            largeStripHeights[scenario.name] = stats.height
                        }
                    }
                }
            }
        }

        // Large middle strip keeps one fixed height across stats, warning and not-checked states.
        let baseHeight = try XCTUnwrap(largeStripHeights["normal"])
        for key in ["one-warning", "three-warnings", "alerts-not-checked"] {
            let h = try XCTUnwrap(largeStripHeights[key], "Missing strip height for \(key)")
            XCTAssertEqual(h, baseHeight, accuracy: 0.5, "Large strip height changed for \(key)")
        }
    }

    @MainActor func testCertaintyLabelCentredUnderRing() async throws {
        let base = try BlendFixture.forecast()
        // The ring shows today's Certainty only, so check on the morning of the file's first day.
        let t = base.issuedAt.addingTimeInterval(24 * 3600)
        let checkedLayouts: [(ForecastLayout, CGSize)] = [
            (.medium, CGSize(width: 338, height: 158)),
            (.large, CGSize(width: 338, height: 354)),
        ]
        for (layout, size) in checkedLayouts {
            let bounds = CGRect(origin: .zero, size: size)
            for typeSize in [DynamicTypeSize.medium, WidgetFace.maxDynamicTypeSize] {
                let tag = "\(layout.rawValue)-certainty-\(typeSize)"
                let frames = try await measure(layout: layout, size: size, forecast: base,
                                               date: t, typeSize: typeSize, name: tag)
                let ring = try assertInside(frames["certainty-ring"], "certainty-ring", in: bounds, scenario: tag)
                let label = try assertInside(frames["certainty-label"], "certainty-label", in: bounds, scenario: tag)
                XCTAssertEqual(ring.midX, label.midX, accuracy: 0.5,
                               "\(tag): Certainty label centre x (\(label.midX)) must equal ring centre x (\(ring.midX))")
                XCTAssertLessThanOrEqual(ring.maxY, label.minY + 0.5, "\(tag): Certainty label must sit under ring")
            }
        }
    }

    @MainActor private func measure(layout: ForecastLayout, size: CGSize, forecast f: PlaceForecast,
                                    date: Date, typeSize: DynamicTypeSize, name: String) async throws -> [String: CGRect] {
        let entry = WidgetForecast(layout: layout, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let baseView = WidgetFace(entry: entry)
            .frame(width: size.width, height: size.height)
            .coordinateSpace(name: WidgetFace.boundsSpace)
            .background { WidgetSky(entry: entry) }
            .environment(\.colorScheme, .dark)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, typeSize)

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
