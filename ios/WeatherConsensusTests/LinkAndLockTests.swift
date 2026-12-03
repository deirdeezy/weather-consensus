import Darwin
import Foundation
import Testing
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
        let link = try #require(ForecastChoice.linked(WidgetRoute(placeID: "sample-town", eventID: nil), store: store))
        #expect(link.choice.placeID == "sample-town" && link.saved.place.id == "sample-town")
        let relaunched = PlaceSelection(defaults: defaults)
        #expect(relaunched.choice == .kitimat && relaunched.following)
        #expect(ForecastChoice.linked(WidgetRoute(placeID: "nowhere", eventID: nil), store: store) == nil)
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
