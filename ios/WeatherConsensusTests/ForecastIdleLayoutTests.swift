#if DEBUG
import SwiftUI
import XCTest
@testable import WeatherConsensus

#if os(iOS)
import UIKit

private final class CountingForecastHost<Content: View>: UIHostingController<Content> {
    var passes = 0

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        passes += 1
    }
}
#else
import AppKit

private final class CountingForecastHost<Content: View>: NSHostingView<Content> {
    var passes = 0

    override func layout() {
        super.layout()
        passes += 1
    }
}
#endif

final class ForecastIdleLayoutTests: XCTestCase {
    @MainActor func testWeatherSettles() async throws {
        try await checkSamples { WeatherScreen(model: $0) }
    }

    @MainActor func testConsensusSettles() async throws {
        try await checkSamples { ConsensusScreen(model: $0) }
    }

    #if os(iOS)
    // Also exercise the window preference and tab bar together, without starting
    // ContentView's live catalogue, location and subscription tasks.
    @MainActor func testForecastTabsSettle() async throws {
        try await checkSamples { model in
            let menu = PlaceMenuActions(
                menu: .make(places: [.kitimat], currentPlaceID: model.placeID, canUseCurrentLocation: false),
                selectPlace: { _ in }, useCurrentLocation: {}, managePlaces: {}
            )
            TabView {
                Tab("Weather", systemImage: "cloud") { WeatherScreen(model: model, placeMenu: menu) }
                Tab { ConsensusScreen(model: model) } label: {
                    Label { Text("Consensus") } icon: { Image(uiImage: MindIcon.still(MindIcon.waves(nil))).renderingMode(.original) }
                }
            }
            .tabViewStyle(.sidebarAdaptable)
            .modifier(ForecastTabAppearance())
        }
    }
    #endif

    @MainActor private func checkSamples<Content: View>(@ViewBuilder content: (ForecastScreenModel) -> Content) async throws {
        #if os(iOS)
        let wide = false
        #else
        let wide = true
        #endif
        for sample in ForecastSample.all where sample.wide == wide {
            let model = sample.model()
            let forecast = try XCTUnwrap(model.forecast)
            let tomorrow = try XCTUnwrap(forecast.upcomingDays(at: sample.clock).first)
            XCTAssertNotNil(WaveLayout(tomorrow))
            XCTAssertEqual(Daylight.isNight(sample.clock, place: forecast.place), sample.night)
            XCTAssertEqual(SkyWeather.from(forecast, now: sample.clock), sample.rain ? .rain : .cloudy)
            let root = content(model).environment(\.nowOverride, sample.clock)
            try await checkIdle(root, sample: sample)
        }
    }

    @MainActor private func checkIdle(_ root: some View, sample: ForecastSample) async throws {
        let bounds = CGRect(origin: .zero, size: sample.size)
        let start = ContinuousClock.now
        #if os(iOS)
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        let host = CountingForecastHost(rootView: root)
        window.frame = bounds
        window.rootViewController = host
        window.isHidden = false
        defer { window.isHidden = true }
        host.view.layoutIfNeeded()
        #else
        let window = NSWindow(contentRect: bounds, styleMask: .borderless, backing: .buffered, defer: false)
        let host = CountingForecastHost(rootView: root.environment(\.wideForecastDetail, sample.wide))
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        host.layoutSubtreeIfNeeded()
        #endif

        // Let initial sizing and the 720 ms draw finish. Never force layout during measurement.
        try await Task.sleep(for: .milliseconds(1250))
        let initial = host.passes
        XCTAssertGreaterThan(initial, 0, "Host never laid out \(sample)")
        try await Task.sleep(for: .seconds(1))
        XCTAssertLessThanOrEqual(host.passes - initial, 5, "Idle layout kept running for \(sample)")
        // A single stuck layout can also starve the run loop without returning to the counter.
        XCTAssertLessThan(start.duration(to: .now), .seconds(10), "Layout blocked the run loop for \(sample)")
    }
}
#endif
