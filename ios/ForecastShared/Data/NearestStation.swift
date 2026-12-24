import Foundation
import os

/// Published BC ECCC (MSC) station list (`stations/bc.json`) and nearest-station lookup
/// for any point in BC.
///
/// Rule (owner, 11 Dec 2026): use the nearest ECCC (`MSC`) station within 10 km (6 mi);
/// if none, the next nearest at any distance.
/// Mirrors `distance_km()`, `MAX_KM` and `ECCC_PROVIDER` in `backend/wxc/obs.py`.
nonisolated enum NearestStation {
    /// Maximum distance (km) for a station to count as local and nudge the hourly forecast.
    static let maxKM: Double = 10.0
    static let publishedPath = "stations/bc.json"
    static let storeKey = "bc"
    /// Default on-device cache lifetime for the nightly-refreshed station list.
    static let defaultCacheAge: TimeInterval = 6 * 3600

    static var publishedURL: URL {
        ForecastEndpoint.base.appending(path: publishedPath, directoryHint: .notDirectory)
    }

    struct Station: Codable, Equatable, Sendable {
        let id: String
        let name: String
        let lat: Double
        let lon: Double
        let elevationM: Double?
        let network: String?

        enum CodingKeys: String, CodingKey {
            case id, name, lat, lon
            case elevationM = "elevation_m"
            case network
        }
    }

    struct StationList: Codable, Equatable, Sendable {
        let version: Int
        let source: String?
        let fetchedAt: String?
        let stations: [Station]

        enum CodingKeys: String, CodingKey {
            case version, source
            case fetchedAt = "fetched_at"
            case stations
        }
    }

    struct Match: Equatable, Sendable {
        let station: Station
        let distanceKM: Double

        /// True when the station is within `NearestStation.maxKM` (10 km).
        var isWithinLimit: Bool { distanceKM <= NearestStation.maxKM }
        /// True when the station is over `NearestStation.maxKM` (10 km): show distance note, no hourly nudge.
        var isFar: Bool { !isWithinLimit }
    }

    /// Great-circle distance in km (haversine, mean Earth radius 6371 km), matching `obs.distance_km()`.
    static func distanceKM(_ lat1: Double, _ lon1: Double, _ lat2: Double, _ lon2: Double) -> Double {
        let p1 = lat1 * .pi / 180.0
        let p2 = lat2 * .pi / 180.0
        let dLat = p2 - p1
        let dLon = (lon2 - lon1) * .pi / 180.0
        let s1 = sin(dLat / 2.0)
        let s2 = sin(dLon / 2.0)
        let a = min(1.0, max(0.0, s1 * s1 + cos(p1) * cos(p2) * s2 * s2))
        return 2.0 * 6371.0 * asin(sqrt(a))
    }

    /// Nearest station in `stations` to `(latitude, longitude)`, applying the 10 km rule:
    /// nearest within 10 km, else the next nearest at any distance. Ties break by smaller `id`.
    static func nearest(to latitude: Double, longitude: Double, in stations: [Station]) -> Match? {
        var bestWithin: Match?
        var bestOverall: Match?

        for station in stations {
            let km = distanceKM(latitude, longitude, station.lat, station.lon)
            guard km.isFinite else { continue }
            let candidate = Match(station: station, distanceKM: km)
            if isBetter(candidate, than: bestOverall) {
                bestOverall = candidate
            }
            if km <= maxKM, isBetter(candidate, than: bestWithin) {
                bestWithin = candidate
            }
        }
        return bestWithin ?? bestOverall
    }

    static func nearest(to latitude: Double, longitude: Double, in list: StationList) -> Match? {
        nearest(to: latitude, longitude: longitude, in: list.stations)
    }

    /// The published list has BC stations only, so "any distance" holds only for a place in or beside BC.
    static func covers(_ latitude: Double, _ longitude: Double) -> Bool {
        (48.2...60.1).contains(latitude) && (-139.1 ... -114.0).contains(longitude)
    }

    static func decode(_ data: Data) -> StationList? {
        guard let list = try? JSONDecoder().decode(StationList.self, from: data),
              list.version == 1,
              !list.stations.isEmpty
        else {
            return nil
        }
        return list
    }

    private static func isBetter(_ candidate: Match, than current: Match?) -> Bool {
        guard let current else { return true }
        if candidate.distanceKM != current.distanceKM {
            return candidate.distanceKM < current.distanceKM
        }
        return candidate.station.id < current.station.id
    }

    /// Downloads `stations/bc.json` from GitHub Pages (allowed-host checked), caches it on device,
    /// and falls back to the cached copy when offline or on any error.
    struct Loader: Sendable {
        let store: ForecastStore
        let fetch: ForecastLoader.Fetch

        private static let log = Logger(subsystem: "WeatherConsensus", category: "data")

        init(store: ForecastStore = .appStations(), fetch: @escaping ForecastLoader.Fetch = ForecastLoader.liveFetch()) {
            self.store = store
            self.fetch = fetch
        }

        static func live() -> Loader {
            Loader(store: .appStations(), fetch: ForecastLoader.liveFetch())
        }

        func saved() -> StationList? {
            guard let data = store.savedData(placeID: NearestStation.storeKey) else { return nil }
            return NearestStation.decode(data)
        }

        private func savedModifiedDate() -> Date? {
            let url = store.fileURL(for: NearestStation.storeKey)
            return (try? url.resourceValues(forKeys: [.contentModificationDateKey]))?.contentModificationDate
        }

        /// Returns the cached list when fresh within `maxCacheAge`; otherwise downloads `stations/bc.json`
        /// and falls back to the cached copy on failure.
        func load(now: Date = .now, maxCacheAge: TimeInterval = NearestStation.defaultCacheAge) async -> StationList? {
            let cached = saved()
            if let cached, maxCacheAge > 0, let modified = savedModifiedDate(),
               now.timeIntervalSince(modified) >= 0,
               now.timeIntervalSince(modified) <= maxCacheAge {
                return cached
            }

            let url = NearestStation.publishedURL
            guard ForecastEndpoint.isAllowed(url) else {
                Self.log.error("Stations URL refused: \(url.absoluteString, privacy: .public)")
                return cached
            }

            do {
                let data = try await fetch(url)
                guard let list = NearestStation.decode(data) else {
                    Self.log.error("Stations file unreadable")
                    return cached
                }
                do throws(LoadProblem) {
                    try store.save(data, placeID: NearestStation.storeKey)
                } catch {
                    Self.log.error("Could not save stations file: \(String(describing: error), privacy: .public)")
                }
                return list
            } catch {
                Self.log.error("Stations file not downloaded: \(String(describing: ForecastLoader.problem(from: error)), privacy: .public)")
                return cached
            }
        }

        func nearest(to latitude: Double, longitude: Double, now: Date = .now,
                     maxCacheAge: TimeInterval = NearestStation.defaultCacheAge) async -> Match? {
            guard NearestStation.covers(latitude, longitude),
                  let list = await load(now: now, maxCacheAge: maxCacheAge) else { return nil }
            return NearestStation.nearest(to: latitude, longitude: longitude, in: list)
        }
    }
}

extension ForecastStore {
    /// `Application Support/Stations`: holds `bc.json`, excluded from backup.
    nonisolated static func appStations() -> ForecastStore {
        ForecastStore(directory: supportDirectory.appending(path: "Stations", directoryHint: .isDirectory))
    }
}
