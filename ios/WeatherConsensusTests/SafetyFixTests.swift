import Foundation
import Testing
@testable import WeatherConsensus

private func utc(_ text: String) -> Date { ISO8601DateFormatter().date(from: text)! }

/// Late, missing or far-away data must never pass for the current weather, and a newer saved file must reach the screen.
/// Values are SAMPLE edits of the saved fixtures.
@MainActor
@Suite("Safety fixes, December 2026")
struct SafetyFixTests {
    /// Samoa, Tonga and Kiritimati keep dates a day ahead of their longitude.
    @Test(arguments: [("Apia", -13.83, -171.76, "Pacific/Apia"), ("Nuku'alofa", -21.14, -175.2, "Pacific/Tongatapu"),
                      ("Kiritimati", 1.87, -157.43, "Pacific/Kiritimati"), ("Suva", -18.14, 178.44, "Pacific/Fiji"),
                      ("Kitimat", 54.05, -128.63, "America/Vancouver")])
    func sunTimesFallOnTheLocalDay(name: String, latitude: Double, longitude: Double, zone: String) throws {
        let timeZone = try #require(TimeZone(identifier: zone))
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        for (year, month, day) in [(2026, 12, 24), (2026, 12, 31), (2027, 1, 1), (2027, 3, 14)] {
            let noon = try #require(calendar.date(from: DateComponents(year: year, month: month, day: day, hour: 12)))
            let sun = SolarTimes(date: noon, latitude: latitude, longitude: longitude, timeZone: timeZone)
            guard case let .normal(sunrise, sunset) = sun.kind else { Issue.record("\(name): no sunrise"); continue }
            #expect(calendar.isDate(sunrise, inSameDayAs: noon), "\(name)")
            #expect(calendar.isDate(sunset, inSameDayAs: noon), "\(name)")
            #expect(sunrise < noon && noon < sunset, "\(name)")
        }
    }

    @Test func aWidgetWithUnder24HoursLeftMakesNo24HourClaim() throws {
        var object = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        var hourly = try #require(object["hourly"] as? [String: Any])
        let count = try #require(hourly["time"] as? [String]).count
        hourly["precip_mm"] = Array(repeating: 0.0, count: count)
        object["hourly"] = hourly
        let file = try ForecastDecoder.decode(Fixture.encode(object))
        let last = try #require(file.hourly?.entries.last?.time)
        func entry(hoursLeft: Int) -> WidgetForecast {
            WidgetForecast(layout: .medium, forecast: file, place: WidgetPlace(id: file.place.id, name: file.place.name),
                           preferences: .init(), date: last.addingTimeInterval(TimeInterval(1 - hoursLeft) * 3600))
        }
        #expect(entry(hoursLeft: 24).rain24hMM == 0)
        for hours in [23, 3, 1] {
            #expect(entry(hoursLeft: hours).rain24hMM == nil)
            #expect(entry(hoursLeft: hours).rain24hText == nil)
            #expect(entry(hoursLeft: hours).rain24hSpoken == nil)
        }
    }

    #if !os(macOS)
    /// The Home Screen sizes say "+1 more"; the one-line Lock Screen size left the second warning out.
    @Test func theInlineWidgetSaysMoreWarningsAreInEffect() throws {
        var file = try BlendFixture.forecast()
        let now = file.issuedAt
        func event(_ colour: String, _ text: String) -> EcccAlerts.Event {
            EcccAlerts.Event(type: "warning", priority: "high", colour: colour, description: text,
                             issuedAt: now.addingTimeInterval(-600), expiresAt: now.addingTimeInterval(3600), url: nil)
        }
        func line(_ events: [EcccAlerts.Event]) -> String {
            file.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
                                     pageURL: nil, checkedAt: now, staleAfterMinutes: 90, events: events)
            return WidgetForecast(layout: .inline, forecast: file, place: WidgetPlace(id: "kitimat", name: "Kitimat"),
                                  preferences: .init(), date: now).inlineText
        }
        let wind = event("orange", "SAMPLE - ORANGE WARNING - WIND"), snow = event("yellow", "SAMPLE - YELLOW WARNING - SNOWFALL")
        #expect(line([wind]).hasSuffix("SAMPLE - ORANGE WARNING - WIND"))
        #expect(line([snow, wind]).hasSuffix("SAMPLE - ORANGE WARNING - WIND · " + WidgetForecast.extraAlertsText(1)))
    }
    #endif

    /// The widget or a warning push saves a newer file while the screen still shows the one before it.
    @Test func aNewerSavedFileReachesAnOpenScreenBeforeTheNextDownload() async throws {
        let issued = try Fixture.forecast().issuedAt
        let store = makeTemporaryStore()
        let server = FakeServer()
        let clock = TestClock(issued.addingTimeInterval(60))
        let model = ForecastScreenModel(placeID: "kitimat", loader: ForecastLoader(store: store) { _ in try await server.fetch() },
                                        clock: { clock() })
        await model.refreshIfDue()
        #expect(await server.calls == 1)
        #expect(model.forecast?.issuedAt == issued)

        try store.save(Fixture.data(issuedHoursLater: 1), placeID: "kitimat")
        clock.now = clock.now.addingTimeInterval(30)     // under the one-minute gap: no download
        await model.refreshIfDue()
        #expect(await server.calls == 1)
        #expect(model.forecast?.issuedAt == issued.addingTimeInterval(3600))

        try store.save(Fixture.data(), placeID: "kitimat")   // an older saved file never replaces it
        await model.refreshIfDue()
        #expect(model.forecast?.issuedAt == issued.addingTimeInterval(3600))
    }

    /// Storage full: the first marine file could not be saved, then the network drops.
    @Test func aMarineWarningSurvivesAFailedRefreshWhenNothingCouldBeSaved() async throws {
        let folder = URL.temporaryDirectory.appending(path: UUID().uuidString)
        try Data().write(to: folder)                     // a file where the folder should be: every save fails
        defer { try? FileManager.default.removeItem(at: folder) }
        let bytes = try MarineFixture.changed { file in
            var official = file["official"] as! [String: Any]
            official["events"] = [["name": "SAMPLE - GALE WARNING", "location": "Douglas Channel", "status": "IN EFFECT"]]
            file["official"] = official
        }
        actor Network {
            var online = true
            func drop() { online = false }
            func fetch(_ bytes: Data) throws -> Data {
                guard online else { throw URLError(.notConnectedToInternet) }
                return bytes
            }
        }
        let network = Network()
        let store = MarineStore(directory: folder, retryPause: .zero) { _ in try await network.fetch(bytes) }
        let first = await store.load(.douglasChannel)
        #expect(first.0?.official?.events.count == 1 && !first.cached)
        await network.drop()
        let second = await store.load(.douglasChannel)
        #expect(second.cached)
        #expect(second.0?.official?.events.first?.name == "SAMPLE - GALE WARNING")
    }

    /// As on the web: with equal counts, the condition that comes first in the part.
    @Test func aTiedDayPartTakesItsFirstCondition() {
        let start = utc("2026-12-24T20:00:00Z")
        let sky: [WeatherCondition] = [.clear, .partly, .cloudy]
        for _ in 0..<20 {
            for first in sky {
                for second in sky where second != first {
                    let hours = (0..<6).map { i in
                        ForecastHour(time: start.addingTimeInterval(Double(i) * 3600), hours: 1,
                                     condition: i < 3 ? first : second, temp: 1, feelsLike: nil, precipChance: 0,
                                     precipMM: 0, windKMH: nil)
                    }
                    #expect(DayPart(id: "SAMPLE", slot: 2, hours: hours).condition == first)
                }
            }
        }
    }

    /// The station list covers BC only. A searched town elsewhere must not get a BC station's reading as "now".
    @Test(arguments: [("London", 51.51, -0.13), ("Apia", -13.83, -171.76), ("Yellowknife", 62.45, -114.37), ("Toronto", 43.65, -79.38)])
    func aTownOutsideBCGetsNoBCStation(name: String, latitude: Double, longitude: Double) async throws {
        let loader = try stations()
        #expect(await loader.nearest(to: latitude, longitude: longitude) == nil, "\(name)")
    }

    @Test(arguments: [(54.78, -127.17), (48.43, -123.37), (59.99, -133.0), (49.0, -114.5)])
    func aPlaceInBCStillGetsTheNearestStationAtAnyDistance(latitude: Double, longitude: Double) async throws {
        let match = await (try stations()).nearest(to: latitude, longitude: longitude)
        #expect(match?.station.id == "SAMPLE1")
    }

    private func stations() throws -> NearestStation.Loader {
        let station = NearestStation.Station(id: "SAMPLE1", name: "SAMPLE STATION", lat: 54.82, lon: -127.19,
                                             elevationM: 520, network: "CA")
        let data = try JSONEncoder().encode(NearestStation.StationList(version: 1, source: nil, fetchedAt: nil, stations: [station]))
        return NearestStation.Loader(store: makeTemporaryStore()) { _ in data }
    }
}
