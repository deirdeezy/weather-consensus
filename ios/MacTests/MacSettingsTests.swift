import AppKit
import SwiftUI
import Testing
@testable import WeatherConsensus

@MainActor
struct MacSettingsTests {
    @Test func settingsRendersInHostedWindow() throws {
        let model = ForecastScreenModel.previewFile("preview-blend-kitimat-2026-11-28T2010Z")
        let forecast = try #require(model.forecast)
        let place = forecast.place
        let choice = ForecastChoice(name: place.name, placeID: place.id, latitude: place.lat, longitude: place.lon)
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults),
                                         model: model, defaults: defaults)

        for size in [CGSize(width: 640, height: 560), CGSize(width: 760, height: 680)] {
            let content = MacSettings(session: session)
                .frame(width: size.width, height: size.height)
                .environment(\.nowOverride, forecast.issuedAt)
                .environment(\.colorScheme, .dark)
            let host = NSHostingView(rootView: content)
            let window = NSWindow(contentRect: NSRect(origin: .zero, size: size),
                                  styleMask: [.titled, .closable, .miniaturizable, .resizable],
                                  backing: .buffered, defer: false)
            window.title = "Settings"
            window.appearance = NSAppearance(named: .darkAqua)
            window.contentView = host
            let frame = try #require(host.superview)
            frame.layoutSubtreeIfNeeded()
            frame.displayIfNeeded()
            let bitmap = try #require(frame.bitmapImageRepForCachingDisplay(in: frame.bounds))
            frame.cacheDisplay(in: frame.bounds, to: bitmap)
            #expect(bitmap.cgImage != nil)
            #expect(bitmap.pixelsWide > 0 && bitmap.pixelsHigh > 0)
        }
    }

    @Test func sessionOwnsTheMainWindowPage() {
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(), settings: .init(defaults: defaults),
                                         model: .previewFixture(), defaults: defaults)
        #expect(session.page == .weather)
        session.page = .consensus
        #expect(session.page == .consensus)
    }
}
