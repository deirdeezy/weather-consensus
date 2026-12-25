import Foundation
import Testing
@testable import WeatherConsensus

/// A searched place's day against `tests/fixtures/region/days.json`, shared with the backend and the website.
struct PlaceDayTests {
    private struct Case: Decodable {
        let zone: String?
        let at: String
        let date: String
        let start: String
        let hours: Int
    }

    private static func cases() throws -> [Case] {
        let url = URL(filePath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .appending(path: "tests/fixtures/region/days.json")
        return try JSONDecoder().decode([Case].self, from: Data(contentsOf: url))
    }

    private static func unix(_ text: String) throws -> Int {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        let date = try #require(formatter.date(from: text.replacing("Z", with: ":00Z")), "Invalid ISO date: \(text)")
        return Int(date.timeIntervalSince1970)
    }

    @Test func everyPlaceHasItsOwnDay() throws {
        let cases = try Self.cases()
        #expect(cases.count >= 10)
        for item in cases {
            let zone = ClimateDay.zone(item.zone)
            let label = "\(item.zone ?? "no zone") at \(item.at)"
            let day = ClimateDay.date(at: try Self.unix(item.at), zone: zone)
            #expect(day.description == item.date, "\(label) date")
            #expect(ClimateDay.start(of: day, zone: zone) == (try Self.unix(item.start)), "\(label) start")
            #expect(ClimateDay.hours(of: day, zone: zone).count == item.hours, "\(label) hours")
        }
    }

    @Test func britishColumbiaKeepsTheClimateDay() {
        #expect(ClimateDay.zone("America/Vancouver") == nil)
        #expect(ClimateDay.zone(nil) == nil)
        #expect(ClimateDay.zone("Not/AZone") == nil)
    }
}
