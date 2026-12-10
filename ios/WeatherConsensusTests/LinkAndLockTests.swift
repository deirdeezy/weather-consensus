import Darwin
import Foundation
import SwiftUI
import Testing
#if os(iOS)
import UIKit
#endif
@testable import WeatherConsensus

/// A real fixture file renamed to a second place, so a link can point away from the saved place.
func sampleTownStore() throws -> ForecastStore {
    var object = try Fixture.jsonObject()
    var place = try #require(object["place"] as? [String: Any])
    place["id"] = "sample-town"
    place["name"] = "Sample Town"
    object["place"] = place
    let store = makeTemporaryStore()
    try store.save(Fixture.encode(object), placeID: "sample-town")
    return store
}

func linkDefaults() -> UserDefaults {
    let suite = "link-tests-\(UUID().uuidString)"
    let defaults = UserDefaults(suiteName: suite)!
    defaults.removePersistentDomain(forName: suite)
    return defaults
}

@Suite("Widget links view a place only (to-do #66)")
@MainActor
struct WidgetLinkViewOnlyTests {
    @Test func linkNamesTheSavedFileAndLeavesTheChoiceAlone() throws {
        let store = try sampleTownStore()
        let defaults = linkDefaults()
        let places = PlaceSelection(defaults: defaults)
        places.select(.kitimat)
        defaults.set(true, forKey: "followWeather")      // Follow me on, as saved by the app
        let link = try #require(ForecastChoice.linked(WidgetRoute(placeID: "sample-town"), store: store))
        #expect(link.choice.placeID == "sample-town" && link.saved.place.id == "sample-town")
        let relaunched = PlaceSelection(defaults: defaults)
        #expect(relaunched.choice == .kitimat && relaunched.following)
        #expect(ForecastChoice.linked(WidgetRoute(placeID: "nowhere"), store: store) == nil)
    }

    @Test func legacyAlertURLOpensPlaceWithBannerAndNoAutoSheet() async throws {
        let store = makeTemporaryStore()
        var object = try Fixture.jsonObject()
        var place = try #require(object["place"] as? [String: Any])
        place["id"] = "sample-town"
        place["name"] = "Sample Town"
        object["place"] = place
        let issued = try #require(ISO8601DateFormatter().date(from: "2026-11-30T17:40:00Z"))
        let now = issued.addingTimeInterval(40 * 60)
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
        let data = try Fixture.encode(object)
        try store.save(data, placeID: "sample-town")

        let legacyURL = try #require(URL(string: "weatherconsensus://forecast/sample-town?alert=SAMPLE%20-%20YELLOW%20WARNING%20-%20RAINFALL"))
        let route = try #require(WidgetRoute(legacyURL))
        #expect(route == WidgetRoute(placeID: "sample-town"))
        #expect(route.url?.query == nil)

        let link = try #require(ForecastChoice.linked(route, store: store))
        #expect(link.choice.placeID == "sample-town")
        let alerts = try #require(link.saved.alerts)
        #expect(AlertsSection.isShown(alerts, now: now))
        #expect(alerts.active(now: now).map(\.description) == ["SAMPLE - YELLOW WARNING - RAINFALL"])

        #if os(iOS)
        let loader = ForecastLoader(store: store) { _ in data }
        let model = ForecastScreenModel(placeID: "sample-town", forecast: link.saved, loader: loader, backtest: nil)
        let screen = WeatherScreen(model: model).environment(\.nowOverride, now)
        let host = UIHostingController(rootView: screen)
        if let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first {
            let window = UIWindow(windowScene: scene)
            defer { window.isHidden = true }
            window.rootViewController = host
            window.makeKeyAndVisible()
            host.view.layoutIfNeeded()
            try await Task.sleep(for: .milliseconds(150))
            #expect(host.presentedViewController == nil)
        }
        #endif
    }
}

@Suite("Store lock wait stays off the main thread (to-do #66)")
struct StoreLockTests {
    @MainActor
    @Test func waitingForTheOtherProcessDoesNotBlockMainAndOlderNeverWins() async throws {
        let store = makeTemporaryStore()
        try store.save(Fixture.data(issuedHoursLater: 2), placeID: "kitimat")
        let fd = open(store.directory.path, O_RDONLY | O_DIRECTORY)   // stands in for the widget process
        #expect(fd >= 0)
        defer { close(fd) }
        #expect(flock(fd, LOCK_EX) == 0)
        let older = try Fixture.data()
        let forecast = try Fixture.forecast()
        let pending = Task { try? await store.acceptInBackground(older, forecast: forecast) }
        // If the wait ran here, the main actor would be stuck and this sleep would never finish.
        try await Task.sleep(for: .milliseconds(150))
        flock(fd, LOCK_UN)
        let outcome = try #require(await pending.value)
        let issued = forecast.issuedAt.addingTimeInterval(7200)
        #expect(!outcome.changed && outcome.result.origin == .savedCopy)
        #expect(store.savedForecast(placeID: "kitimat")?.issuedAt == issued)
    }
}
