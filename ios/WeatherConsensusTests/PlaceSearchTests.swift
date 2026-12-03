import Foundation
import Testing
@testable import WeatherConsensus

struct PlaceSearchTests {
    @Test func requestContainsOnlyRoundedCoordinatesAndPublicModels() throws {
        let p = try #require(ForecastChoice.cell(name: "Private label", latitude: 54.32168, longitude: -130.31292))
        let url = try PointForecast.url(for: p)
        let q = try #require(URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems)
        #expect(url.host() == "api.open-meteo.com")
        #expect(q.first { $0.name == "latitude" }?.value == "54.32")
        #expect(q.first { $0.name == "longitude" }?.value == "-130.32")
        #expect(!url.absoluteString.contains("Private"))
        #expect(ForecastChoice.cell(name: "bad", latitude: .nan, longitude: 4) == nil)
        #expect(throws: LoadProblem.self) { try PointForecast.url(for: .kitimat) }
    }

    @Test func plainMeanUsesEachAvailableVariableAndHidesCertainty() throws {
        let data = Data("""
        {"timezone":"America/Vancouver","daily_units":{"temperature_2m_max_ecmwf_ifs":"°C","temperature_2m_max_jma_seamless":"°C","temperature_2m_min_ecmwf_ifs":"°C","precipitation_sum_jma_seamless":"mm"},"daily":{"time":["2026-11-28","2026-11-29","2026-11-30"],"temperature_2m_max_ecmwf_ifs":[0,4,null],"temperature_2m_max_jma_seamless":[0,8,7],"temperature_2m_min_ecmwf_ifs":[0,-1,null],"precipitation_sum_jma_seamless":[0,2,0]}}
        """.utf8)
        let p = try #require(ForecastChoice.cell(name: "Coast", latitude: 54.32, longitude: -130.32))
        let forecast = try PointForecast.decode(data, point: p)
        #expect(forecast.days.map(\.high) == [6, 7])
        #expect(forecast.days.map(\.low) == [-1, nil])
        #expect(forecast.days.map(\.precipChance) == [100, 0])
        #expect(forecast.days.allSatisfy { $0.certainty == nil && $0.tier == nil })
        #expect(forecast.place.consensusOnly && forecast.trackRecord == nil)
        #expect(forecast.days.first?.date.description == "2026-11-29")
    }

    /// To-do #58: Open-Meteo's forecast reply carries no run time (https://open-meteo.com/en/docs, read 3 Dec 2026), so
    /// the download time must never be shown as the data's time.
    @Test func pointForecastNeverClaimsTheDownloadTimeAsItsDataTime() throws {
        let data = Data("""
        {"timezone":"America/Vancouver","daily_units":{"temperature_2m_max_ecmwf_ifs":"°C"},"daily":{"time":["2026-11-28","2026-11-29"],"temperature_2m_max_ecmwf_ifs":[0,4]}}
        """.utf8)
        let p = try #require(ForecastChoice.cell(name: "Coast", latitude: 54.32, longitude: -130.32))
        let fetched = Date(timeIntervalSince1970: 1_796_306_400)
        let forecast = try PointForecast.decode(data, point: p, now: fetched)
        #expect(forecast.freshDataAt == nil && forecast.newestRunAt == nil)
        let freshness = Freshness(forecast: forecast, now: fetched.addingTimeInterval(600))
        #expect(!freshness.dataTimeKnown)
        #expect(freshness.updatedText != Freshness(forecast: try Fixture.forecast(), now: try Fixture.forecast().issuedAt).updatedText)
        #expect(!freshness.updatedText.hasPrefix("Updated"))
        #expect(freshness.headerText == freshness.updatedText)
        // Published files keep their own data time.
        #expect(Freshness(forecast: try Fixture.forecast(), now: .now).dataTimeKnown)
    }

    @MainActor @Test func manualChoicePersistsAndCanBeTurnedOff() throws {
        let suite = "place-tests-" + UUID().uuidString
        let defaults = try #require(UserDefaults(suiteName: suite))
        defer { defaults.removePersistentDomain(forName: suite) }
        let selection = PlaceSelection(defaults: defaults)
        #expect(!selection.following && selection.choice == .kitimat)
        let point = try #require(ForecastChoice.cell(name: "Town", latitude: 62.1, longitude: -121.5))
        selection.select(point)
        #expect(PlaceSelection(defaults: defaults).choice == point)
        selection.disable()
        #expect(!selection.following && PlaceSelection(defaults: defaults).choice == .kitimat)
    }
}
