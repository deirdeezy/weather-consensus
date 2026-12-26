#if os(iOS) && DEBUG
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Host the production screens with fixture data and inert neighbouring tabs.
final class UIJRenderTests: XCTestCase {
    @MainActor func testPhoneScreens() async throws {
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.overrideUserInterfaceStyle = .dark
        defer { window.isHidden = true }

        for night in [false, true] {
            let sample = ForecastSample(night: night, rain: night, wide: false)
            let model = sample.model()
            let tabs = TabView {
                Tab("Weather", systemImage: "cloud") {
                    WeatherScreen(model: model)
                        .toolbarBackground(CedarSkyTheme.navy.color.opacity(0.9), for: .tabBar)
                        .toolbarBackgroundVisibility(.visible, for: .tabBar)
                        .toolbarColorScheme(.dark, for: .tabBar)
                }
                Tab("Radar", systemImage: "scope") { Color.clear }
                Tab { Color.clear } label: { Label { Text("Consensus") } icon: { Image(uiImage: MindIcon.still(MindIcon.waves(nil))).renderingMode(.original) } }
                Tab("Marine", systemImage: "water.waves") { Color.clear }
                Tab("Places", systemImage: "mappin") { Color.clear }
            }
            .modifier(ForecastTabAppearance())
            .environment(\.nowOverride, sample.clock)
            let name = night ? "night" : "day"
            try await capture(tabs, window, name, wait: 3500) // the Certainty number has counted up
            if !night { try await capture(tabs.dynamicTypeSize(.accessibility2), window, "day-large-type") }
            try await capture(tabs, window, name + "-again") // the number does not count again
            let scroll = try XCTUnwrap(verticalScroll(window))
            scroll.setContentOffset(CGPoint(x: 0, y: night ? 570 : 530), animated: false)
            try await Task.sleep(for: .milliseconds(350))
            try save(window, name + "-hours-days")
            let bottom = scroll.contentSize.height - scroll.bounds.height + scroll.adjustedContentInset.bottom
            scroll.setContentOffset(CGPoint(x: 0, y: bottom), animated: false)
            try await Task.sleep(for: .milliseconds(350))
            try save(window, name + "-last-days")
            if !night {
                let settings = SettingsScreen(model: model, settings: AppSettings(defaults: .preview))
                try await capture(settings.environment(\.nowOverride, sample.clock), window, "settings")
            }
        }

        // SAMPLE model values, so Next 24 hours shows its strength rings.
        let rated = try XCTUnwrap(Bundle(for: Self.self)
            .url(forResource: "fixture-sample-agreement-kitimat-2026-11-28T0557Z", withExtension: "json"))
        let ratedForecast = try ForecastDecoder.decode(Data(contentsOf: rated))
        try await capture(NextDayCard(forecast: ratedForecast, now: ratedForecast.issuedAt).padding(16)
            .frame(maxWidth: .infinity, maxHeight: .infinity).background(CedarSkyTheme.navy.color).foregroundStyle(.white),
                          window, "next24-rings")

        try await capture(ScrollView {
            VStack(spacing: 0) {
                HourlyCard(forecast: ratedForecast, now: ratedForecast.issuedAt)
                ForecastCard(forecast: ratedForecast, expandedDay: .constant(2), now: ratedForecast.issuedAt, openConsensus: {})
            }.padding(16)
        }.background(CedarSkyTheme.navy.color).foregroundStyle(.white), window, "hours-and-days")

        let file = try XCTUnwrap(Bundle(for: Self.self).url(forResource: "fixture-kitimat-current-sample", withExtension: "json"))
        let forecast = try ForecastDecoder.decode(Data(contentsOf: file))
        let alerts = try XCTUnwrap(forecast.alerts)
        let sheet = AlertDetailSheet(event: alerts.events[0], alerts: alerts, now: forecast.issuedAt,
                                     timeZone: forecast.place.timeZone)
        try await capture(sheet, window, "warning")
    }

    @MainActor private func verticalScroll(_ view: UIView) -> UIScrollView? {
        if let scroll = view as? UIScrollView, scroll.contentSize.height > scroll.bounds.height + 400 { return scroll }
        for child in view.subviews {
            if let scroll = verticalScroll(child) { return scroll }
        }
        return nil
    }

    @MainActor private func capture(_ view: some View, _ window: UIWindow, _ name: String, wait: Int = 1200) async throws {
        window.rootViewController = UIHostingController(rootView: view)
        window.isHidden = false
        try await Task.sleep(for: .milliseconds(wait))
        try save(window, name)
    }

    @MainActor private func save(_ window: UIWindow, _ name: String) throws {
        let image = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
        }
        let attachment = XCTAttachment(data: try XCTUnwrap(image.pngData()), uniformTypeIdentifier: "public.png")
        attachment.name = "uij-" + name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
#endif
