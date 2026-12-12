import Foundation
import Testing
@testable import WeatherConsensus

struct PointCreditTests {
    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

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

    @Test func decodedPointDocumentCarriesUkmoCreditOnlyWhenUkmoValuesAreUsed() throws {
        let issuedAt = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!

        let withUkmoReply = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        let withUkmoDoc = try PointDocument.build(
            replyData: withUkmoReply,
            name: "Smithers",
            latitude: 54.78,
            longitude: -127.17,
            issuedAt: issuedAt
        )
        let forecastWithUkmo = try ForecastDecoder.decode(withUkmoDoc)
        #expect(forecastWithUkmo.credits == [Self.openMeteoCredit, Self.ukmoCredit])

        let withoutUkmoReply = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-missing-model.json"))
        let withoutUkmoDoc = try PointDocument.build(
            replyData: withoutUkmoReply,
            name: "Smithers",
            latitude: 54.78,
            longitude: -127.17,
            issuedAt: issuedAt
        )
        let forecastWithoutUkmo = try ForecastDecoder.decode(withoutUkmoDoc)
        #expect(forecastWithoutUkmo.credits == [Self.openMeteoCredit, Self.changesCredit])
    }
}
