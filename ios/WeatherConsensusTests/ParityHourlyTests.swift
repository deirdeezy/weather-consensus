import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `PointHourly` and Python `backend/wxc/hourly.py` (`build()` with `hr.PLAIN`)
/// on saved multi-model Open-Meteo replies in `tests/fixtures/parity/`.
struct ParityHourlyTests {
    private static let tempTolerance = 0.05 + 1e-9
    private static let windTolerance = 0.1 + 1e-9
    private static let dirToleranceDeg = 1
    /// Precipitation values are rounded to 1 decimal (0.1 mm). On exact `.x5` decimal boundaries, a 1-ULP
    /// (~1e-15) floating-point summation difference between Python (`sum` over equal-weight products or
    /// multi-hour block/day sums) and Swift can flip banker's rounding by one 0.1 mm step, as in `ParityDaysTests`.
    private static let precipRoundingStepTolerance = 0.1 + 1e-9

    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private struct FixtureMeta: Decodable {
        let issuedAt: String
        let runs: [String: Int]
        let timezone: String?

        enum CodingKeys: String, CodingKey {
            case issuedAt = "issued_at"
            case runs, timezone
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

    private static func expectDoubleClose(
        _ actual: Double?,
        _ expected: Double?,
        tolerance: Double,
        context: String
    ) {
        switch (actual, expected) {
        case (nil, nil):
            break
        case let (a?, e?):
            #expect(abs(a - e) <= tolerance, "\(context): actual \(a) vs expected \(e)")
        default:
            Issue.record("\(context): null mismatch, actual \(String(describing: actual)) vs expected \(String(describing: expected))")
        }
    }

    private static func expectDirClose(_ actual: Int?, _ expected: Int?, context: String) {
        switch (actual, expected) {
        case (nil, nil):
            break
        case let (a?, e?):
            let raw = abs(a - e) % 360
            let circular = min(raw, 360 - raw)
            #expect(circular <= Self.dirToleranceDeg, "\(context): actual \(a) vs expected \(e) (diff \(circular) deg)")
        default:
            Issue.record("\(context): null mismatch, actual \(String(describing: actual)) vs expected \(String(describing: expected))")
        }
    }

    private static func expectSeriesMatch(
        _ actual: PointHourly.Series,
        _ expected: PointHourly.Series,
        context: String
    ) {
        #expect(actual.from == expected.from, "\(context) from")
        #expect(actual.stepH == expected.stepH, "\(context) step_h")
        #expect(actual.method == expected.method, "\(context) method")
        #expect(actual.verified == expected.verified, "\(context) verified")
        #expect(actual.time == expected.time, "\(context) time")
        #expect(actual.condition == expected.condition, "\(context) condition")
        #expect(actual.precipChance == expected.precipChance, "\(context) precip_chance")
        #expect(actual.cloudPct == expected.cloudPct, "\(context) cloud_pct")
        #expect(actual.agreement == expected.agreement, "\(context) agreement")

        let count = expected.time.count
        #expect(actual.temp.count == count, "\(context) temp count")
        #expect(actual.feelsLike.count == count, "\(context) feels_like count")
        #expect(actual.precipMM.count == count, "\(context) precip_mm count")
        #expect(actual.windKMH.count == count, "\(context) wind_kmh count")
        #expect(actual.windDirDeg.count == count, "\(context) wind_dir_deg count")

        for i in 0..<count {
            let t = expected.time[i]
            expectDoubleClose(actual.temp[i], expected.temp[i], tolerance: tempTolerance, context: "\(context)[\(t)] temp")
            expectDoubleClose(actual.feelsLike[i], expected.feelsLike[i], tolerance: tempTolerance, context: "\(context)[\(t)] feels_like")
            expectDoubleClose(actual.precipMM[i], expected.precipMM[i], tolerance: precipRoundingStepTolerance, context: "\(context)[\(t)] precip_mm")
            expectDoubleClose(actual.windKMH[i], expected.windKMH[i], tolerance: windTolerance, context: "\(context)[\(t)] wind_kmh")
            expectDirClose(actual.windDirDeg[i], expected.windDirDeg[i], context: "\(context)[\(t)] wind_dir_deg")
        }

        let actualIDs = actual.bySource.keys.sorted()
        let expectedIDs = expected.bySource.keys.sorted()
        #expect(actualIDs == expectedIDs, "\(context) by_source keys")

        for id in expectedIDs {
            guard let aCols = actual.bySource[id], let eCols = expected.bySource[id] else { continue }
            #expect(aCols.temp.count == eCols.temp.count, "\(context) by_source/\(id) temp count")
            #expect(aCols.precipMM.count == eCols.precipMM.count, "\(context) by_source/\(id) precip_mm count")
            for i in 0..<eCols.temp.count {
                let t = expected.time[i]
                expectDoubleClose(aCols.temp[i], eCols.temp[i], tolerance: tempTolerance, context: "\(context) by_source/\(id)[\(t)] temp")
                expectDoubleClose(aCols.precipMM[i], eCols.precipMM[i], tolerance: precipRoundingStepTolerance, context: "\(context) by_source/\(id)[\(t)] precip_mm")
            }
        }
    }

    @Test func pointHourlyMatchesPythonFixtures() throws {
        let replies = try Self.replyURLs()
        #expect(replies.count >= 3)

        let decoder = JSONDecoder()
        for replyURL in replies {
            let stem = replyURL.deletingPathExtension().lastPathComponent
            let metaURL = Self.parityDirectory.appending(path: "\(stem).meta.json")
            let expectedURL = Self.parityDirectory.appending(path: "\(stem).hourly.expected.json")

            let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
            let issuedAt = try Self.parseISODate(meta.issuedAt)
            let expected = try decoder.decode(PointHourly.Result.self, from: Data(contentsOf: expectedURL))

            let splitSources = try PointRequest.split(Data(contentsOf: replyURL))
            let days = PointDays.build(
                sources: splitSources, runs: meta.runs, issuedAt: issuedAt, timezone: meta.timezone
            )
            let actual = PointHourly.build(
                sources: splitSources, runs: meta.runs, issuedAt: issuedAt, days: days, timezone: meta.timezone
            )

            #expect(actual.hourly.time.count == PointHourly.hours, "\(stem) hourly count")
            Self.expectSeriesMatch(actual.hourly, expected.hourly, context: "\(stem) hourly")

            let actualBlocks = try #require(actual.blocks, "\(stem) blocks missing")
            let expectedBlocks = try #require(expected.blocks, "\(stem) expected blocks missing")
            #expect(actualBlocks.time.count == (PointHourly.blocksToHours - PointHourly.hours) / PointHourly.blockHours, "\(stem) blocks count")
            Self.expectSeriesMatch(actualBlocks, expectedBlocks, context: "\(stem) blocks")

            let at = actual.today
            let et = expected.today
            #expect(at.date == et.date, "\(stem) today date")
            #expect(at.hours == et.hours, "\(stem) today hours")
            Self.expectDoubleClose(at.high, et.high, tolerance: Self.tempTolerance, context: "\(stem) today high")
            Self.expectDoubleClose(at.low, et.low, tolerance: Self.tempTolerance, context: "\(stem) today low")
            #expect(at.highFrom == et.highFrom, "\(stem) today high_from")
            #expect(at.lowFrom == et.lowFrom, "\(stem) today low_from")
            #expect(at.precipSoFarMM == nil, "\(stem) today precip_so_far_mm must be nil")
            #expect(at.precipSoFarMM == et.precipSoFarMM, "\(stem) today precip_so_far_mm")
            Self.expectDoubleClose(at.precipRestMM, et.precipRestMM, tolerance: Self.precipRoundingStepTolerance, context: "\(stem) today precip_rest_mm")
            Self.expectDoubleClose(at.precipMM, et.precipMM, tolerance: Self.precipRoundingStepTolerance, context: "\(stem) today precip_mm")
            #expect(at.precipChanceRest == et.precipChanceRest, "\(stem) today precip_chance_rest")
            #expect(at.condition == et.condition, "\(stem) today condition")
            #expect(at.verified == et.verified, "\(stem) today verified")
        }
    }

    @Test func missingModelFixtureDropsSourcesFromBySource() throws {
        let replyURL = Self.parityDirectory.appending(path: "smithers-missing-model.json")
        let metaURL = Self.parityDirectory.appending(path: "smithers-missing-model.meta.json")

        let decoder = JSONDecoder()
        let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
        let issuedAt = try Self.parseISODate(meta.issuedAt)

        let splitSources = try PointRequest.split(Data(contentsOf: replyURL))
        let days = PointDays.build(
                sources: splitSources, runs: meta.runs, issuedAt: issuedAt, timezone: meta.timezone
            )
        let result = PointHourly.build(
                sources: splitSources, runs: meta.runs, issuedAt: issuedAt, days: days, timezone: meta.timezone
            )

        let expectedPresent = [
            "cma_grapes_global",
            "ecmwf_ifs",
            "gem_seamless",
            "gfs_seamless",
            "icon_seamless",
            "meteofrance_seamless",
        ]
        for (label, series) in [("hourly", result.hourly), ("blocks", try #require(result.blocks))] {
            let ids = series.bySource.keys.sorted()
            for dropped in ["ecmwf_aifs025_single", "ukmo_seamless", "jma_seamless"] {
                #expect(!ids.contains(dropped), "\(dropped) must be absent from \(label) by_source")
            }
            #expect(ids == expectedPresent, "\(label) by_source ids")
        }
    }

    @Test func feelsLikeAndVectorDirFormulas() {
        let wc = PointHourly.feelsLike(t: -5.0, windKMH: 20.0, rh: 70.0)
        #expect(wc != nil && abs(wc! - (-11.55140381207343)) < 1e-6)
        // Owner, 30 Nov 2026: wind chill from 10 °C down. Same number as wxc.hourly.feels_like.
        let edge = PointHourly.feelsLike(t: 10.0, windKMH: 5.0, rh: 50.0)
        #expect(edge != nil && abs(edge! - 9.755115709161835) < 1e-6)
        let hx = PointHourly.feelsLike(t: 30.0, windKMH: 10.0, rh: 70.0)
        #expect(hx != nil && abs(hx! - 41.21748180480476) < 1e-6)
        #expect(PointHourly.feelsLike(t: 25.0, windKMH: 10.0, rh: 10.0) == 25.0)

        // Circular vector wind direction mean across 0/360 boundary.
        #expect(PointHourly.vectorDir(dirs: [350.0, 10.0], speeds: [10.0, 10.0]) == 0)
        #expect(PointHourly.vectorDir(dirs: [90.0, 270.0], speeds: [10.0, 10.0]) == nil)
    }
}
