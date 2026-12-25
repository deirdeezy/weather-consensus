import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `PointDays` and Python `backend/wxc/publish.py` (`build()` unverified path)
/// on saved multi-model Open-Meteo replies in `tests/fixtures/parity/`.
struct ParityDaysTests {
    private static let weightTolerance = 0.001
    /// `ClimateDay.daily` sums 24 hourly precip values with a plain loop; pandas `groupby().sum()` sums in
    /// its own order (checked 11 Dec 2026: neither plain, Kahan nor fsum reproduces it bit for bit). On exact `.x5` decimal boundaries (e.g. 4.35, 0.85), a 1-ULP (~1e-15)
    /// difference flips 1-decimal banker's rounding by 0.1 mm.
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

    private static func expectPrecipClose(_ actual: Double?, _ expected: Double?, context: String) {
        switch (actual, expected) {
        case (nil, nil):
            break
        case let (a?, e?):
            #expect(
                abs(a - e) <= Self.precipRoundingStepTolerance,
                "\(context): actual \(a) vs expected \(e)"
            )
        default:
            Issue.record("\(context): null mismatch, actual \(String(describing: actual)) vs expected \(String(describing: expected))")
        }
    }

    @Test func pointDaysMatchesPythonFixtures() throws {
        let replies = try Self.replyURLs()
        #expect(replies.count >= 3)

        let decoder = JSONDecoder()
        for replyURL in replies {
            let stem = replyURL.deletingPathExtension().lastPathComponent
            let metaURL = Self.parityDirectory.appending(path: "\(stem).meta.json")
            let expectedURL = Self.parityDirectory.appending(path: "\(stem).days.expected.json")

            let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
            let issuedAt = try Self.parseISODate(meta.issuedAt)
            let expected = try decoder.decode(PointDays.Result.self, from: Data(contentsOf: expectedURL))

            let splitSources = try PointRequest.split(Data(contentsOf: replyURL))
            let actual = PointDays.build(sources: splitSources, runs: meta.runs, issuedAt: issuedAt, timezone: meta.timezone)

            #expect(actual.newestRunAt == expected.newestRunAt, "newest_run_at mismatch for \(stem)")
            #expect(actual.sources == expected.sources, "sources mismatch for \(stem)")
            #expect(actual.days.count == expected.days.count, "day count mismatch for \(stem)")

            for (actualDay, expectedDay) in zip(actual.days, expected.days) {
                let ctx = "\(stem) day \(expectedDay.day) (\(expectedDay.date))"
                #expect(actualDay.day == expectedDay.day, "\(ctx) day index")
                #expect(actualDay.date == expectedDay.date, "\(ctx) date")
                #expect(actualDay.high == expectedDay.high, "\(ctx) high")
                #expect(actualDay.low == expectedDay.low, "\(ctx) low")
                Self.expectPrecipClose(actualDay.precipMM, expectedDay.precipMM, context: "\(ctx) precip_mm")
                #expect(actualDay.precipChance == expectedDay.precipChance, "\(ctx) precip_chance")
                #expect(actualDay.certainty == nil, "\(ctx) certainty must be nil")
                #expect(actualDay.tier == nil, "\(ctx) tier must be nil")
                #expect(actualDay.certainty == expectedDay.certainty, "\(ctx) certainty")
                #expect(actualDay.tier == expectedDay.tier, "\(ctx) tier")
                #expect(actualDay.sourceCounts == expectedDay.sourceCounts, "\(ctx) source_counts")
                #expect(
                    actualDay.weights.map(\.id) == expectedDay.weights.map(\.id),
                    "\(ctx) weight ids"
                )
                for (aw, ew) in zip(actualDay.weights, expectedDay.weights) {
                    #expect(
                        abs(aw.weight - ew.weight) <= Self.weightTolerance,
                        "\(ctx) weight for \(ew.id): actual \(aw.weight) vs expected \(ew.weight)"
                    )
                }
                #expect(
                    actualDay.bySource.map(\.id) == expectedDay.bySource.map(\.id),
                    "\(ctx) by_source ids"
                )
                for (actualSrc, expectedSrc) in zip(actualDay.bySource, expectedDay.bySource) {
                    let srcCtx = "\(ctx) by_source/\(expectedSrc.id)"
                    #expect(actualSrc.high == expectedSrc.high, "\(srcCtx) high")
                    #expect(actualSrc.low == expectedSrc.low, "\(srcCtx) low")
                    Self.expectPrecipClose(actualSrc.precipMM, expectedSrc.precipMM, context: "\(srcCtx) precip_mm")
                }
            }
        }
    }

    @Test func missingModelFixtureDropsLateMissingAndNullSources() throws {
        let replyURL = Self.parityDirectory.appending(path: "smithers-missing-model.json")
        let metaURL = Self.parityDirectory.appending(path: "smithers-missing-model.meta.json")

        let decoder = JSONDecoder()
        let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
        let issuedAt = try Self.parseISODate(meta.issuedAt)

        let splitSources = try PointRequest.split(Data(contentsOf: replyURL))
        let result = PointDays.build(sources: splitSources, runs: meta.runs, issuedAt: issuedAt, timezone: meta.timezone)

        let sourceIDs = result.sources.map(\.id)
        for dropped in ["ecmwf_aifs025_single", "ukmo_seamless", "jma_seamless"] {
            #expect(!sourceIDs.contains(dropped), "\(dropped) must be absent from sources")
            for day in result.days {
                #expect(!day.weights.map(\.id).contains(dropped), "\(dropped) must be absent from day \(day.day) weights")
                #expect(!day.bySource.map(\.id).contains(dropped), "\(dropped) must be absent from day \(day.day) by_source")
            }
        }
        #expect(sourceIDs == [
            "ecmwf_ifs",
            "gfs_seamless",
            "gem_seamless",
            "icon_seamless",
            "cma_grapes_global",
            "meteofrance_seamless",
        ])
    }
}
