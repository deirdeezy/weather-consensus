#if os(iOS)
import XCTest
import SwiftUI
@testable import WeatherConsensus

final class MarineRenderTests: XCTestCase {
    /// Capture the app's sheet and native controls through a UIKit host on the simulator.
    @MainActor func testCoastalScreens() async throws {
        let bytes = try MarineFixture.data()
        let d = try MarineForecast.decode(bytes, for: .douglasChannel)
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let store = MarineStore(directory: dir) { _ in bytes }
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.overrideUserInterfaceStyle = .dark
        defer { window.isHidden = true }
        for (section, name) in [(MarineSection.conditions, "conditions"), (.trip, "trip"), (.fishing, "fishing")] {
            let view = MarineView(area: .douglasChannel, placeID: "mk-bay-marina",
                                  style: SkyStyle(time: .day, weather: .cloudy), store: store,
                                  section: section, launch: d.published)
                .environment(\.nowOverride, d.published)
            let host = UIHostingController(rootView: view)
            window.rootViewController = host
            window.makeKeyAndVisible()
            try await Task.sleep(for: .milliseconds(350))
            host.view.layoutIfNeeded()
            attach(window, name: name)
        }
        let trip = TripWindow(launch: d.published, back: d.published.addingTimeInterval(12 * 3600))
        let sample = MarineCard(title: "Station tides") { SampleTideChart(trip: trip) }
            .padding().frame(maxWidth: .infinity, maxHeight: .infinity).background(SkyView(style: SkyStyle(time: .day, weather: nil))).environment(\.timeZone, CoastalArea.douglasChannel.zone)
        window.rootViewController = UIHostingController(rootView: sample)
        try await Task.sleep(for: .milliseconds(250))
        attach(window, name: "tide-sample")
    }

    @MainActor private func attach(_ window: UIWindow, name: String) {
        let view = window.rootViewController!.view!
        let result = UIGraphicsImageRenderer(bounds: view.bounds).image { _ in
            view.drawHierarchy(in: view.bounds, afterScreenUpdates: true)
        }
        let attachment = XCTAttachment(image: result)
        attachment.name = "marine-" + name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
#endif
