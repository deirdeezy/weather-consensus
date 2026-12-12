import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `PointDocument` and Python `backend/wxc/publish.py` (`build()` plain path)
/// on saved multi-model Open-Meteo replies in `tests/fixtures/parity/`.
struct ParityDocumentTests {
    private static let tempTolerance = 0.05 + 1e-9
    private static let windTolerance = 0.1 + 1e-9
    private static let weightTolerance = 0.001
    private static let snowShareTolerance = 0.01 + 1e-9
    private static let precipTolerance = 0.1 + 1e-9
    private static let dirToleranceDeg = 1

    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private struct FixtureMeta: Decodable {
        let name: String?
        let lat: String
        let lon: String
        let timezone: String?
        let issuedAt: String
        let runs: [String: Int]
        let skyBreaksK: [String: Int]?

        enum CodingKeys: String, CodingKey {
            case name, lat, lon, timezone
            case issuedAt = "issued_at"
            case runs
            case skyBreaksK = "sky_breaks_k"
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

    private static func isBool(_ value: Any) -> Bool {
        guard let num = value as? NSNumber else { return false }
        return CFGetTypeID(num) == CFBooleanGetTypeID()
    }

    private static func tolerance(for path: String) -> Double {
        if path.contains(".weights[") && path.hasSuffix(".weight") {
            return weightTolerance
        }
        if path.hasSuffix(".snow_share") {
            return snowShareTolerance
        }
        if path.contains("precip_mm") || path.hasSuffix("precip_rest_mm") {
            return precipTolerance
        }
        if path.contains(".wind_kmh[") {
            return windTolerance
        }
        if path.contains("hourly.temp[")
            || path.contains("hourly.feels_like[")
            || path.contains("hourly.by_source.")
            || path.contains("blocks.temp[")
            || path.contains("blocks.feels_like[")
            || path.contains("blocks.by_source.")
            || path == "today.high"
            || path == "today.low"
        {
            return tempTolerance
        }
        return 1e-9
    }

    private static func compareJSON(_ actual: Any, _ expected: Any, path: String) {
        if actual is NSNull && expected is NSNull {
            return
        }
        if isBool(actual) || isBool(expected) {
            guard isBool(actual), isBool(expected),
                  let a = actual as? Bool, let e = expected as? Bool
            else {
                Issue.record("\(path): bool type mismatch, actual \(actual) vs expected \(expected)")
                return
            }
            #expect(a == e, "\(path): actual \(a) vs expected \(e)")
            return
        }
        if let a = actual as? String, let e = expected as? String {
            #expect(a == e, "\(path): actual \(a) vs expected \(e)")
            return
        }
        if let a = actual as? NSNumber, let e = expected as? NSNumber {
            if path.contains(".wind_dir_deg[") {
                let raw = abs(a.intValue - e.intValue) % 360
                let circular = min(raw, 360 - raw)
                #expect(circular <= dirToleranceDeg, "\(path): actual \(a) vs expected \(e)")
            } else {
                let tol = tolerance(for: path)
                #expect(abs(a.doubleValue - e.doubleValue) <= tol, "\(path): actual \(a) vs expected \(e) (tol \(tol))")
            }
            return
        }
        if let a = actual as? [Any], let e = expected as? [Any] {
            #expect(a.count == e.count, "\(path): array length \(a.count) vs \(e.count)")
            for i in 0..<min(a.count, e.count) {
                compareJSON(a[i], e[i], path: "\(path)[\(i)]")
            }
            return
        }
        if let a = actual as? [String: Any], let e = expected as? [String: Any] {
            let aKeys = Set(a.keys)
            let eKeys = Set(e.keys)
            #expect(aKeys == eKeys, "\(path): keys mismatch, missing \(eKeys.subtracting(aKeys).sorted()), extra \(aKeys.subtracting(eKeys).sorted())")
            for key in eKeys.intersection(aKeys).sorted() {
                let childPath = path.isEmpty ? key : "\(path).\(key)"
                if childPath == "credits" {
                    continue
                }
                compareJSON(a[key]!, e[key]!, path: childPath)
            }
            return
        }
        Issue.record("\(path): type mismatch, actual \(type(of: actual)) (\(actual)) vs expected \(type(of: expected)) (\(expected))")
    }

    @Test func fullDocumentMatchesPythonFixturesKeyForKeyAndDecodes() throws {
        let replies = try Self.replyURLs()
        #expect(replies.count >= 3)

        let decoder = JSONDecoder()
        for replyURL in replies {
            let stem = replyURL.deletingPathExtension().lastPathComponent
            let metaURL = Self.parityDirectory.appending(path: "\(stem).meta.json")
            let expectedURL = Self.parityDirectory.appending(path: "\(stem).document.expected.json")

            let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
            let lat = try #require(Double(meta.lat), "Invalid lat: \(meta.lat)")
            let lon = try #require(Double(meta.lon), "Invalid lon: \(meta.lon)")
            let issuedAt = try Self.parseISODate(meta.issuedAt)

            let replyData = try Data(contentsOf: replyURL)
            let swiftData = try PointDocument.build(
                replyData: replyData,
                id: PlaceForecast.pointID,
                name: meta.name ?? "Smithers",
                latitude: lat,
                longitude: lon,
                timezone: meta.timezone ?? "America/Vancouver",
                runs: meta.runs,
                issuedAt: issuedAt,
                fetchedAt: issuedAt,
                skyBreaksK: meta.skyBreaksK
            )

            let actualObj = try JSONSerialization.jsonObject(with: swiftData)
            let expectedObj = try JSONSerialization.jsonObject(with: Data(contentsOf: expectedURL))
            Self.compareJSON(actualObj, expectedObj, path: "")

            // Decode with the app's existing ForecastDecoder and check contract guarantees.
            let decoded = try ForecastDecoder.decode(swiftData)
            #expect(decoded.schemaVersion == 1, "\(stem) schema_version")
            #expect(decoded.place.id == PlaceForecast.pointID, "\(stem) place.id")
            #expect(decoded.place.consensusOnly, "\(stem) consensus_only")
            #expect(decoded.place.truthStation == nil, "\(stem) truth_station")
            #expect(decoded.days.count == 14, "\(stem) 14 days")
            #expect(decoded.days.allSatisfy { $0.certainty == nil && $0.tier == nil }, "\(stem) no certainty")
            #expect(decoded.hourly?.time.count == 48, "\(stem) 48 hours")
            #expect(decoded.blocks?.time.count == 16, "\(stem) 16 blocks")
            #expect(decoded.today != nil, "\(stem) today block")
            #expect(decoded.now == nil, "\(stem) no now block")
            #expect(decoded.alerts == nil, "\(stem) no alerts")
            #expect(decoded.trackRecord == nil, "\(stem) no track record")

            // Credits: Open-Meteo CC BY 4.0 + conditional UKMO CC BY-SA 4.0, no "blend" wording.
            #expect(decoded.credits.count == 2, "\(stem) credits count")
            #expect(decoded.credits[0].text == "Weather data by Open-Meteo.com")
            #expect(decoded.credits[0].licence == "CC BY 4.0")
            let hasUkmo = decoded.sources.contains { $0.id == "ukmo_seamless" }
            #expect(decoded.credits[1].licence == (hasUkmo ? "CC BY-SA 4.0" : "CC BY 4.0"), "\(stem) ukmo credit")
            #expect(decoded.credits.allSatisfy { !$0.text.localizedCaseInsensitiveContains("blend") }, "\(stem) no blend wording")
        }
    }

    @Test func metaURLAndFallbackRunsNeverMarkFailedModelsLate() {
        #expect(PointForecast.metaURL(path: "ecmwf_ifs").absoluteString == "https://api.open-meteo.com/data/ecmwf_ifs/static/meta.json")
        for source in PointRequest.sources {
            let paths = PointForecast.metaPaths[source.id] ?? []
            #expect(!paths.isEmpty, "metaPaths missing for \(source.id)")
        }

        let now = Date(timeIntervalSince1970: 1_797_000_000)
        // Partial failure: failed models inherit newest succeeded run, so nothing becomes late.
        let partial = PointForecast.resolveRuns(["ecmwf_ifs": 1_796_947_200], now: now)
        #expect(partial.count == PointRequest.sources.count)
        #expect(partial["gfs_seamless"] == 1_796_947_200)
        #expect(partial["ecmwf_ifs"] == 1_796_947_200)

        // Total failure: all models fall back to now, so nothing is late.
        let allFailed = PointForecast.resolveRuns([:], now: now)
        #expect(allFailed.count == PointRequest.sources.count)
        #expect(allFailed.values.allSatisfy { $0 == 1_797_000_000 })
    }
}
