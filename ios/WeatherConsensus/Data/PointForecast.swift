import Foundation

/// Published places use their static file. Other selections keep only the rounded cell.
nonisolated struct ForecastChoice: Codable, Equatable, Sendable {
    let name: String
    let placeID: String?
    let latitude: Double
    let longitude: Double
    let timeZoneID: String?

    init(name: String, placeID: String?, latitude: Double, longitude: Double, timeZoneID: String? = nil) {
        self.name = name
        self.placeID = placeID
        self.latitude = latitude
        self.longitude = longitude
        self.timeZoneID = timeZoneID
    }

    static let kitimat = Self(name: "Kitimat", placeID: "kitimat", latitude: 54.0536, longitude: -128.6336)

    /// Stable identifier for SwiftUI lists that mix named places and rounded-area point choices.
    var listID: String { placeID ?? "\(name)@\(latitude),\(longitude)" }

    /// Valid `ForecastStore` id for a named place or a rounded point cell.
    var storageID: String? {
        if let placeID { return placeID }
        guard let cell = Self.cell(name: name, latitude: latitude, longitude: longitude, timeZoneID: timeZoneID) else {
            return nil
        }
        return PlaceForecast.pointStorageID(latitude: cell.latitude, longitude: cell.longitude)
    }

    func isInLocality(of point: Self) -> Bool {
        abs(latitude - point.latitude) < 0.1 && abs(longitude - point.longitude) < 0.1
    }

    static func cell(name: String, latitude: Double, longitude: Double, timeZoneID: String? = nil) -> Self? {
        guard (-90...90).contains(latitude), (-180...180).contains(longitude) else { return nil }
        let lat = (latitude * 100).rounded() / 100
        // Whole hundredths of a degree. Increase the longitude step at high latitudes.
        let columns = max(1, (36_000 * cos(lat * .pi / 180)).rounded())
        let step = max(1, (36_000 / columns).rounded()) / 100
        let lon = min(180, max(-180, ((longitude / step).rounded() * step * 100).rounded() / 100))
        return Self(name: name, placeID: nil, latitude: lat, longitude: lon, timeZoneID: timeZoneID)
    }
}

nonisolated enum PointForecast {
    typealias Transport = @Sendable (URL) async throws -> (Data, URLResponse)
    typealias Sleep = @Sendable (Duration) async throws -> Void

    /// Cap concurrent meta reads at 4 so 1 forecast request + meta reads stay within Open-Meteo's 5-concurrent limit.
    static let maxMetaConcurrency = 4
    /// Maximum `Retry-After` wait in seconds before giving up instead of retrying.
    static let retryAfterMaxSeconds: TimeInterval = 60
    /// Default wait in seconds before retrying HTTP 429 or 5xx when no valid `Retry-After` is present.
    static let defaultRetryDelaySeconds: TimeInterval = 5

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
              let cell = ForecastChoice.cell(name: point.name, latitude: point.latitude,
                                             longitude: point.longitude, timeZoneID: point.timeZoneID)
        else {
            throw LoadProblem.network("Invalid forecast point")
        }
        let locale = Locale(identifier: "en_US_POSIX")
        let lat = String(format: "%.2f", locale: locale, cell.latitude)
        let lon = String(format: "%.2f", locale: locale, cell.longitude)
        let issueDate = PointDocument.climateIssueDate(for: now, timezone: cell.timeZoneID)
        return (cell, PointRequest.url(latitude: lat, longitude: lon, issueDate: issueDate, timezone: cell.timeZoneID))
    }

    static func credits(for usedModels: Set<String>) -> [PlaceForecast.Credit] {
        PointDocument.credits(for: usedModels)
    }

    /// Retry wait for an HTTP 429 or 5xx response. Returns `nil` when the response should not be retried
    /// (non-retryable status, or `Retry-After` longer than `retryAfterMaxSeconds`).
    static func retryDelay(for response: HTTPURLResponse) -> TimeInterval? {
        guard response.statusCode == 429 || (500...599).contains(response.statusCode) else {
            return nil
        }
        if let raw = response.value(forHTTPHeaderField: "Retry-After")?.trimmingCharacters(in: .whitespacesAndNewlines),
           !raw.isEmpty,
           let seconds = TimeInterval(raw),
           seconds.isFinite {
            if seconds > retryAfterMaxSeconds {
                return nil
            }
            return seconds >= 0 ? seconds : defaultRetryDelaySeconds
        }
        return defaultRetryDelaySeconds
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

    private static func fetchForecastData(url: URL, transport: Transport, sleep: Sleep) async throws -> Data {
        for attempt in 0..<2 {
            let (data, response) = try await transport(url)
            guard let http = response as? HTTPURLResponse else {
                throw LoadProblem.httpStatus(0)
            }
            if http.statusCode == 200 {
                return data
            }
            if attempt == 0, let delay = retryDelay(for: http) {
                try await sleep(.seconds(delay))
                continue
            }
            throw LoadProblem.httpStatus(http.statusCode)
        }
        throw LoadProblem.httpStatus(0)
    }

    private static func fetchOneMeta(sourceID: String, url: URL, transport: Transport) async -> (String, Int?) {
        do {
            let (data, response) = try await transport(url)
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

    private static func fetchRuns(transport: @escaping Transport, now: Date) async -> [String: Int] {
        var jobs: [(sourceID: String, url: URL)] = []
        for source in PointRequest.sources {
            for path in metaPaths[source.id] ?? [] {
                jobs.append((source.id, metaURL(path: path)))
            }
        }

        var maxBySource: [String: Int] = [:]
        var iterator = jobs.makeIterator()
        await withTaskGroup(of: (String, Int?).self) { group in
            for _ in 0..<maxMetaConcurrency {
                guard let job = iterator.next() else { break }
                group.addTask {
                    await fetchOneMeta(sourceID: job.sourceID, url: job.url, transport: transport)
                }
            }
            for await (sourceID, runUnix) in group {
                if let runUnix {
                    if let existing = maxBySource[sourceID] {
                        if runUnix > existing { maxBySource[sourceID] = runUnix }
                    } else {
                        maxBySource[sourceID] = runUnix
                    }
                }
                if let job = iterator.next() {
                    group.addTask {
                        await fetchOneMeta(sourceID: job.sourceID, url: job.url, transport: transport)
                    }
                }
            }
        }
        return resolveRuns(maxBySource, now: now)
    }

    /// On the shared pool: reading every model's reply and building the document must not hold up the main thread.
    @concurrent static func loadDocument(
        _ point: ForecastChoice,
        now: Date = .now,
        transport: Transport? = nil,
        sleep: @escaping Sleep = { try await Task.sleep(for: $0) },
        stationLoader: NearestStation.Loader? = nil,
        swobTransport: PointNow.RequestTransport? = nil,
        nowCache: PointNow.Cache = PointNow.sharedCache
    ) async throws -> (data: Data, forecast: PlaceForecast) {
        let (cell, endpoint) = try requestURL(for: point, now: now)
        let ownedSession: URLSession?
        let activeTransport: Transport
        if let transport {
            ownedSession = nil
            activeTransport = transport
        } else {
            let configuration = URLSessionConfiguration.ephemeral
            configuration.httpShouldSetCookies = false
            configuration.urlCredentialStorage = nil
            configuration.timeoutIntervalForRequest = 25
            let session = URLSession(configuration: configuration)
            ownedSession = session
            activeTransport = { url in try await session.data(from: url) }
        }
        defer { ownedSession?.finishTasksAndInvalidate() }

        // Only run live station lookup when either a stationLoader was explicitly injected
        // or we are on the live network path (transport == nil).
        let activeStationLoader: NearestStation.Loader? = stationLoader ?? (transport == nil ? .live() : nil)

        async let forecastFetch = fetchForecastData(url: endpoint, transport: activeTransport, sleep: sleep)
        async let runsFetch = fetchRuns(transport: activeTransport, now: now)
        async let stationMatchFetch: NearestStation.Match? = {
            guard let activeStationLoader else { return nil }
            return await activeStationLoader.nearest(to: cell.latitude, longitude: cell.longitude, now: now)
        }()

        let data = try await forecastFetch
        let runs = await runsFetch
        let stationMatch = await stationMatchFetch

        let split: [String: PointRequest.SourceSeries]
        do {
            split = try PointRequest.split(data)
        } catch let problem as LoadProblem {
            throw problem
        } catch {
            throw LoadProblem.unreadable(error.localizedDescription)
        }
        guard !split.isEmpty else {
            throw LoadProblem.unreadable("No model values available")
        }

        var nowBlock: PointNow.NowPayload? = nil
        if let stationMatch {
            nowBlock = await PointNow.fetch(
                station: stationMatch.station,
                placeLatitude: cell.latitude,
                placeLongitude: cell.longitude,
                now: now,
                sources: split,
                runs: runs,
                cache: nowCache,
                transport: swobTransport,
                sleep: sleep,
                timezone: cell.timeZoneID
            )
        }

        let document: Data
        do {
            document = try PointDocument.build(
                replyData: data,
                id: cell.storageID ?? PlaceForecast.pointID,
                name: cell.name,
                latitude: cell.latitude,
                longitude: cell.longitude,
                timezone: cell.timeZoneID,
                runs: runs,
                issuedAt: now,
                fetchedAt: now,
                skyBreaksK: nil,
                nowBlock: nowBlock
            )
        } catch let problem as LoadProblem {
            throw problem
        } catch {
            throw LoadProblem.unreadable(error.localizedDescription)
        }
        let forecast = try ForecastDecoder.decode(document)
        return (document, forecast)
    }

    static func load(
        _ point: ForecastChoice,
        now: Date = .now,
        transport: Transport? = nil,
        sleep: @escaping Sleep = { try await Task.sleep(for: $0) },
        stationLoader: NearestStation.Loader? = nil,
        swobTransport: PointNow.RequestTransport? = nil,
        nowCache: PointNow.Cache = PointNow.sharedCache
    ) async throws -> PlaceForecast {
        try await loadDocument(
            point,
            now: now,
            transport: transport,
            sleep: sleep,
            stationLoader: stationLoader,
            swobTransport: swobTransport,
            nowCache: nowCache
        ).forecast
    }
}
