import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `PointRequest` and Python `backend/wxc/openmeteo.py`
/// on saved multi-model Open-Meteo replies in `tests/fixtures/parity/`.
struct ParityRequestTests {
    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private struct FixtureMeta: Decodable {
        let lat: String
        let lon: String
        let issueDate: String
        let timezone: String?

        enum CodingKeys: String, CodingKey {
            case lat
            case lon, timezone
            case issueDate = "issue_date"
        }
    }

    private struct ExpectedFile: Decodable {
        let url: String
        let sources: [String: ExpectedSeries]
    }

    private struct ExpectedSeries: Decodable {
        let time: [String]
        let values: [String: [Double?]]

        private struct DynamicKey: CodingKey {
            let stringValue: String
            let intValue: Int? = nil

            init?(stringValue: String) { self.stringValue = stringValue }
            init?(intValue: Int) { nil }
        }

        init(from decoder: any Decoder) throws {
            let container = try decoder.container(keyedBy: DynamicKey.self)
            let timeKey = DynamicKey(stringValue: "time")!
            self.time = try container.decode([String].self, forKey: timeKey)

            var values: [String: [Double?]] = [:]
            for key in container.allKeys where key.stringValue != "time" {
                values[key.stringValue] = try container.decode([Double?].self, forKey: key)
            }
            self.values = values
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

    @Test func pointRequestMatchesPythonFixtures() throws {
        let replies = try Self.replyURLs()
        #expect(replies.count >= 2)

        let decoder = JSONDecoder()
        for replyURL in replies {
            let stem = replyURL.deletingPathExtension().lastPathComponent
            let metaURL = Self.parityDirectory.appending(path: "\(stem).meta.json")
            let expectedURL = Self.parityDirectory.appending(path: "\(stem).request.expected.json")

            let meta = try decoder.decode(FixtureMeta.self, from: Data(contentsOf: metaURL))
            let issueDate = try #require(LocalDate(meta.issueDate))
            let expected = try decoder.decode(ExpectedFile.self, from: Data(contentsOf: expectedURL))

            let builtURL = PointRequest.url(
                latitude: meta.lat, longitude: meta.lon, issueDate: issueDate, timezone: meta.timezone
            )
            #expect(builtURL.absoluteString == expected.url, "URL mismatch for \(stem)")

            let actualSources = try PointRequest.split(Data(contentsOf: replyURL))
            #expect(Set(actualSources.keys) == Set(expected.sources.keys), "Source set mismatch for \(stem)")

            for (sourceID, expectedSeries) in expected.sources {
                let actualSeries = try #require(actualSources[sourceID], "Missing source \(sourceID) in \(stem)")
                #expect(actualSeries.time == expectedSeries.time, "Time mismatch for \(stem)/\(sourceID)")
                #expect(
                    Set(actualSeries.values.keys) == Set(expectedSeries.values.keys),
                    "Variable keys mismatch for \(stem)/\(sourceID)"
                )
                for (variable, expectedValues) in expectedSeries.values {
                    let actualValues = try #require(
                        actualSeries.values[variable],
                        "Missing variable \(variable) for \(stem)/\(sourceID)"
                    )
                    #expect(actualValues == expectedValues, "Values mismatch for \(stem)/\(sourceID)/\(variable)")
                }
            }
        }
    }
}
