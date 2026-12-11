import CoreTransferable
import Foundation
import SwiftUI
import Testing
import UniformTypeIdentifiers
@testable import WeatherConsensus

@Suite("Forecast share image")
struct ShareImageTests {
    @Test func rowsComeFromDays1To7() throws {
        let forecast = try Fixture.forecast()
        let rows = ForecastShareText.days(from: forecast)
        #expect(rows.count == 7)
        #expect(rows.map(\.day) == [1, 2, 3, 4, 5, 6, 7])
    }

    @Test func rowsKeepFewerDaysWhenFileHasFewer() throws {
        var object = try Fixture.jsonObject()
        let allDays = try #require(object["days"] as? [[String: Any]])
        object["days"] = Array(allDays.prefix(3))
        let shortForecast = try ForecastDecoder.decode(Fixture.encode(object))
        let shortRows = ForecastShareText.days(from: shortForecast)
        #expect(shortRows.count == 3)
        #expect(shortRows.map(\.day) == [1, 2, 3])

        object["days"] = []
        let emptyForecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(ForecastShareText.days(from: emptyForecast).isEmpty)
    }

    @Test func dryBelowOneMillimetreAndAmountFromOneMillimetre() throws {
        let date = try #require(LocalDate("2026-12-11"))
        func day(precipMM: Double?, condition: String? = "rain") -> PlaceForecast.Day {
            PlaceForecast.Day(day: 1, date: date, high: 6, low: 1,
                              precipMM: precipMM, precipChance: 40,
                              certainty: 82, tier: "High", weights: [],
                              conditionRaw: condition)
        }

        for mm in [0.0, 0.2, 0.9, 0.99] {
            let amount = ForecastShareText.precipitation(day(precipMM: mm), unit: .millimetres)
            #expect(amount.kind == .dry, "Expected Dry for \(mm)\u{00A0}mm")
            #expect(amount.text == "Dry")
        }

        let oneMM = ForecastShareText.precipitation(day(precipMM: 1.0), unit: .millimetres)
        #expect(oneMM.kind == .rain)
        #expect(oneMM.text == "1\u{00A0}mm")
        #expect(UnitSpacingTests.offenders(in: oneMM.text).isEmpty)

        let oneMMImperial = ForecastShareText.precipitation(day(precipMM: 1.0), unit: .inches)
        #expect(oneMMImperial.kind == .rain)
        #expect(oneMMImperial.text == "0.04\u{00A0}in")

        let fiveMM = ForecastShareText.precipitation(day(precipMM: 5.2), unit: .millimetres)
        #expect(fiveMM.kind == .rain)
        #expect(fiveMM.text == "5\u{00A0}mm")

        let unknown = ForecastShareText.precipitation(day(precipMM: nil), unit: .millimetres)
        #expect(unknown.kind == .unknown)
        #expect(unknown.text == ValueText.missing)
    }

    @Test func creditLineIssuedTimeAndStringsArePresent() throws {
        #expect(ForecastShareText.creditLine == "Weather data by Open-Meteo.com")
        #expect(ForecastShareText.previewTitle(for: "Kitimat") == "Kitimat forecast")

        let issuedAt = try #require(ISO8601DateFormatter().date(from: "2026-12-10T22:17:00Z"))
        let zone = try #require(TimeZone(identifier: "America/Vancouver"))
        let issued = ForecastShareText.issuedLine(issuedAt, timeZone: zone, locale: Locale(identifier: "en_CA"))
        #expect(issued.hasPrefix("Issued "))
        #expect(issued.contains("10"))
        #expect(issued.contains("17"))

        let url = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appending(path: "WeatherConsensus/Localizable.xcstrings")
        let catalog = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let keys = Set(try #require(catalog["strings"] as? [String: Any]).keys)
        for key in ["Next 7 days", "Share forecast", "%@ forecast", "Issued %@, %@",
                    "Weather Consensus", "Weather data by Open-Meteo.com"] {
            #expect(keys.contains(key), "Missing String Catalog key: \(key)")
        }
    }

    @MainActor
    @Test func rendererReturnsNonEmptyImage() async throws {
        let forecast = try Fixture.forecast()
        let image = try #require(ForecastShareRenderer.render(forecast: forecast, units: .metric,
                                                              now: forecast.issuedAt))
        #expect(image.size.width > 0)
        #expect(image.size.height > 0)

        let png = try #require(ForecastShareRenderer.pngData(for: image))
        #expect(!png.isEmpty)

        let shareItem = ForecastShareImage(forecast: forecast, units: .metric,
                                           now: forecast.issuedAt, livingSky: true)
        let exported = try await shareItem.exported(as: .png)
        #expect(!exported.isEmpty)
    }
}
