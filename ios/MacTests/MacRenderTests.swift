import AppKit
import SwiftUI
import XCTest
@testable import WeatherConsensus

@MainActor
final class MacRenderTests: XCTestCase {
    func testWindowContent() throws {
        let kitimat = ForecastScreenModel.previewFile("preview-blend-kitimat-2026-11-28T2010Z")
        let terrace = ForecastScreenModel.previewPlain()
        for model in [kitimat, terrace] {
            let f = try XCTUnwrap(model.forecast)
            let p = f.place
            let choice = ForecastChoice(name: p.name, placeID: p.id, latitude: p.lat, longitude: p.lon)
            let defaults = UserDefaults.preview
            let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults),
                                             model: model, defaults: defaults)
            for scheme in [ColorScheme.light, .dark] {
                let content = MacWindowContent(session: session, page: .constant(.weather))
                    .frame(width: 1120, height: 740)
                    .environment(\.nowOverride, f.issuedAt)
                    .environment(\.colorScheme, scheme)
                try attachWindow(content, scheme: scheme, name: "window-\(p.id)-\(scheme == .dark ? "dark" : "light")")
            }
            if model === kitimat {
                let content = MacWindowContent(session: session, page: .constant(.consensus))
                    .frame(width: 1120, height: 740)
                    .environment(\.nowOverride, f.issuedAt).environment(\.colorScheme, .dark)
                try attachWindow(content, scheme: .dark, name: "window-kitimat-consensus")
            }
        }
    }

    /// The Marine page in the window, light and dark, from the recorded Douglas Channel file (to-do #74).
    func testMarinePage() async throws {
        let bytes = try MarineFixture.data()
        let d = try MarineForecast.decode(bytes, for: .douglasChannel)
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let model = ForecastScreenModel.previewFile("preview-blend-kitimat-2026-11-28T2010Z")
        let f = try XCTUnwrap(model.forecast)
        let choice = ForecastChoice(name: f.place.name, placeID: f.place.id, latitude: f.place.lat, longitude: f.place.lon)
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults), model: model,
                                         defaults: defaults, marineStore: MarineStore(directory: dir) { _ in bytes })
        for scheme in [ColorScheme.light, .dark] {
            let content = MacWindowContent(session: session, page: .constant(.marine))
                .frame(width: 1120, height: 740)
                .environment(\.nowOverride, d.published)
                .environment(\.colorScheme, scheme)
            try await attachLoadedWindow(content, scheme: scheme, name: "window-marine-\(scheme == .dark ? "dark" : "light")")
        }
    }

    /// As `attachWindow`, after the page's own task has read its file.
    private func attachLoadedWindow(_ content: some View, scheme: ColorScheme, name: String) async throws {
        let host = NSHostingView(rootView: content)
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1120, height: 740),
                              styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                              backing: .buffered, defer: false)
        window.title = "Weather Consensus"
        // As `.windowStyle(.hiddenTitleBar)` sets up the app's window: the sky under a clear title bar.
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.appearance = NSAppearance(named: scheme == .dark ? .darkAqua : .aqua)
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        try await Task.sleep(for: .milliseconds(700))
        let frame = try XCTUnwrap(host.superview)
        frame.layoutSubtreeIfNeeded()
        frame.displayIfNeeded()
        let bitmap = try XCTUnwrap(frame.bitmapImageRepForCachingDisplay(in: frame.bounds))
        frame.cacheDisplay(in: frame.bounds, to: bitmap)
        let png = try XCTUnwrap(bitmap.representation(using: .png, properties: [:]))
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    // Native text fields, segmented controls and scroll views require an AppKit host. Capture the
    // actual window into a bitmap, then use ImageRenderer for the PNG at its original pixel size.
    private func attachWindow(_ content: some View, scheme: ColorScheme, name: String, height: CGFloat = 740) throws {
        let host = NSHostingView(rootView: content)
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1120, height: height),
                              styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                              backing: .buffered, defer: false)
        window.title = "Weather Consensus"
        // As `.windowStyle(.hiddenTitleBar)` sets up the app's window: the sky under a clear title bar.
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.appearance = NSAppearance(named: scheme == .dark ? .darkAqua : .aqua)
        window.contentView = host
        let frame = try XCTUnwrap(host.superview)
        frame.layoutSubtreeIfNeeded()
        frame.displayIfNeeded()
        let bitmap = try XCTUnwrap(frame.bitmapImageRepForCachingDisplay(in: frame.bounds))
        frame.cacheDisplay(in: frame.bounds, to: bitmap)
        let cg = try XCTUnwrap(bitmap.cgImage)
        try attach(Image(decorative: cg, scale: 1), name: name, scale: 1)
    }

    /// To-do #93: the Agreement badges on the Next 24 hours and Hour by hour cards and the popup, from the SAMPLE file
    /// (real Kitimat file with made-up model values). Tall window so both cards show without scrolling.
    func testAgreementBadgesAndPopup() throws {
        let data = try AgreementFixture.data()
        let f = try ForecastDecoder.decode(data)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        let model = ForecastScreenModel(placeID: f.place.id, forecast: f,
                                        loader: ForecastLoader(store: store) { _ in data }, backtest: nil)
        let p = f.place
        let choice = ForecastChoice(name: p.name, placeID: p.id, latitude: p.lat, longitude: p.lon)
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults),
                                         model: model, defaults: defaults)
        let content = MacWindowContent(session: session, page: .constant(.weather))
            .frame(width: 1120, height: 1900)
            .environment(\.nowOverride, f.issuedAt)
            .environment(\.colorScheme, .dark)
        try attachWindow(content, scheme: .dark, name: "agreement-window-sample", height: 1900)

        let entry = try XCTUnwrap(f.hourlyStrip.first { $0.agreement != nil })
        let detail = try XCTUnwrap(Agreement.detail(entry, title: "Sat 1 AM", sources: f.sources))
        let popup = AgreementPopup(detail: detail, units: .metric)
            .environment(\.colorScheme, .dark)
        try attach(popup.background(Color(Palette.card)), name: "agreement-popup-sample", scale: 2)
    }

    func testDesktopWidgets() throws {
        let f = try BlendFixture.forecast()
        // Representative point proposals. WidgetKit supplies the actual size in its host.
        let sizes: [(ForecastLayout, CGFloat, CGFloat)] = [
            (.small, 164, 164), (.medium, 344, 164), (.large, 344, 344),
            (.extraLarge, 704, 344), (.portrait, 344, 704)
        ]
        for (layout, width, height) in sizes {
            try widget(layout, width, height, f, at: f.issuedAt, name: "widget-" + layout.rawValue)
        }
        let warning = try XCTUnwrap(AlertsPreview.model().forecast)
        try widget(.small, 164, 164, warning, at: AlertsPreview.clock, name: "widget-small-sample-warning")
    }

    private func widget(_ layout: ForecastLayout, _ width: CGFloat, _ height: CGFloat,
                        _ f: PlaceForecast, at date: Date, name: String) throws {
        let entry = WidgetForecast(layout: layout, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let content = WidgetFace(entry: entry)
            .frame(width: width, height: height)
            .background { WidgetSky(entry: entry) }
            .environment(\.colorScheme, .dark)
            .environment(\.locale, Locale(identifier: "en_CA"))
        try attach(content, name: name, scale: 2)
    }

    private func attach(_ view: some View, name: String, scale: CGFloat) throws {
        let renderer = ImageRenderer(content: view)
        renderer.scale = scale
        let bitmap = NSBitmapImageRep(cgImage: try XCTUnwrap(renderer.cgImage))
        let png = try XCTUnwrap(bitmap.representation(using: .png, properties: [:]))
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    func testLargeDesktopWidgetNeverClipsAlerts() async throws {
        let base = try BlendFixture.forecast()
        let t = base.issuedAt
        let bounds = CGRect(origin: .zero, size: CGSize(width: 344, height: 344))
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
        let noWarn = try await measureLarge(withAlerts([], checkedAt: t), date: t, name: "widget-large-no-warning")
        _ = try assertInside(noWarn["place"], "place", in: bounds, scenario: "no-warning")
        _ = try assertInside(noWarn["updated"], "updated", in: bounds, scenario: "no-warning")
        XCTAssertNil(noWarn["warning-0"])
        XCTAssertNil(noWarn["not-checked"])

        // 2. One warning (good check): place, Updated and warning inside bounds.
        let oneWarn = try await measureLarge(withAlerts([rainfall], checkedAt: t), date: t, name: "widget-large-one-warning")
        let p1 = try assertInside(oneWarn["place"], "place", in: bounds, scenario: "one-warning")
        _ = try assertInside(oneWarn["updated"], "updated", in: bounds, scenario: "one-warning")
        let w1 = try assertInside(oneWarn["warning-0"], "warning-0", in: bounds, scenario: "one-warning")
        _ = try assertInside(oneWarn["credit"], "credit", in: bounds, scenario: "one-warning")
        XCTAssertLessThanOrEqual(p1.maxY, w1.minY + 0.5)
        XCTAssertNil(oneWarn["warning-1"])
        XCTAssertNil(oneWarn["not-checked"])

        // 3. One warning plus not-checked: place, Updated, warning and not-checked inside bounds.
        let stale = t.addingTimeInterval(-100 * 60)
        let onePlusNC = try await measureLarge(withAlerts([rainfall], checkedAt: stale), date: t, name: "widget-large-one-warning-not-checked")
        let p2 = try assertInside(onePlusNC["place"], "place", in: bounds, scenario: "one-warning-not-checked")
        _ = try assertInside(onePlusNC["updated"], "updated", in: bounds, scenario: "one-warning-not-checked")
        let w2 = try assertInside(onePlusNC["warning-0"], "warning-0", in: bounds, scenario: "one-warning-not-checked")
        let nc2 = try assertInside(onePlusNC["not-checked"], "not-checked", in: bounds, scenario: "one-warning-not-checked")
        _ = try assertInside(onePlusNC["credit"], "credit", in: bounds, scenario: "one-warning-not-checked")
        XCTAssertLessThanOrEqual(p2.maxY, w2.minY + 0.5)
        XCTAssertLessThanOrEqual(w2.maxY, nc2.minY + 0.5)

        // 4. Two warnings plus not-checked: place, Updated, both warnings and not-checked inside bounds.
        let twoPlusNC = try await measureLarge(withAlerts([snowfall, rainfall], checkedAt: stale), date: t,
                                               name: "widget-large-two-warnings-not-checked")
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

    private func measureLarge(_ f: PlaceForecast, date: Date, name: String) async throws -> [String: CGRect] {
        let size = CGSize(width: 344, height: 344)
        let entry = WidgetForecast(layout: .large, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let baseView = WidgetFace(entry: entry)
            .frame(width: size.width, height: size.height)
            .coordinateSpace(name: WidgetFace.boundsSpace)
            .background { WidgetSky(entry: entry) }
            .environment(\.colorScheme, .dark)
            .environment(\.locale, Locale(identifier: "en_CA"))
        try attach(baseView, name: name, scale: 2)

        let collector = WidgetBoundsCollector()
        let host = NSHostingView(rootView: baseView.environment(\.widgetBoundsCollector, collector))
        let window = NSWindow(contentRect: NSRect(origin: .zero, size: size),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        window.appearance = NSAppearance(named: .darkAqua)
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        host.frame = NSRect(origin: .zero, size: size)
        host.layoutSubtreeIfNeeded()
        host.displayIfNeeded()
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
