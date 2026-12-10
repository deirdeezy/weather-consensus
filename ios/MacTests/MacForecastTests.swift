import Foundation
import Testing
import WidgetKit
@testable import WeatherConsensus

@MainActor
struct MacForecastTests {
    /// Marine is its own page beside Weather and Consensus, not part of a place (owner, to-do #74).
    @Test func marineIsItsOwnPage() {
        #expect(MacForecastPage.allCases == [.weather, .consensus, .marine])
        #expect(MacForecastPage.marine.rawValue == "Marine")
    }

    @Test func desktopFamiliesAndNoStationBeta() throws {
        #expect(Set(ForecastLayout.allCases.map(\.family)) ==
            Set([WidgetFamily.systemSmall, .systemMedium, .systemLarge, .systemExtraLarge, .systemExtraLargePortrait]))
        let lake = try ForecastDecoder.decode(AlertSafetyFixture.data())
        for layout in ForecastLayout.allCases {
            let entry = WidgetForecast(layout: layout, forecast: lake, place: .init(id: lake.place.id, name: lake.place.name),
                                       preferences: .init(), date: lake.issuedAt)
            #expect(entry.modelAverageBeta && !entry.age.isEmpty)
            #expect(entry.todayCertainty == nil && entry.days.allSatisfy { $0.certainty == nil })
            #expect(entry.alert == nil)
        }
    }

    @Test func macSearchFiltersPlacesAndOffersAppleMapsRow() throws {
        let places = PlaceSelection.preview()
        let empty = PlaceSearchState(places: places, query: "")
        #expect(empty.matches.count == 4)
        #expect(!empty.showsAppleMapsAction)
        #expect(!empty.showsNoLocalMatches)

        let partial = PlaceSearchState(places: places, query: "ter")
        #expect(partial.matches.map(\.placeID) == ["terrace"])
        #expect(partial.showsAppleMapsAction)
        #expect(!partial.showsNoLocalMatches)

        let distant = PlaceSearchState(places: places, query: "Prince Rupert")
        #expect(distant.matches.isEmpty)
        #expect(distant.showsAppleMapsAction)
        #expect(distant.showsNoLocalMatches)

        let town = try #require(ForecastChoice.cell(name: "Prince Rupert, BC", latitude: 54.3150, longitude: -130.3208))
        let withResults = PlaceSearchState(places: PlaceSelection.preview(towns: [town]), query: "Prince Rupert")
        #expect(withResults.matches.isEmpty)
        #expect(withResults.showsAppleMapsAction)
        #expect(!withResults.showsNoLocalMatches)
        #expect(withResults.towns == [town])
    }

    @Test func pointSelectionAndLocationOnMacSaveOnlyTheRoundedArea() throws {
        let suite = "mac-point-tests-" + UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }

        let places = PlaceSelection(defaults: defaults)
        let rawSelection = ForecastChoice(name: "Prince Rupert, BC", placeID: nil, latitude: 54.315678, longitude: -130.321234)
        let expectedTown = try #require(ForecastChoice.cell(name: "Prince Rupert, BC", latitude: 54.315678, longitude: -130.321234))
        places.select(rawSelection)
        #expect(places.choice == expectedTown)
        #expect(places.choice.latitude == 54.32 && places.choice.longitude == -130.32)

        let relaunched = PlaceSelection(defaults: defaults)
        #expect(relaunched.choice == expectedTown)
        let session = MacForecastSession(places: relaunched, settings: AppSettings(defaults: defaults), defaults: defaults)
        #expect(session.model.placeID == PlaceForecast.pointID)
        #expect(session.model.point == expectedTown)
        #expect(session.model.matches(expectedTown))
        #expect(session.widgetPreferences.selected.id == nil)

        // Nearby fix matches the catalogue place; distant fix falls back to a rounded-area point forecast.
        let local = try #require(ForecastChoice.cell(name: "SAMPLE", latitude: ForecastChoice.kitimat.latitude,
                                                    longitude: ForecastChoice.kitimat.longitude))
        #expect(places.nearbyPlace(for: local) == .kitimat)
        let farCell = try #require(ForecastChoice.cell(name: "SAMPLE", latitude: 54.315678, longitude: -130.321234))
        #expect(places.nearbyPlace(for: farCell) == nil)

        let matched = places.applyLocationFix(latitude: ForecastChoice.kitimat.latitude, longitude: ForecastChoice.kitimat.longitude)
        #expect(matched == .kitimat)
        #expect(places.locationNote == "Nearest forecast: Kitimat.")

        let fallback = try #require(places.applyLocationFix(latitude: 54.315678, longitude: -130.321234))
        let expectedHere = try #require(ForecastChoice.cell(name: String(localized: "Current location"),
                                                            latitude: 54.315678, longitude: -130.321234))
        #expect(fallback == expectedHere)
        #expect(PlaceSelection(defaults: defaults).choice == expectedHere)
        #expect(places.locationNote == "No forecast place near you yet. Showing the forecast for your area.")
        session.show(fallback)
        #expect(session.model.placeID == PlaceForecast.pointID)
        #expect(session.model.point == expectedHere)
    }

    @Test func savedPlaceChoicesSurviveRelaunchAndFeedTheWidget() {
        let places = PlaceSelection.preview()
        let defaults = UserDefaults.preview
        let model = ForecastScreenModel.previewFixture()
        func session() -> MacForecastSession {
            MacForecastSession(places: places, settings: AppSettings(defaults: defaults), model: model, defaults: defaults)
        }
        let app = session()
        app.toggleSaved("terrace")
        #expect(session().widgetPreferences.places.map(\.id) == ["kitimat", "terrace"])
        app.toggleSaved("kitimat")
        #expect(session().widgetPreferences.places.map(\.id) == ["terrace"])
        #expect(session().widgetPreferences.selected == .kitimat)
    }

    @Test func visibleWindowWakesAtPublicationBeforeTenMinutes() async throws {
        // The recorded file was issued at 04:07 UTC. The next hourly file is expected at 04:15.
        let file = try Fixture.forecast()
        let expected = RefreshPolicy.nextExpectedIssue(after: file.issuedAt)
        let clock = TestClock(expected.addingTimeInterval(-120))
        let store = makeTemporaryStore()
        try store.save(try Fixture.data(), placeID: file.place.id)
        let server = FakeServer()
        let model = ForecastScreenModel(placeID: file.place.id,
            loader: ForecastLoader(store: store) { _ in try await server.fetch() }, clock: { clock() })
        var waits: [Duration] = []
        await model.recheckWhileVisible(atPublishTime: true) { wait in
            waits.append(wait)
            if waits.count == 1 { clock.now = expected } else { throw CancellationError() }
        }
        #expect(waits == [.seconds(120), .seconds(600)])
        #expect(await server.calls == 1)
    }
}
