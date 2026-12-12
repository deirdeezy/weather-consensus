import Foundation
import Testing
@testable import WeatherConsensus

/// Parity and rule tests for `NearestStation` against `tests/fixtures/stations/stations.nearest.expected.json`
/// and on-device caching in `NearestStation.Loader`.
struct NearestStationTests {
    private static let stationsDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/stations", directoryHint: .isDirectory)

    private struct ExpectedNearestFile: Decodable {
        let maxKM: Double
        let stationCount: Int
        let points: [ExpectedPoint]

        enum CodingKeys: String, CodingKey {
            case maxKM = "max_km"
            case stationCount = "station_count"
            case points
        }
    }

    private struct ExpectedPoint: Decodable {
        let name: String
        let lat: Double
        let lon: Double
        let stationID: String
        let stationName: String
        let distanceKM: Double
        let withinMaxKM: Bool

        enum CodingKeys: String, CodingKey {
            case name, lat, lon
            case stationID = "station_id"
            case stationName = "station_name"
            case distanceKM = "distance_km"
            case withinMaxKM = "within_max_km"
        }
    }

    /// Build the BC MSC station list from the raw GeoMet fixture (mirrors `backend/scripts/stations.py`).
    private static func loadBCStationsFromFixture() throws -> [NearestStation.Station] {
        let data = try Data(contentsOf: stationsDirectory.appending(path: "swob-stations-west.json"))
        let root = try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
        let features = try #require(root["features"] as? [[String: Any]])

        var byID: [String: NearestStation.Station] = [:]
        for feat in features {
            guard let props = feat["properties"] as? [String: Any],
                  let geom = feat["geometry"] as? [String: Any],
                  (props["province_territory"] as? String) == "British Columbia",
                  (props["data_provider"] as? String) == PointNow.ecccProvider,
                  let id = props["msc_id"] as? String,
                  let name = props["name"] as? String,
                  let coords = geom["coordinates"] as? [Any],
                  coords.count >= 2,
                  let lon = (coords[0] as? NSNumber)?.doubleValue,
                  let lat = (coords[1] as? NSNumber)?.doubleValue
            else { continue }
            let elev = coords.count >= 3 ? (coords[2] as? NSNumber)?.doubleValue : nil
            let network = props["dataset_network"] as? String
            byID[id] = NearestStation.Station(
                id: id,
                name: name,
                lat: lat,
                lon: lon,
                elevationM: elev,
                network: network
            )
        }
        return byID.keys.sorted().compactMap { byID[$0] }
    }

    @Test func twentyBCPointsMatchPythonNearestStationAndDistance() throws {
        let stations = try Self.loadBCStationsFromFixture()
        let expectedData = try Data(contentsOf: Self.stationsDirectory.appending(path: "stations.nearest.expected.json"))
        let expected = try JSONDecoder().decode(ExpectedNearestFile.self, from: expectedData)

        #expect(stations.count == expected.stationCount)
        #expect(expected.points.count == 20)
        #expect(NearestStation.maxKM == expected.maxKM)

        for pt in expected.points {
            let match = try #require(
                NearestStation.nearest(to: pt.lat, longitude: pt.lon, in: stations),
                "No station found for \(pt.name)"
            )
            #expect(match.station.id == pt.stationID, "\(pt.name): got \(match.station.id) expected \(pt.stationID)")
            #expect(match.station.name.caseInsensitiveCompare(pt.stationName) == .orderedSame, "\(pt.name): name mismatch (the published list title-cases names; this test reads raw GeoMet names)")
            #expect(abs(match.distanceKM - pt.distanceKM) <= 0.1, "\(pt.name): distance \(match.distanceKM) vs \(pt.distanceKM)")
            #expect(match.isWithinLimit == pt.withinMaxKM, "\(pt.name): within 10 km mismatch")
        }
    }

    @Test func tenKMRuleAndFallbackToNextNearest() throws {
        let near = NearestStation.Station(id: "100", name: "NEAR", lat: 54.05, lon: -128.60, elevationM: 100, network: "CA")
        let far = NearestStation.Station(id: "200", name: "FAR", lat: 54.50, lon: -128.60, elevationM: 200, network: "CA")

        let nearMatch = try #require(NearestStation.nearest(to: 54.05, longitude: -128.63, in: [near, far]))
        #expect(nearMatch.station.id == "100")
        #expect(nearMatch.isWithinLimit)
        #expect(!nearMatch.isFar)

        // When no station is within 10 km, falls back to the next nearest at any distance.
        let farOnlyMatch = try #require(NearestStation.nearest(to: 54.05, longitude: -128.63, in: [far]))
        #expect(farOnlyMatch.station.id == "200")
        #expect(!farOnlyMatch.isWithinLimit)
        #expect(farOnlyMatch.isFar)
        #expect(farOnlyMatch.distanceKM > NearestStation.maxKM)

        #expect(NearestStation.nearest(to: 54.05, longitude: -128.63, in: [NearestStation.Station]()) == nil)
    }

    @Test func loaderCachesOnDeviceAndFallsBackOffline() async throws {
        #expect(ForecastEndpoint.isAllowed(NearestStation.publishedURL))

        let stations = try Self.loadBCStationsFromFixture()
        let list = NearestStation.StationList(
            version: 1,
            source: "GeoMet swob-stations",
            fetchedAt: "2026-12-12T00:00:00Z",
            stations: stations
        )
        let payload = try JSONEncoder().encode(list)
        let store = makeTemporaryStore()

        let onlineLoader = NearestStation.Loader(store: store) { url in
            #expect(url == NearestStation.publishedURL)
            return payload
        }
        let loaded = try #require(await onlineLoader.load(maxCacheAge: 0))
        #expect(loaded.stations.count == stations.count)

        // Offline loader must fall back to the cached file on disk.
        let offlineLoader = NearestStation.Loader(store: store) { _ in
            throw LoadProblem.offline
        }
        let cached = try #require(await offlineLoader.load(maxCacheAge: 0))
        #expect(cached.stations.count == stations.count)
    }
}
