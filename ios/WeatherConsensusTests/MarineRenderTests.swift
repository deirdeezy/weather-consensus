#if os(iOS)
import XCTest
import SwiftUI
@testable import WeatherConsensus

/// Screenshots of the Marine tab (to-do #74) from the recorded 3 Dec 2026 Douglas Channel file, at the device's full
/// pixel scale: the top of the tab, every section in light and dark, the details sheet and the
/// cases the fixture does not hold (a SAMPLE warning, a check that is not current, a stale buoy).
final class MarineRenderTests: XCTestCase {
    @MainActor func testMarineSections() async throws {
        let bytes = try MarineFixture.data()
        let d = try MarineForecast.decode(bytes, for: .douglasChannel)
        let now = d.published
        let area = CoastalArea.douglasChannel
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let store = MarineStore(directory: dir) { _ in bytes }
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        defer { window.isHidden = true }
        let width = scene.screen.bounds.width

        // Saturday 10 AM to 6 PM local: the fixture's windiest stretch, so the planner shows its levels.
        let launch = try XCTUnwrap(ISO8601DateFormatter().date(from: "2026-12-05T18:00:00Z"))
        let back = launch.addingTimeInterval(8 * 3600)
        let hours = d.hours(at: now)
        let warned = try MarineForecast.decode(MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]
            o["events"] = [["location": "Douglas Channel", "name": "SAMPLE gale warning", "status": "in effect"]]
            root["official"] = o
        }, for: area)
        // Gust cautions: a light buoy wind with gale-force gusts (changed copy), and Saturday's model hours.
        let gusty = try MarineForecast.decode(MarineFixture.changed { root in
            var b = root["buoy"] as! [String: Any]
            b["gustMS"] = 18.0
            root["buoy"] = b
        }, for: area)
        let saturday = hours.filter { $0.time >= launch.addingTimeInterval(3 * 3600) }
        let sections: [(String, AnyView)] = [
            ("right-now-gusty", AnyView(MarineNowCard(area: area, buoy: gusty.buoy, now: now))),
            ("next-hours-saturday", AnyView(MarineHoursCard(area: area, doc: d, hours: saturday,
                                                            now: launch.addingTimeInterval(3 * 3600)))),
            ("right-now", AnyView(MarineNowCard(area: area, buoy: d.buoy, now: now))),
            ("eccc-forecast", AnyView(MarineOfficialCard(area: area, bulletin: d.official, now: now))),
            ("next-hours", AnyView(MarineHoursCard(area: area, doc: d, hours: hours, now: now))),
            ("next-days", AnyView(MarineDaysCard(area: area, hours: hours, now: now))),
            ("trip", AnyView(MarineTripCard(area: area, doc: d, now: now,
                                            launch: .constant(launch), back: .constant(back)))),
            ("tides", AnyView(MarineTideCard(area: area, launch: launch, back: back))),
            ("fishing", AnyView(MarineFishingCard(area: area, buoy: d.buoy, day: launch, now: now))),
            ("warning-sample", AnyView(MarineWarning(area: area, bulletin: warned.official, now: now))),
            ("warning-not-checked", AnyView(MarineWarning(area: area, bulletin: d.official,
                                                           now: try XCTUnwrap(d.official).checked.addingTimeInterval(5401)))),
            ("buoy-stale", AnyView(MarineNowCard(area: area, buoy: d.buoy, now: now.addingTimeInterval(4 * 3600)))),
        ]
        for scheme in [UIUserInterfaceStyle.light, .dark] {
            window.overrideUserInterfaceStyle = scheme
            let suffix = scheme == .dark ? "dark" : "light"
            for (name, view) in sections {
                try await capture(view, in: window, width: width, now: now, name: "\(name)-\(suffix)")
            }
            // The top of the tab as it opens, at the screen's own size.
            let screen = MarineScreen(store: store).environment(\.nowOverride, now)
            try await capture(AnyView(screen), in: window, width: width, now: now, name: "tab-top-\(suffix)",
                              height: scene.screen.bounds.height)
        }
        // Large Dynamic Type is checked on the simulator with its own text size setting (`-marineSection`), since
        // an environment override here does not reach every control.
        try await capture(AnyView(MarineDetailsSheet(area: area, doc: d, now: now)), in: window, width: width, now: now,
                          name: "details-sheet", height: scene.screen.bounds.height)
    }

    /// Sky behind the card, the page's padding, and a window sized to the content (or to `height`).
    @MainActor private func capture(_ view: AnyView, in window: UIWindow, width: CGFloat, now: Date, name: String,
                                    height: CGFloat? = nil) async throws {
        let framed: AnyView = height == nil
            ? AnyView(view.padding(16).frame(width: width).background(SkyView(style: SkyStyle(time: .day, weather: nil))))
            : AnyView(view.frame(width: width, height: height))
        let content = framed
            .environment(\.timeZone, CoastalArea.douglasChannel.zone)
            .environment(\.nowOverride, now)
            .environment(\.locale, Locale(identifier: "en_CA"))
        let host = UIHostingController(rootView: content)
        let size = height.map { CGSize(width: width, height: $0) }
            ?? host.sizeThatFits(in: CGSize(width: width, height: .greatestFiniteMagnitude))
        window.frame = CGRect(origin: .zero, size: size)
        window.rootViewController = host
        window.makeKeyAndVisible()
        try await Task.sleep(for: .milliseconds(450))
        host.view.frame = window.bounds
        host.view.layoutIfNeeded()
        let image = UIGraphicsImageRenderer(bounds: host.view.bounds).image { _ in
            host.view.drawHierarchy(in: host.view.bounds, afterScreenUpdates: true)
        }
        let attachment = XCTAttachment(image: image)
        attachment.name = "marine-" + name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
#endif
