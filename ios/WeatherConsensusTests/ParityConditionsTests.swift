import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `PointConditions` / `SkyBreaks` and Python
/// `backend/wxc/hourly.py`, `backend/wxc/sky.py` and `backend/wxc/publish.py` (`add_beta`)
/// on saved multi-model Open-Meteo replies in `tests/fixtures/parity/`.
struct ParityConditionsTests {
    private static let snowShareTolerance = 0.01 + 1e-9

    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private struct FixtureMeta: Decodable {
        let lat: String
        let lon: String
        let issuedAt: String
        let runs: [String: Int]
        let timezone: String?
        let skyBreaksK: [String: Int]?

        enum CodingKeys: String, CodingKey {
            case lat, lon
            case issuedAt = "issued_at"
            case runs, timezone
            case skyBreaksK = "sky_breaks_k"
        }
    }

    private struct ExpectedDay: Decodable {
        let day: Int
        let date: String
        let condition: String?
        let snowShare: Double?
        let skyBreaks: Bool?

        enum CodingKeys: String, CodingKey {
            case day, date, condition
            case snowShare = "snow_share"
            case skyBreaks = "sky_breaks"
        }
    }

    private struct ExpectedSky: Decodable {
        let day: Int
        let date: String
        let daylitHours: [Int]
        let localDayHours: [String]
        let breaksN: Int
        let breaksUsed: Int

        enum CodingKeys: String, CodingKey {
            case day, date
            case daylitHours = "daylit_hours"
            case localDayHours = "local_day_hours"
            case breaksN = "breaks_n"
            case breaksUsed = "breaks_used"
        }
    }

    private struct ExpectedConditions: Decodable {
        let hourly: [String?]
        let blocks: [String?]?
        let today: String?
        let days: [ExpectedDay]
        let daysWithoutK: [ExpectedDay]
        let sky: [ExpectedSky]

        enum CodingKeys: String, CodingKey {
            case hourly, blocks, today, days
            case daysWithoutK = "days_without_k"
            case sky
        }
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

    private static func parseISODate(_ text: String) throws -> Date {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        return try #require(formatter.date(from: text), "Invalid ISO date: \(text)")
    }

    private static func expectSnowShareClose(_ actual: Double?, _ expected: Double?, context: String) {
        switch (actual, expected) {
        case (nil, nil):
            break
        case let (a?, e?):
            #expect(abs(a - e) <= Self.snowShareTolerance, "\(context): actual \(a) vs expected \(e)")
        default:
            Issue.record("\(context): null mismatch, actual \(String(describing: actual)) vs expected \(String(describing: expected))")
        }
    }

    @Test func conditionsAndSkyBreaksMatchPythonFixtures() throws {
        let replies = try Self.replyURLs()
        #expect(replies.count >= 3)

        let decoder = JSONDecoder()
        for replyURL in replies {
            let stem = replyURL.deletingPathExtension().lastPathComponent
            let metaURL = Self.parityDirectory.appending(path: "\(stem).meta.json")
            let expectedURL = Self.parityDirectory.appending(path: "\(stem).conditions.expected.json")

            let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
            let lat = try #require(Double(meta.lat), "Invalid lat: \(meta.lat)")
            let lon = try #require(Double(meta.lon), "Invalid lon: \(meta.lon)")
            let issuedAt = try Self.parseISODate(meta.issuedAt)
            let expected = try decoder.decode(ExpectedConditions.self, from: Data(contentsOf: expectedURL))

            let splitSources = try PointRequest.split(Data(contentsOf: replyURL))
            let days = PointDays.build(
                sources: splitSources,
                runs: meta.runs,
                issuedAt: issuedAt,
                latitude: lat,
                longitude: lon,
                skyBreaksK: meta.skyBreaksK,
                timezone: meta.timezone
            )
            let hourly = PointHourly.build(
                sources: splitSources, runs: meta.runs, issuedAt: issuedAt, days: days, timezone: meta.timezone
            )

            #expect(hourly.hourly.condition == expected.hourly, "\(stem) hourly condition")
            #expect(hourly.blocks?.condition == expected.blocks, "\(stem) blocks condition")
            #expect(hourly.today.condition == expected.today, "\(stem) today condition")

            #expect(days.days.count == expected.days.count, "\(stem) days count")
            for (actualDay, expectedDay) in zip(days.days, expected.days) {
                let ctx = "\(stem) day \(expectedDay.day) (\(expectedDay.date))"
                #expect(actualDay.condition == expectedDay.condition, "\(ctx) condition")
                Self.expectSnowShareClose(actualDay.snowShare, expectedDay.snowShare, context: "\(ctx) snow_share")
                #expect(actualDay.skyBreaks == expectedDay.skyBreaks, "\(ctx) sky_breaks")
            }

            let daysWithoutK = PointDays.build(
                sources: splitSources,
                runs: meta.runs,
                issuedAt: issuedAt,
                latitude: lat,
                longitude: lon,
                skyBreaksK: nil,
                timezone: meta.timezone
            )
            for (actualDay, expectedDay) in zip(daysWithoutK.days, expected.daysWithoutK) {
                let ctx = "\(stem) no-k day \(expectedDay.day) (\(expectedDay.date))"
                #expect(actualDay.condition == expectedDay.condition, "\(ctx) condition")
                Self.expectSnowShareClose(actualDay.snowShare, expectedDay.snowShare, context: "\(ctx) snow_share")
                #expect(actualDay.skyBreaks == nil, "\(ctx) sky_breaks must be nil when k is nil")
                #expect(expectedDay.skyBreaks == nil, "\(ctx) expected sky_breaks must be nil when k is nil")
            }

            let hourlySources = PointConditions.loadHourlySources(
                sources: splitSources,
                runs: meta.runs,
                issuedAt: issuedAt
            )
            let cloudBySource = Dictionary(uniqueKeysWithValues: hourlySources.map { ($0.id, $0.cloud) })
            for skyRow in expected.sky {
                let ctx = "\(stem) sky day \(skyRow.day) (\(skyRow.date))"
                let actualDaylit = SkyBreaks.daylitHours(lat: lat, lon: lon, day: skyRow.date)
                #expect(actualDaylit == skyRow.daylitHours, "\(ctx) daylit_hours")

                let actualLocal = SkyBreaks.localDayTimes(
                    lat: lat, lon: lon, day: skyRow.date, zone: ClimateDay.zone(meta.timezone)
                )
                    .map(SkyBreaks.hourKey)
                #expect(actualLocal == skyRow.localDayHours, "\(ctx) local_day_hours")

                let counts = SkyBreaks.breaksCount(
                    cloudBySource: cloudBySource,
                    day: skyRow.date,
                    lat: lat,
                    lon: lon,
                    zone: ClimateDay.zone(meta.timezone)
                )
                #expect(counts.n == skyRow.breaksN, "\(ctx) breaksCount.n")
                #expect(counts.used == skyRow.breaksUsed, "\(ctx) breaksCount.used")
            }
        }
    }

    @Test func skyBreaksRulesAndNilK() {
        #expect(SkyBreaks.sunnyBreaks(condition: "cloudy", n: 2, used: 5, k: 2) == true)
        #expect(SkyBreaks.sunnyBreaks(condition: "cloudy", n: 1, used: 9, k: 2) == false)
        #expect(SkyBreaks.sunnyBreaks(condition: "cloudy", n: 4, used: 4, k: 2) == false)
        #expect(SkyBreaks.sunnyBreaks(condition: "partly", n: 5, used: 9, k: 2) == false)
        #expect(SkyBreaks.sunnyBreaks(condition: "snow", n: 5, used: 9, k: 2) == false)
        #expect(SkyBreaks.sunnyBreaks(condition: "cloudy", n: 9, used: 9, k: nil) == false)

        #expect(SkyBreaks.showsBreaks(70.0) == true)
        #expect(SkyBreaks.showsBreaks(70.1) == false)
        #expect(SkyBreaks.showsBreaks(nil) == nil)
        #expect(SkyBreaks.medianOf([10.0, nil, 30.0]) == 20.0)
        #expect(SkyBreaks.medianOf([nil, nil]) == nil)
    }

    @Test func phaseAndConditionEdgeCases() {
        #expect(PointConditions.phaseFromShare(0.8) == "snow")
        #expect(PointConditions.phaseFromShare(0.2) == "rain")
        #expect(PointConditions.phaseFromShare(0.5) == "mixed")
        #expect(PointConditions.phaseFromShare(nil, temp: 0.0) == "snow")
        #expect(PointConditions.phaseFromShare(nil, temp: 2.0) == "rain")
        #expect(PointConditions.phaseFromShare(nil, temp: 1.0) == "mixed")
        #expect(PointConditions.phaseFromShare(nil, temp: nil) == nil)

        #expect(PointConditions.skyClass(29.9) == "clear")
        #expect(PointConditions.skyClass(30.0) == "partly")
        #expect(PointConditions.skyClass(70.0) == "partly")
        #expect(PointConditions.skyClass(70.1) == "cloudy")
        #expect(PointConditions.skyClass(nil) == nil)

        #expect(PointConditions.conditionOf(chance: 0.5, snowShare: 0.9, temp: 5.0, cloud: 10.0) == "snow")
        #expect(PointConditions.conditionOf(chance: 0.49, snowShare: 0.9, temp: -5.0, cloud: 10.0) == "clear")
        #expect(PointConditions.conditionOf(chance: nil, snowShare: nil, temp: nil, cloud: nil) == nil)
        #expect(PointConditions.conditionOf(chance: nil, snowShare: nil, temp: nil, cloud: 80.0) == "cloudy")
    }
}
