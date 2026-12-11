#if os(iOS)
import Foundation
import Testing
@testable import WeatherConsensus

struct RadarTests {
    private final class Token {}

    @Test func mapTilesUseNorthOriginMercatorAndExactScan() throws {
        let frame = try Date("2026-12-11T02:36:00Z", strategy: .iso8601)
        func query(_ layer: RadarWMS.Layer, _ x: Int, _ y: Int, _ z: Int) throws -> [String: String] {
            let url = RadarWMS.tile(layer, x: x, y: y, z: z, frame: frame)
            #expect(url.host == "geo.weather.gc.ca")
            let items = try #require(URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems)
            return Dictionary(uniqueKeysWithValues: items.map { ($0.name, $0.value ?? "") })
        }
        let rain = try query(.rain, 1, 0, 1)
        #expect(rain["LAYERS"] == "RADAR_1KM_RRAI")
        #expect(rain["STYLES"] == "Radar-Rain_Dis-8colors")
        #expect(rain["TIME"] == "2026-12-11T02:36:00Z")
        #expect(rain["CRS"] == "EPSG:3857")
        #expect(rain["FORMAT"] == "image/png" && rain["TRANSPARENT"] == "TRUE")
        func box(_ q: [String: String]) -> [Double] {
            (q["BBOX"] ?? "").split(separator: ",").compactMap { Double($0) }
        }
        let half = 20_037_508.342789244
        #expect(box(rain) == [0, 0, half, half])
        #expect(try box(query(.rain, 0, 1, 1)) == [-half, -half, 0, 0])
        let gap = try query(.gaps, 0, 0, 0)
        #expect(box(gap) == [-half, -half, half, half])
        #expect(gap["LAYERS"] == "RADAR_COVERAGE_RRAI.INV" && gap["TIME"] == rain["TIME"])
    }

    private func fixture() throws -> Data {
        let bundle = Bundle(for: Token.self)
        let name = "fixture-radar-rain"
        let url = bundle.url(forResource: name, withExtension: "xml")
            ?? bundle.url(forResource: name, withExtension: "xml", subdirectory: "Fixtures")
        return try Data(contentsOf: #require(url))
    }

    @Test func recordedDimensionAndLastHour() throws {
        let frames = try RadarWMS.frames(fixture())
        #expect(frames.count == 11)
        #expect(frames.first?.ISO8601Format() == "2026-12-11T01:36:00Z")
        #expect(frames.last?.ISO8601Format() == "2026-12-11T02:36:00Z")
        #expect(zip(frames, frames.dropFirst()).allSatisfy { $1.timeIntervalSince($0) == 360 })
    }

    @Test func explicitTimesSortDeduplicateAndKeepTheHourBoundary() throws {
        let text = "2026-12-11T02:36:00Z,2026-12-11T01:35:59Z,2026-12-11T01:36:00Z,2026-12-11T02:36:00Z"
        let recorded = String(decoding: try fixture(), as: UTF8.self)
        let list = recorded.replacingOccurrences(of: "2026-12-10T23:36:00Z/2026-12-11T02:36:00Z/PT6M", with: text)
        let parsed = try RadarWMS.frames(Data(list.utf8))
        #expect(parsed.map { $0.ISO8601Format() } == ["2026-12-11T01:36:00Z", "2026-12-11T02:36:00Z"])
        let wrongLayer = list.replacingOccurrences(of: "RADAR_1KM_RRAI", with: "RADAR_1KM_RSNO")
        #expect(throws: (any Error).self) { try RadarWMS.frames(Data(wrongLayer.utf8)) }
        #expect(throws: (any Error).self) { try RadarWMS.lastHour("2026-12-11T01:36:00Z/2026-12-11T02:36:00Z/PT0M") }
    }

    @Test func staleOnlyAfterThirtyMinutes() {
        let scan = Date(timeIntervalSince1970: 0)
        #expect(!RadarWMS.stale(scan, now: scan.addingTimeInterval(1800)))
        #expect(RadarWMS.stale(scan, now: scan.addingTimeInterval(1801)))
    }

    @Test func rainLegendKeepsTheLightestBandInBothUnits() {
        let metric = RadarLegend.labels(.millimetres, locale: Locale(identifier: "en_CA"))
        let inches = RadarLegend.labels(.inches, locale: Locale(identifier: "en_CA"))
        #expect(metric == ["0.1", "1", "2", "8", "16", "32", "64", "125"])
        #expect(inches.first == "0.004" && inches.last == "4.92")
        #expect(RadarLegend.unit(.millimetres) == "mm/h" && RadarLegend.unit(.inches) == "in/h")
    }
}
#endif
