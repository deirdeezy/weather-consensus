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
}
