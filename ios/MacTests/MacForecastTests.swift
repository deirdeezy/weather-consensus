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

    @Test func locationOnlySelectsNearbyPublishedFiles() throws {
        let places = PlaceSelection.preview()
        let local = try #require(ForecastChoice.cell(name: "SAMPLE", latitude: ForecastChoice.kitimat.latitude,
                                                    longitude: ForecastChoice.kitimat.longitude))
        #expect(places.nearbyPublishedPlace(for: local) == .kitimat)
        let distant = try #require(ForecastChoice.cell(name: "SAMPLE", latitude: 0, longitude: 0))
        #expect(places.nearbyPublishedPlace(for: distant) == nil)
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
