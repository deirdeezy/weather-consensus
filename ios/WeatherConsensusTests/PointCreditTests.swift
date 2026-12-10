import Foundation
import Testing
@testable import WeatherConsensus

struct PointCreditTests {
    private static let openMeteoCredit = PlaceForecast.Credit(
        text: "Weather data by Open-Meteo.com",
        licence: "CC BY 4.0",
        url: "https://open-meteo.com/",
        licenceURL: "https://creativecommons.org/licenses/by/4.0/"
    )

    private static let ukmoCredit = PlaceForecast.Credit(
        text: "Point forecasts average Open-Meteo model data in this app. Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0.",
        licence: "CC BY-SA 4.0",
        url: "https://open-meteo.com/en/docs/ukmo-api",
        licenceURL: "https://creativecommons.org/licenses/by-sa/4.0/"
    )

    private static let changesCredit = PlaceForecast.Credit(
        text: "Point forecasts average Open-Meteo model data in this app.",
        licence: "CC BY 4.0",
        url: "https://open-meteo.com/",
        licenceURL: "https://creativecommons.org/licenses/by/4.0/"
    )

    @Test func creditsIncludeShareAlikeWhenUkmoIsUsed() {
        let credits = PointForecast.credits(for: ["ecmwf_ifs", "ukmo_seamless"])
        #expect(credits.count == 2)
        #expect(credits[0] == Self.openMeteoCredit)
        #expect(credits[1] == Self.ukmoCredit)
    }

    @Test func creditsUseCCBYWhenUkmoIsNotUsed() {
        let credits = PointForecast.credits(for: ["ecmwf_ifs", "jma_seamless"])
        #expect(credits.count == 2)
        #expect(credits[0] == Self.openMeteoCredit)
        #expect(credits[1] == Self.changesCredit)
    }

    @Test func decodedPointForecastCarriesUkmoCreditOnlyWhenUkmoValuesAreUsed() throws {
        let point = try #require(ForecastChoice.cell(name: "Coast", latitude: 54.32, longitude: -130.32))

        let withUkmo = Data("""
        {"timezone":"America/Vancouver","daily_units":{"temperature_2m_max_ecmwf_ifs":"°C","temperature_2m_max_ukmo_seamless":"°C"},"daily":{"time":["2026-11-28","2026-11-29"],"temperature_2m_max_ecmwf_ifs":[0,4],"temperature_2m_max_ukmo_seamless":[0,6]}}
        """.utf8)
        let forecastWithUkmo = try PointForecast.decode(withUkmo, point: point)
        #expect(forecastWithUkmo.credits == [Self.openMeteoCredit, Self.ukmoCredit])

        let withoutUkmo = Data("""
        {"timezone":"America/Vancouver","daily_units":{"temperature_2m_max_ecmwf_ifs":"°C","temperature_2m_max_ukmo_seamless":"°C"},"daily":{"time":["2026-11-28","2026-11-29"],"temperature_2m_max_ecmwf_ifs":[0,4],"temperature_2m_max_ukmo_seamless":[0,null]}}
        """.utf8)
        let forecastWithoutUkmo = try PointForecast.decode(withoutUkmo, point: point)
        #expect(forecastWithoutUkmo.credits == [Self.openMeteoCredit, Self.changesCredit])
    }
}
