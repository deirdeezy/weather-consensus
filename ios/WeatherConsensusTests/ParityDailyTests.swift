import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `ClimateDay` and Python `backend/wxc/daily.py`
/// on saved multi-model Open-Meteo replies in `tests/fixtures/parity/`.
struct ParityDailyTests {
    private static let tolerance = 0.05

    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private struct ExpectedModes: Decodable {
        let `default`: [ExpectedDaily]
        let hourEnding: [ExpectedDaily]

        enum CodingKeys: String, CodingKey {
            case `default`
            case hourEnding = "hour_ending"
        }
    }

    private struct FixtureMeta: Decodable {
        let timezone: String?
    }

    private struct ExpectedDaily: Decodable {
        let date: String
        let tmax: Double?
        let tmin: Double?
        let pcp: Double?
    }

    private static func replyURLs() throws -> [URL] {
        let items = try FileManager.default.contentsOfDirectory(
            at: parityDirectory,
            includingPropertiesForKeys: nil
        )
        return items
            .filter { url in
                let name = url.lastPathComponent
                return name.hasSuffix(".json")
                    && !name.hasSuffix(".meta.json")
                    && !name.hasSuffix(".expected.json")
            }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    }

    private static func expectClose(_ actual: Double?, _ expected: Double?, context: String) {
        switch (actual, expected) {
        case (nil, nil):
            break
        case let (a?, e?):
            #expect(abs(a - e) <= tolerance, "\(context): actual \(a) vs expected \(e)")
        default:
            Issue.record("\(context): null mismatch, actual \(String(describing: actual)) vs expected \(String(describing: expected))")
        }
    }

    @Test func climateDayMatchesPythonFixtures() throws {
        let replies = try Self.replyURLs()
        #expect(replies.count >= 3)

        let decoder = JSONDecoder()
        for replyURL in replies {
            let stem = replyURL.deletingPathExtension().lastPathComponent
            let expectedURL = Self.parityDirectory.appending(path: "\(stem).daily.expected.json")

            let actualSources = try PointRequest.split(Data(contentsOf: replyURL))
            let metaURL = Self.parityDirectory.appending(path: "\(stem).meta.json")
            let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
            let expectedBySource = try decoder.decode(
                [String: ExpectedModes].self,
                from: Data(contentsOf: expectedURL)
            )
            #expect(Set(actualSources.keys) == Set(expectedBySource.keys), "Source set mismatch for \(stem)")

            for (sourceID, expectedModes) in expectedBySource {
                let series = try #require(actualSources[sourceID], "Missing source \(sourceID) in \(stem)")
                let temp = try #require(series.values["temperature_2m"], "Missing temp for \(stem)/\(sourceID)")
                let precip = series.values["precipitation"]

                let modes: [(Bool, String, [ExpectedDaily])] = [
                    (false, "default", expectedModes.default),
                    (true, "hour_ending", expectedModes.hourEnding),
                ]
                for (hourEnding, modeName, expectedRows) in modes {
                    let actualRows = ClimateDay.daily(
                        time: series.time,
                        temp: temp,
                        precip: precip,
                        hourEndingRain: hourEnding,
                        zone: ClimateDay.zone(meta.timezone)
                    )
                    #expect(
                        actualRows.map(\.date) == expectedRows.map(\.date),
                        "Dates mismatch for \(stem)/\(sourceID)/\(modeName)"
                    )
                    for (actual, expected) in zip(actualRows, expectedRows) {
                        let base = "\(stem)/\(sourceID)/\(modeName)/\(expected.date)"
                        Self.expectClose(actual.tmax, expected.tmax, context: "\(base) tmax")
                        Self.expectClose(actual.tmin, expected.tmin, context: "\(base) tmin")
                        Self.expectClose(actual.pcp, expected.pcp, context: "\(base) pcp")
                    }
                }
            }
        }
    }

    @Test func gappyFixtureThresholdAndBoundaryDays() throws {
        let replyURL = Self.parityDirectory.appending(path: "smithers-gappy.json")
        let sources = try PointRequest.split(Data(contentsOf: replyURL))
        let ecmwf = try #require(sources["ecmwf_ifs"])
        let temp = try #require(ecmwf.values["temperature_2m"])
        let precip = ecmwf.values["precipitation"]

        for hourEnding in [false, true] {
            let rows = ClimateDay.daily(time: ecmwf.time, temp: temp, precip: precip, hourEndingRain: hourEnding)
            let byDate = Dictionary(uniqueKeysWithValues: rows.map { ($0.date, $0) })

            let day2 = try #require(byDate["2026-12-12"])
            #expect(day2.tmax == nil)
            #expect(day2.tmin == nil)
            #expect(day2.pcp == nil)

            let day3 = try #require(byDate["2026-12-13"])
            #expect(day3.tmax != nil)
            #expect(day3.tmin != nil)
            #expect(day3.pcp != nil)

            let lastDay = try #require(rows.last)
            #expect(lastDay.date == "2026-12-26")
            #expect(lastDay.tmax == nil)
            #expect(lastDay.tmin == nil)
            #expect(lastDay.pcp == nil)

            if hourEnding {
                let firstDay = try #require(rows.first)
                #expect(firstDay.date == "2026-12-10")
                #expect(firstDay.tmax == nil)
                #expect(firstDay.tmin == nil)
                #expect(firstDay.pcp == nil)
            }
        }
    }
}
