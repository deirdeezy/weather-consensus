import AppKit
import Foundation
import SwiftUI
import Testing
@testable import WeatherConsensus

@MainActor
struct MacLinkTests {
    /// A widget pinned to another place opens it for viewing: Follow me and the saved place are unchanged (to-do #66).
    @Test func widgetLinkViewsWithoutChangingTheSavedChoice() throws {
        let store = try sampleTownStore()
        let defaults = linkDefaults()
        let places = PlaceSelection(defaults: defaults)
        places.select(.kitimat)
        defaults.set(true, forKey: "followWeather")
        let session = MacForecastSession(places: PlaceSelection(defaults: defaults), settings: AppSettings(defaults: defaults),
                                         model: .previewFixture(), defaults: defaults)
        #expect(session.open(WidgetRoute(placeID: "sample-town"), store: store))
        #expect(session.model.placeID == "sample-town")
        #expect(session.places.choice == .kitimat && session.places.following)
        let relaunched = PlaceSelection(defaults: defaults)
        #expect(relaunched.choice == .kitimat && relaunched.following)
        #expect(session.widgetPreferences.selected.id == "kitimat")
    }

    /// A legacy widget URL carrying `?alert=` still opens the place on Weather with its banner, and opens no sheet.
    @Test func legacyAlertURLOpensPlaceWithBannerAndNoAutoSheet() async throws {
        let store = makeTemporaryStore()
        var object = try Fixture.jsonObject()
        var place = try #require(object["place"] as? [String: Any])
        place["id"] = "sample-town"
        place["name"] = "Sample Town"
        object["place"] = place
        let now = try #require(ISO8601DateFormatter().date(from: "2026-11-30T18:20:00Z"))
        object["alerts"] = [
            "source": "Environment and Climate Change Canada",
            "credit": "Data Source: Environment and Climate Change Canada",
            "site_name": "Sample Town",
            "checked_at": "2026-11-30T17:56:00Z",
            "stale_after_minutes": 90,
            "stale": false,
            "check_verified": true,
            "events": [[
                "type": "warning", "priority": "high", "colour": "yellow",
                "description": "SAMPLE - YELLOW WARNING - RAINFALL",
                "issued_at": "2026-11-30T17:40:00Z",
                "expires_at": "2026-12-01T19:00:00Z",
                "url": "https://weather.gc.ca/warnings/report_e.html?bcrm30",
            ]],
        ] as [String: Any]
        try store.save(Fixture.encode(object), placeID: "sample-town")

        let defaults = linkDefaults()
        let session = MacForecastSession(places: PlaceSelection(defaults: defaults), settings: AppSettings(defaults: defaults),
                                         model: .previewFixture(), defaults: defaults)
        let legacyURL = try #require(URL(string: "weatherconsensus://forecast/sample-town?alert=SAMPLE%20-%20YELLOW%20WARNING%20-%20RAINFALL"))
        let route = try #require(WidgetRoute(legacyURL))
        #expect(session.open(route, store: store))
        #expect(session.model.placeID == "sample-town")
        let alerts = try #require(session.model.forecast?.alerts)
        #expect(AlertsSection.isShown(alerts, now: now))
        #expect(alerts.active(now: now).map(\.description) == ["SAMPLE - YELLOW WARNING - RAINFALL"])

        let host = NSHostingView(rootView: WeatherScreen(model: session.model).environment(\.nowOverride, now))
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 700),
                              styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        host.layoutSubtreeIfNeeded()
        try await Task.sleep(for: .milliseconds(150))
        #expect(window.attachedSheet == nil)
        #expect(window.sheets.isEmpty)
    }
}
