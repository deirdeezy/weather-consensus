import Foundation
import Testing
@testable import WeatherConsensus

/// To-do #100 (owner decision 6 Dec 2026): Certainty and Agreement are capped at 99%.
/// Older cached files may still carry 100, so decoding caps both at 99.
@Suite("Percent cap at 99")
struct PercentCapTests {
    private static func decodeDay(certaintyJSON: String) throws -> PlaceForecast.Day {
        let json = """
        {
          "day": 1,
          "date": "2026-12-07",
          "high": 5.0,
          "low": 1.0,
          "precip_mm": 0.0,
          "precip_chance": 100,
          "certainty": \(certaintyJSON),
          "tier": "High",
          "weights": []
        }
        """
        return try JSONDecoder().decode(PlaceForecast.Day.self, from: Data(json.utf8))
    }

    private static func decodeSeries(stepH: Int, agreementJSON: String) throws -> ForecastSeries {
        let json = """
        {
          "step_h": \(stepH),
          "time": ["2026-12-06T00:00:00Z", "2026-12-06T01:00:00Z", "2026-12-06T02:00:00Z"],
          "agreement": \(agreementJSON)
        }
        """
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(ForecastSeries.self, from: Data(json.utf8))
    }

    @Test func dayCertaintyCapsAt99AndPreservesLowerAndNil() throws {
        #expect(PercentCap.max == 99)

        let capped = try Self.decodeDay(certaintyJSON: "100")
        #expect(capped.certainty == 99)
        #expect(capped.certaintyTier == .high)
        #expect(capped.precipChance == 100)

        let kept = try Self.decodeDay(certaintyJSON: "98")
        #expect(kept.certainty == 98)

        let missing = try Self.decodeDay(certaintyJSON: "null")
        #expect(missing.certainty == nil)
    }

    @Test func hourlyAndBlockAgreementCapAt99() throws {
        let hourly = try Self.decodeSeries(stepH: 1, agreementJSON: "[100, 64, null]")
        #expect(hourly.agreement == [99, 64, nil])
        #expect(hourly.entries.map(\.agreement) == [99, 64, nil])

        let blocks = try Self.decodeSeries(stepH: 3, agreementJSON: "[100, 64, null]")
        #expect(blocks.agreement == [99, 64, nil])
        #expect(blocks.entries.map(\.agreement) == [99, 64, nil])
    }
}
