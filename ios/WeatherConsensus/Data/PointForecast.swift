import Foundation

/// Published places use their static file. Other selections keep only the rounded cell.
nonisolated struct ForecastChoice: Codable, Equatable, Sendable {
    let name: String
    let placeID: String?
    let latitude: Double
    let longitude: Double

    static let kitimat = Self(name: "Kitimat", placeID: "kitimat", latitude: 54.0536, longitude: -128.6336)

    /// Stable identifier for SwiftUI lists that mix named places and rounded-area point choices.
    var listID: String { placeID ?? "\(name)@\(latitude),\(longitude)" }

    func isInLocality(of point: Self) -> Bool {
        abs(latitude - point.latitude) < 0.1 && abs(longitude - point.longitude) < 0.1
    }

    static func cell(name: String, latitude: Double, longitude: Double) -> Self? {
        guard (-90...90).contains(latitude), (-180...180).contains(longitude) else { return nil }
        let lat = (latitude * 100).rounded() / 100
        // Whole hundredths of a degree. Increase the longitude step at high latitudes.
        let columns = max(1, (36_000 * cos(lat * .pi / 180)).rounded())
        let step = max(1, (36_000 / columns).rounded()) / 100
        let lon = min(180, max(-180, ((longitude / step).rounded() * step * 100).rounded() / 100))
        return Self(name: name, placeID: nil, latitude: lat, longitude: lon)
    }
}

nonisolated enum PointForecast {
    /// Model-update metadata paths from `config/sources.json` (`meta_paths`).
    static let metaPaths: [String: [String]] = [
        "ecmwf_ifs": ["ecmwf_ifs"],
        "ecmwf_aifs025_single": ["ecmwf_aifs025_single"],
        "gfs_seamless": ["ncep_gfs013", "ncep_gfs025", "ncep_rrfs_north_america"],
        "gem_seamless": ["cmc_gem_gdps_15km", "cmc_gem_rdps_10km", "cmc_gem_hrdps"],
        "icon_seamless": ["dwd_icon", "dwd_icon_global_native"],
        "ukmo_seamless": ["ukmo_global_deterministic_10km"],
        "jma_seamless": ["jma_gsm"],
        "cma_grapes_global": ["cma_grapes_global"],
        "meteofrance_seamless": ["meteofrance_arpege_world025"],
    ]

    /// Model-update metadata URL matching `openmeteo.meta_url(path, ensemble=False)`.
    static func metaURL(path: String) -> URL {
        URL(string: "https://api.open-meteo.com/data/\(path)/static/meta.json")!
    }

    /// Build the multi-model Open-Meteo hourly URL for a rounded point cell on today's climate issue date.
    static func requestURL(for point: ForecastChoice, now: Date = .now) throws -> (cell: ForecastChoice, url: URL) {
        guard point.placeID == nil,
              let cell = ForecastChoice.cell(name: point.name, latitude: point.latitude, longitude: point.longitude)
        else {
            throw LoadProblem.network("Invalid forecast point")
        }
        let locale = Locale(identifier: "en_US_POSIX")
        let lat = String(format: "%.2f", locale: locale, cell.latitude)
        let lon = String(format: "%.2f", locale: locale, cell.longitude)
        let issueDate = PointDocument.climateIssueDate(for: now)
        return (cell, PointRequest.url(latitude: lat, longitude: lon, issueDate: issueDate))
    }

    static func credits(for usedModels: Set<String>) -> [PlaceForecast.Credit] {
        PointDocument.credits(for: usedModels)
    }

    private struct ModelMeta: Decodable {
        let lastRunInitialisationTime: Double
        let lastRunAvailabilityTime: Double

        enum CodingKeys: String, CodingKey {
            case lastRunInitialisationTime = "last_run_initialisation_time"
            case lastRunAvailabilityTime = "last_run_availability_time"
        }
    }

    /// Resolve per-source run times from raw per-path results. Any source whose metadata could not be read
    /// is treated as current (using the newest succeeded run, or `now` if none succeeded) so nothing is marked late.
    static func resolveRuns(_ fetchedBySource: [String: Int], now: Date) -> [String: Int] {
        let nowUnix = Int(floor(now.timeIntervalSince1970))
        let fallback = fetchedBySource.values.max() ?? nowUnix
        var resolved: [String: Int] = [:]
        resolved.reserveCapacity(PointRequest.sources.count)
        for source in PointRequest.sources {
            resolved[source.id] = fetchedBySource[source.id] ?? fallback
        }
        return resolved
    }

    private static func fetchRuns(session: URLSession, now: Date) async -> [String: Int] {
        var maxBySource: [String: Int] = [:]
        await withTaskGroup(of: (String, Int?).self) { group in
            for source in PointRequest.sources {
                for path in metaPaths[source.id] ?? [] {
                    let url = metaURL(path: path)
                    let sourceID = source.id
                    group.addTask {
                        do {
                            let (data, response) = try await session.data(from: url)
                            guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
                                return (sourceID, nil)
                            }
                            let meta = try JSONDecoder().decode(ModelMeta.self, from: data)
                            guard meta.lastRunInitialisationTime.isFinite,
                                  meta.lastRunAvailabilityTime.isFinite
                            else {
                                return (sourceID, nil)
                            }
                            return (sourceID, Int(meta.lastRunInitialisationTime))
                        } catch {
                            return (sourceID, nil)
                        }
                    }
                }
            }
            for await (sourceID, runUnix) in group {
                guard let runUnix else { continue }
                if let existing = maxBySource[sourceID] {
                    if runUnix > existing { maxBySource[sourceID] = runUnix }
                } else {
                    maxBySource[sourceID] = runUnix
                }
            }
        }
        return resolveRuns(maxBySource, now: now)
    }

    static func load(_ point: ForecastChoice) async throws -> PlaceForecast {
        let now = Date()
        let (cell, endpoint) = try requestURL(for: point, now: now)
        let configuration = URLSessionConfiguration.ephemeral
        configuration.httpShouldSetCookies = false
        configuration.urlCredentialStorage = nil
        configuration.timeoutIntervalForRequest = 25
        let session = URLSession(configuration: configuration)
        defer { session.finishTasksAndInvalidate() }

        async let forecastFetch = session.data(from: endpoint)
        async let runsFetch = fetchRuns(session: session, now: now)

        let (data, response) = try await forecastFetch
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw LoadProblem.httpStatus((response as? HTTPURLResponse)?.statusCode ?? 0)
        }
        let runs = await runsFetch
        let document = try PointDocument.build(
            replyData: data,
            id: PlaceForecast.pointID,
            name: cell.name,
            latitude: cell.latitude,
            longitude: cell.longitude,
            timezone: nil,
            runs: runs,
            issuedAt: now,
            fetchedAt: now,
            skyBreaksK: nil
        )
        return try ForecastDecoder.decode(document)
    }
}
