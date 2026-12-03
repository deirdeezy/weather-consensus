import Foundation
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
        #expect(session.open(WidgetRoute(placeID: "sample-town", eventID: nil), store: store))
        #expect(session.model.placeID == "sample-town")
        #expect(session.places.choice == .kitimat && session.places.following)
        let relaunched = PlaceSelection(defaults: defaults)
        #expect(relaunched.choice == .kitimat && relaunched.following)
        #expect(session.widgetPreferences.selected.id == "kitimat")
    }
}
