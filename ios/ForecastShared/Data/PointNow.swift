import Foundation

/// Builds the "now" observation block for any BC point from ECCC MSC GeoMet `swob-realtime`.
///
/// Mirrors `query_url()`, `minute_query_url()`, `build_now()`, `tendency()`, `precip_now()`,
/// and `phase_of()` in `backend/wxc/obs.py`, plus `condition()`, `now_forecast()`, and
/// `with_condition()` in `backend/wxc/nowcast.py`.
nonisolated enum PointNow {
    typealias RequestTransport = @Sendable (URLRequest) async throws -> (Data, URLResponse)
    typealias Sleep = @Sendable (Duration) async throws -> Void

    static let endpoint = "https://api.weather.gc.ca/collections/swob-realtime/items"
    static let source = "ECCC SWOB real-time (MSC GeoMet swob-realtime)"
    static let ecccProvider = "MSC"
    static let lookbackHours = 13
    static let minutesLimit = 15
    static let qaGood = 100
    static let minuteFreshMinutes = 20
    static let fallingGaugeMM = 0.1
    static let fallingTipMM = 0.2
    static let derivedFlag = 1
    static let nowcastMethod = "median_v0"
    static let wetHourMM = 0.2
    /// ECCC usage policy: query any station at most once every 10 minutes; reuse the last reply inside that window.
    static let stationCacheIntervalSeconds: TimeInterval = 10 * 60
    /// Retry parameters matching piece 11 (`PointForecast`).
    static let retryAfterMaxSeconds: TimeInterval = 60
    static let defaultRetryDelaySeconds: TimeInterval = 5

    static let windKey = "avg_wnd_spd_10m_pst2mts"
    static let windDirKey = "avg_wnd_dir_10m_pst2mts"
    static let wind10Key = "avg_wnd_spd_10m_pst10mts"
    static let windDir10Key = "avg_wnd_dir_10m_pst10mts"
    static let gustKey = "max_wnd_spd_10m_pst10mts"

    static let valueFields: [String] = [
        "air_temp", "dwpt_temp", "rel_hum",
        windKey, windDirKey, wind10Key, windDir10Key, gustKey,
        "mslp", "pres_tend_char_pst3hrs", "pres_tend_amt_pst3hrs",
        "pcpn_amt_pst1hr", "max_air_temp_pst1hr", "min_air_temp_pst1hr",
    ]

    static let precipFields: [String] = [
        "pcpn_amt_pst10mts", "pcpn_amt_pst10mts-data_flag-value",
        "rnfl_amt_pst1mt", "rnfl_amt_pst1mt-qa",
        "wetblb_temp", "wetblb_temp-data_flag-value",
    ]

    static let fields: [String] =
        ["date_tm-value", "clim_id-value", "data_pvdr-value", "_is-minutely_obs-value"]
        + valueFields
        + valueFields.map { "\($0)-qa" }
        + precipFields

    static var userAgent: String {
        let raw = (Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String)?
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let version = (raw?.isEmpty == false) ? raw! : "0.1"
        return "WeatherConsensus/\(version) (iOS; +https://github.com/deirdeezy/weather-consensus)"
    }

    // MARK: - Encodable Payload Types (exact JSON contract)

    struct StationPayload: Encodable, Equatable, Sendable {
        let network: String
        let id: String
        let name: String
        let distanceKM: Double?

        enum CodingKeys: String, CodingKey {
            case network, id, name
            case distanceKM = "distance_km"
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(network, forKey: .network)
            try c.encode(id, forKey: .id)
            try c.encode(name, forKey: .name)
            try c.encode(distanceKM, forKey: .distanceKM)
        }
    }

    struct ValuesFromPayload: Encodable, Equatable, Sendable {
        let minuteAt: String?
        let hourlyAt: String
        let temp: String
        let dewPoint: String
        let humidity: String
        let wind: String
        let gust: String

        enum CodingKeys: String, CodingKey {
            case minuteAt = "minute_at"
            case hourlyAt = "hourly_at"
            case temp
            case dewPoint = "dew_point"
            case humidity, wind, gust
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(minuteAt, forKey: .minuteAt)
            try c.encode(hourlyAt, forKey: .hourlyAt)
            try c.encode(temp, forKey: .temp)
            try c.encode(dewPoint, forKey: .dewPoint)
            try c.encode(humidity, forKey: .humidity)
            try c.encode(wind, forKey: .wind)
            try c.encode(gust, forKey: .gust)
        }
    }

    struct PrecipNowPayload: Encodable, Equatable, Sendable {
        let observedAt: String
        let falling: Bool?
        let phase: String?
        let gauge10MinMM: Double?
        let rainGauge10MinMM: Double?
        let wetBulb: Double?
        let wetBulbFrom: String?
        let airTemp: Double?

        enum CodingKeys: String, CodingKey {
            case observedAt = "observed_at"
            case falling, phase
            case gauge10MinMM = "gauge_10min_mm"
            case rainGauge10MinMM = "rain_gauge_10min_mm"
            case wetBulb = "wet_bulb"
            case wetBulbFrom = "wet_bulb_from"
            case airTemp = "air_temp"
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(observedAt, forKey: .observedAt)
            try c.encode(falling, forKey: .falling)
            try c.encode(phase, forKey: .phase)
            try c.encode(gauge10MinMM, forKey: .gauge10MinMM)
            try c.encode(rainGauge10MinMM, forKey: .rainGauge10MinMM)
            try c.encode(wetBulb, forKey: .wetBulb)
            try c.encode(wetBulbFrom, forKey: .wetBulbFrom)
            try c.encode(airTemp, forKey: .airTemp)
        }
    }

    struct ConditionPayload: Encodable, Equatable, Sendable {
        let conditionClass: String?
        let falling: Bool?
        let phase: String?
        let cloudPct: Int?
        let forecastHour: String?
        let method: String

        enum CodingKeys: String, CodingKey {
            case conditionClass = "class"
            case falling, phase
            case cloudPct = "cloud_pct"
            case forecastHour = "forecast_hour"
            case method
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(conditionClass, forKey: .conditionClass)
            try c.encode(falling, forKey: .falling)
            try c.encode(phase, forKey: .phase)
            try c.encode(cloudPct, forKey: .cloudPct)
            try c.encode(forecastHour, forKey: .forecastHour)
            try c.encode(method, forKey: .method)
        }
    }

    struct NowPayload: Encodable, Equatable, Sendable {
        let observedAt: String
        let fetchedAt: String
        let source: String
        let station: StationPayload
        let valuesFrom: ValuesFromPayload
        let temp: Double?
        let dewPoint: Double?
        let humidity: Int?
        let windKMH: Double?
        let windDirDeg: Int?
        let gustKMH: Double?
        let pressureKPA: Double?
        let pressureTendency: String?
        let pressureChange3hKPA: Double?
        let precip1hMM: Double?
        let highSoFar: Double?
        let lowSoFar: Double?
        let precipSoFarMM: Double?
        let soFarSince: String
        let soFarHours: Int
        var snow1hCM: Double? = nil
        var snowSoFarCM: Double? = nil
        let precipNow: PrecipNowPayload?
        let condition: ConditionPayload?
        let basis: [String: String]?

        /// True when the station is within 10 km and should nudge the hourly forecast.
        var shouldNudgeHourly: Bool {
            guard let km = station.distanceKM else { return false }
            return km <= NearestStation.maxKM
        }

        enum CodingKeys: String, CodingKey {
            case observedAt = "observed_at"
            case fetchedAt = "fetched_at"
            case source, station
            case valuesFrom = "values_from"
            case temp
            case dewPoint = "dew_point"
            case humidity
            case windKMH = "wind_kmh"
            case windDirDeg = "wind_dir_deg"
            case gustKMH = "gust_kmh"
            case pressureKPA = "pressure_kpa"
            case pressureTendency = "pressure_tendency"
            case pressureChange3hKPA = "pressure_change_3h_kpa"
            case precip1hMM = "precip_1h_mm"
            case highSoFar = "high_so_far"
            case lowSoFar = "low_so_far"
            case precipSoFarMM = "precip_so_far_mm"
            case soFarSince = "so_far_since"
            case soFarHours = "so_far_hours"
            case snow1hCM = "snow_1h_cm"
            case snowSoFarCM = "snow_so_far_cm"
            case precipNow = "precip_now"
            case condition, basis
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(observedAt, forKey: .observedAt)
            try c.encode(fetchedAt, forKey: .fetchedAt)
            try c.encode(source, forKey: .source)
            try c.encode(station, forKey: .station)
            try c.encode(valuesFrom, forKey: .valuesFrom)
            try c.encode(temp, forKey: .temp)
            try c.encode(dewPoint, forKey: .dewPoint)
            try c.encode(humidity, forKey: .humidity)
            try c.encode(windKMH, forKey: .windKMH)
            try c.encode(windDirDeg, forKey: .windDirDeg)
            try c.encode(gustKMH, forKey: .gustKMH)
            try c.encode(pressureKPA, forKey: .pressureKPA)
            try c.encode(pressureTendency, forKey: .pressureTendency)
            try c.encode(pressureChange3hKPA, forKey: .pressureChange3hKPA)
            try c.encode(precip1hMM, forKey: .precip1hMM)
            try c.encode(highSoFar, forKey: .highSoFar)
            try c.encode(lowSoFar, forKey: .lowSoFar)
            try c.encode(precipSoFarMM, forKey: .precipSoFarMM)
            try c.encode(soFarSince, forKey: .soFarSince)
            try c.encode(soFarHours, forKey: .soFarHours)
            try c.encodeIfPresent(snow1hCM, forKey: .snow1hCM)
            try c.encodeIfPresent(snowSoFarCM, forKey: .snowSoFarCM)
            try c.encode(precipNow, forKey: .precipNow)
            if let condition {
                try c.encode(condition, forKey: .condition)
            }
            if let basis {
                try c.encode(basis, forKey: .basis)
            }
        }
    }

    // MARK: - Query URLs (exact port of obs.query_url / obs.minute_query_url)

    /// Start of the place's day (`ClimateDay`) containing `now`: 06 UTC in BC, matching `obs.day_start()`.
    static func dayStart(now: Date, timezone: String? = nil) -> Date {
        let zone = ClimateDay.zone(timezone)
        let nowUnix = Int(floor(now.timeIntervalSince1970))
        let start = ClimateDay.start(of: ClimateDay.date(at: nowUnix, zone: zone), zone: zone)
        return Date(timeIntervalSince1970: TimeInterval(start))
    }

    /// Lower bound for SWOB queries: `min(dayStart(now), now - 13h)`, matching `obs.fetch_now()`.
    static func querySince(now: Date, timezone: String? = nil) -> Date {
        let start = dayStart(now: now, timezone: timezone)
        let lookback = Date(timeIntervalSince1970: floor(now.timeIntervalSince1970) - TimeInterval(lookbackHours * 3600))
        return min(start, lookback)
    }

    private static let queryValueAllowed = CharacterSet(
        charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"
    )

    private static func encodeQueryValue(_ value: String) -> String {
        value.addingPercentEncoding(withAllowedCharacters: queryValueAllowed) ?? value
    }

    static func queryURL(climateID: String, since: Date) -> URL {
        let pairs: [(String, String)] = [
            ("f", "json"),
            ("clim_id-value", climateID),
            ("_is-minutely_obs-value", "false"),
            ("datetime", "\(formatISOUTC(Int(floor(since.timeIntervalSince1970))))/.."),
            ("sortby", "date_tm-value"),
            ("limit", "100"),
            ("properties", fields.joined(separator: ",")),
        ]
        let query = pairs.map { "\($0.0)=\(encodeQueryValue($0.1))" }.joined(separator: "&")
        return URL(string: "\(endpoint)?\(query)")!
    }

    static func minuteQueryURL(climateID: String, since: Date) -> URL {
        let pairs: [(String, String)] = [
            ("f", "json"),
            ("clim_id-value", climateID),
            ("_is-minutely_obs-value", "true"),
            ("datetime", "\(formatISOUTC(Int(floor(since.timeIntervalSince1970))))/.."),
            ("sortby", "-date_tm-value"),
            ("limit", String(minutesLimit)),
            ("properties", fields.joined(separator: ",")),
        ]
        let query = pairs.map { "\($0.0)=\(encodeQueryValue($0.1))" }.joined(separator: "&")
        return URL(string: "\(endpoint)?\(query)")!
    }

    /// Build a GeoMet request with a meaningful User-Agent and no `no-cache` headers (ECCC usage policy).
    static func makeRequest(url: URL, userAgent: String = PointNow.userAgent) -> URLRequest {
        var request = URLRequest(url: url)
        request.setValue(userAgent, forHTTPHeaderField: "User-Agent")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        return request
    }

    // MARK: - Pure Rules (exact port of obs.py and nowcast.py)

    /// Pressure tendency over 3 h from the WMO characteristic code (table 0200).
    static func tendency(code: Double?, changeHPA: Double?) -> String? {
        guard let code else { return nil }
        let c = Int(code)
        if c == 4 || changeHPA == 0 {
            return "steady"
        }
        if (0...3).contains(c) {
            return "rising"
        }
        if (5...8).contains(c) {
            return "falling"
        }
        return nil
    }

    /// Rain, snow or mixed for precipitation falling now, matching `obs.phase_of()`.
    static func phaseOf(wetBulb: Double?, airTemp: Double?, tipped: Bool) -> String? {
        if let wetBulb {
            if wetBulb >= 2.0 { return "rain" }
            if wetBulb <= 0.5 { return tipped ? "mixed" : "snow" }
            return tipped ? "rain" : "mixed"
        }
        guard let airTemp else { return nil }
        if airTemp > 4.5 { return "rain" }
        if airTemp <= 0.0 { return "snow" }
        return nil
    }

    /// Build a `NowPayload` from raw SWOB hourly and optional minute GeoJSON replies,
    /// adding `condition` and `basis` using `sources` (as `nowcast.with_condition()`).
    static func buildNow(
        hourlyData: Data,
        minuteData: Data?,
        placeLatitude: Double,
        placeLongitude: Double,
        station: NearestStation.Station,
        now: Date,
        sources: [String: PointRequest.SourceSeries] = [:],
        runs: [String: Int] = [:],
        network: String = "ECCC",
        timezone: String? = nil
    ) -> NowPayload? {
        guard let hourlyRoot = try? JSONSerialization.jsonObject(with: hourlyData) as? [String: Any],
              let rawFeatures = hourlyRoot["features"] as? [Any]
        else {
            return nil
        }

        var hourlyFeats: [(props: [String: Any], geometry: [String: Any]?)] = []
        for item in rawFeatures {
            guard let feat = item as? [String: Any],
                  let props = feat["properties"] as? [String: Any]
            else { continue }
            guard stringID(props["clim_id-value"]) == station.id else { continue }
            if isTrueBool(props["_is-minutely_obs-value"]) { continue }
            hourlyFeats.append((props, feat["geometry"] as? [String: Any]))
        }
        guard !hourlyFeats.isEmpty else { return nil }

        guard let newest = hourlyFeats.max(by: {
            String(describing: $0.props["date_tm-value"] ?? "") < String(describing: $1.props["date_tm-value"] ?? "")
        }) else {
            return nil
        }
        guard (newest.props["data_pvdr-value"] as? String) == ecccProvider else {
            return nil
        }

        var minuteRecords: [[String: Any]] = []
        if let minuteData,
           let minuteRoot = try? JSONSerialization.jsonObject(with: minuteData) as? [String: Any],
           let rawMinFeatures = minuteRoot["features"] as? [Any] {
            for item in rawMinFeatures {
                guard let feat = item as? [String: Any],
                      let props = feat["properties"] as? [String: Any]
                else { continue }
                guard stringID(props["clim_id-value"]) == station.id else { continue }
                guard isTrueBool(props["_is-minutely_obs-value"]) else { continue }
                guard (props["data_pvdr-value"] as? String) == ecccProvider else { continue }
                guard parseTime(props) != nil else { continue }
                minuteRecords.append(props)
            }
        }

        let newestMinute = minuteRecords.max { a, b in
            (parseTime(a) ?? .distantPast) < (parseTime(b) ?? .distantPast)
        }

        guard let base = buildNowBlock(
            records: hourlyFeats.map(\.props),
            geometry: newest.geometry,
            placeLatitude: placeLatitude,
            placeLongitude: placeLongitude,
            station: station,
            network: network,
            now: now,
            minute: newestMinute,
            minutes: minuteRecords,
            timezone: timezone
        ) else {
            return nil
        }

        let nowUnix = Int(floor(now.timeIntervalSince1970))
        let fc = sources.isEmpty ? nil : nowForecast(sources: sources, runs: runs, nowUnix: nowUnix)
        let (cond, basis) = condition(for: base, forecastHour: fc)
        return NowPayload(
            observedAt: base.observedAt,
            fetchedAt: base.fetchedAt,
            source: base.source,
            station: base.station,
            valuesFrom: base.valuesFrom,
            temp: base.temp,
            dewPoint: base.dewPoint,
            humidity: base.humidity,
            windKMH: base.windKMH,
            windDirDeg: base.windDirDeg,
            gustKMH: base.gustKMH,
            pressureKPA: base.pressureKPA,
            pressureTendency: base.pressureTendency,
            pressureChange3hKPA: base.pressureChange3hKPA,
            precip1hMM: base.precip1hMM,
            highSoFar: base.highSoFar,
            lowSoFar: base.lowSoFar,
            precipSoFarMM: base.precipSoFarMM,
            soFarSince: base.soFarSince,
            soFarHours: base.soFarHours,
            snow1hCM: base.snow1hCM,
            snowSoFarCM: base.snowSoFarCM,
            precipNow: base.precipNow,
            condition: cond,
            basis: basis
        )
    }

    // MARK: - Per-station 10-minute Cache & Network Fetch

    actor Cache {
        struct Entry: Sendable {
            let fetchedAt: Date
            let hourlyData: Data
            let minuteData: Data?
        }

        private var entries: [String: Entry] = [:]

        func entry(for stationID: String, now: Date, maxAge: TimeInterval) -> Entry? {
            guard let existing = entries[stationID] else { return nil }
            let age = now.timeIntervalSince(existing.fetchedAt)
            guard age >= 0, age < maxAge else { return nil }
            return existing
        }

        func store(_ entry: Entry, for stationID: String) {
            entries[stationID] = entry
        }

        func clear() {
            entries.removeAll()
        }
    }

    static let sharedCache = Cache()

    /// Retry wait for HTTP 429 or 5xx, matching piece 11 (`PointForecast.retryDelay(for:)`).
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

    private static func fetchSWOBData(
        url: URL,
        transport: RequestTransport,
        sleep: Sleep
    ) async throws -> Data {
        let request = makeRequest(url: url)
        for attempt in 0..<2 {
            let (data, response) = try await transport(request)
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

    /// Fetch (or reuse within 10 minutes) the SWOB observation for `station` and build `NowPayload`.
    /// Never throws: returns `nil` on any failure so the forecast still shows without a now block.
    static func fetch(
        station: NearestStation.Station,
        placeLatitude: Double,
        placeLongitude: Double,
        now: Date = .now,
        sources: [String: PointRequest.SourceSeries] = [:],
        runs: [String: Int] = [:],
        cache: Cache = PointNow.sharedCache,
        transport: RequestTransport? = nil,
        sleep: @escaping Sleep = { try await Task.sleep(for: $0) },
        timezone: String? = nil
    ) async -> NowPayload? {
        if let cached = await cache.entry(for: station.id, now: now, maxAge: stationCacheIntervalSeconds) {
            return buildNow(
                hourlyData: cached.hourlyData,
                minuteData: cached.minuteData,
                placeLatitude: placeLatitude,
                placeLongitude: placeLongitude,
                station: station,
                now: now,
                sources: sources,
                runs: runs,
                timezone: timezone
            )
        }

        let ownedSession: URLSession?
        let activeTransport: RequestTransport
        if let transport {
            ownedSession = nil
            activeTransport = transport
        } else {
            let configuration = URLSessionConfiguration.ephemeral
            configuration.httpShouldSetCookies = false
            configuration.urlCredentialStorage = nil
            configuration.timeoutIntervalForRequest = 20
            let session = URLSession(configuration: configuration)
            ownedSession = session
            activeTransport = { request in try await session.data(for: request) }
        }
        defer { ownedSession?.finishTasksAndInvalidate() }

        let since = querySince(now: now, timezone: timezone)
        let hourlyURL = queryURL(climateID: station.id, since: since)
        let minuteURL = minuteQueryURL(climateID: station.id, since: since)

        let hourlyData: Data
        do {
            hourlyData = try await fetchSWOBData(url: hourlyURL, transport: activeTransport, sleep: sleep)
        } catch {
            return nil
        }

        let minuteData: Data?
        do {
            minuteData = try await fetchSWOBData(url: minuteURL, transport: activeTransport, sleep: sleep)
        } catch {
            minuteData = nil
        }

        guard let payload = buildNow(
            hourlyData: hourlyData,
            minuteData: minuteData,
            placeLatitude: placeLatitude,
            placeLongitude: placeLongitude,
            station: station,
            now: now,
            sources: sources,
            runs: runs,
            timezone: timezone
        ) else {
            return nil
        }

        await cache.store(
            Cache.Entry(fetchedAt: now, hourlyData: hourlyData, minuteData: minuteData),
            for: station.id
        )
        return payload
    }

    // MARK: - Internals: obs.build_now & obs.precip_now

    private static func buildNowBlock(
        records: [[String: Any]],
        geometry: [String: Any]?,
        placeLatitude: Double,
        placeLongitude: Double,
        station: NearestStation.Station,
        network: String,
        now: Date,
        minute: [String: Any]?,
        minutes: [[String: Any]],
        timezone: String?
    ) -> NowPayload? {
        let recs: [(Date, [String: Any])] = records
            .compactMap { props in parseTime(props).map { ($0, props) } }
            .sorted { $0.0 < $1.0 }
        guard let (t, p) = recs.last else { return nil }

        let start = dayStart(now: now, timezone: timezone)
        let nowUnix = Int(floor(now.timeIntervalSince1970))
        let nowDate = Date(timeIntervalSince1970: TimeInterval(nowUnix))
        let window = recs.filter { $0.0 > start && $0.0 <= nowDate }

        var activeMinute = minute
        var tm = minute.flatMap(parseTime)
        if tm == nil || tm! <= t {
            activeMinute = nil
            tm = nil
        }

        func pickValue(_ key: String) -> (Double?, String) {
            if let activeMinute, let v = numFlagged(activeMinute, key) {
                return (v, "minute")
            }
            return (num(p, key), "hourly")
        }

        let (tempVal, tempFrom) = pickValue("air_temp")
        let (dewVal, dewFrom) = pickValue("dwpt_temp")
        let (humVal, humFrom) = pickValue("rel_hum")
        let (gustVal, gustFrom) = pickValue(gustKey)

        let minWind = activeMinute.map { wind($0, numFlagged) } ?? (nil, nil)
        let (windVal, windDirVal, windFrom): (Double?, Double?, String)
        if let w = minWind.0 {
            (windVal, windDirVal, windFrom) = (w, minWind.1, "minute")
        } else {
            let hw = wind(p, num)
            (windVal, windDirVal, windFrom) = (hw.0, hw.1, "hourly")
        }

        let inUse = [tempFrom, dewFrom, humFrom, windFrom, gustFrom].contains("minute")
        let observed = (inUse ? tm : nil) ?? t
        let mslp = num(p, "mslp")
        let change = num(p, "pres_tend_amt_pst3hrs")

        let highs = window.compactMap { num($0.1, "max_air_temp_pst1hr") }
        let lows = window.compactMap { num($0.1, "min_air_temp_pst1hr") }
        let rain = window.map { num($0.1, "pcpn_amt_pst1hr") }
        let hoursDue: Int
        if let lastWin = window.last {
            hoursDue = Int(floor(lastWin.0.timeIntervalSince(start) / 3600.0))
        } else {
            hoursDue = 0
        }
        let uniqueWinTimes = Set(window.map(\.0))
        let complete = uniqueWinTimes.count >= hoursDue

        var distKM: Double?
        if let coords = geometry?["coordinates"] as? [Any], coords.count >= 2,
           let lon = finiteDouble(coords[0]), let lat = finiteDouble(coords[1]) {
            distKM = PointDays.roundHalfToEven(
                NearestStation.distanceKM(placeLatitude, placeLongitude, lat, lon),
                decimals: 1
            )
        }

        let precipSoFar: Double?
        if !rain.isEmpty && complete && rain.allSatisfy({ $0 != nil }) {
            let total = rain.compactMap { $0 }.reduce(0.0, +)
            precipSoFar = PointDays.roundHalfToEven(total, decimals: 1)
        } else {
            precipSoFar = nil
        }

        let humidityInt = humVal.map { Int($0.rounded(.toNearestOrEven)) }
        let windDirInt = windDirVal.map { ((Int($0.rounded(.toNearestOrEven)) % 360) + 360) % 360 }

        let precipNowVal = precipNow(minutes: minutes, hourly: p, nowUnix: nowUnix)

        // Only when snow alone fell: its depth, so the app can say cm instead of mm.
        let precipHour = PointDays.roundHalfToEven(num(p, "pcpn_amt_pst1hr"), decimals: 1)
        let snowToday = (precipSoFar ?? 0) > 0 ? fellAsSnow(window.map(\.1)) : nil
        let snowHour = fellAsSnow([p]) ?? (snowToday != nil && precipHour == 0 ? 0 : nil)

        return NowPayload(
            observedAt: formatISOUTC(Int(floor(observed.timeIntervalSince1970))),
            fetchedAt: formatISOUTC(nowUnix),
            source: source,
            station: StationPayload(
                network: network,
                id: station.id,
                name: station.name,
                distanceKM: distKM
            ),
            valuesFrom: ValuesFromPayload(
                minuteAt: (inUse ? tm : nil).map { formatISOUTC(Int(floor($0.timeIntervalSince1970))) },
                hourlyAt: formatISOUTC(Int(floor(t.timeIntervalSince1970))),
                temp: tempFrom,
                dewPoint: dewFrom,
                humidity: humFrom,
                wind: windFrom,
                gust: gustFrom
            ),
            temp: PointDays.roundHalfToEven(tempVal, decimals: 1),
            dewPoint: PointDays.roundHalfToEven(dewVal, decimals: 1),
            humidity: humidityInt,
            windKMH: PointDays.roundHalfToEven(windVal, decimals: 1),
            windDirDeg: windDirInt,
            gustKMH: PointDays.roundHalfToEven(gustVal, decimals: 1),
            pressureKPA: mslp.flatMap { PointDays.roundHalfToEven($0 / 10.0, decimals: 2) },
            pressureTendency: tendency(code: num(p, "pres_tend_char_pst3hrs"), changeHPA: change),
            pressureChange3hKPA: change.flatMap { PointDays.roundHalfToEven($0 / 10.0, decimals: 2) },
            precip1hMM: PointDays.roundHalfToEven(num(p, "pcpn_amt_pst1hr"), decimals: 1),
            highSoFar: highs.max().flatMap { PointDays.roundHalfToEven($0, decimals: 1) },
            lowSoFar: lows.min().flatMap { PointDays.roundHalfToEven($0, decimals: 1) },
            precipSoFarMM: precipSoFar,
            soFarSince: formatISOUTC(Int(floor(start.timeIntervalSince1970))),
            soFarHours: window.count,
            snow1hCM: PointDays.roundHalfToEven(snowHour, decimals: 1),
            snowSoFarCM: PointDays.roundHalfToEven(snowToday, decimals: 1),
            precipNow: precipNowVal,
            condition: nil,
            basis: nil
        )
    }

    /// Wet-bulb, Stull (2011), as `wxc.phase.wet_bulb`.
    private static func wetBulb(_ t: Double, _ rh: Double) -> Double {
        let first = t * atan(0.151977 * (rh + 8.313659).squareRoot()) + atan(t + rh) - atan(rh - 1.676331)
        return first + 0.00391838 * pow(rh, 1.5) * atan(0.023101 * rh) - 4.686035
    }

    /// New snow in cm when every wet hour was cold enough for snow alone, else nil (`wxc.phase.fell_as_snow`).
    static func fellAsSnow(_ records: [[String: Any]]) -> Double? {
        var total: Double?
        for p in records {
            guard let mm = num(p, "pcpn_amt_pst1hr"), mm >= 0.1 else { continue }
            guard let t = num(p, "air_temp"), let rh = num(p, "rel_hum") else { return nil }
            let tw = wetBulb(t, rh)
            guard tw <= 0.5 else { return nil }
            let melt = 0.5 * min(max((tw + 0.5) / 1.5, 0), 1)
            total = (total ?? 0) + max(mm - melt, 0)
        }
        return total
    }

    private static func precipNow(
        minutes: [[String: Any]],
        hourly: [String: Any]?,
        nowUnix: Int
    ) -> PrecipNowPayload? {
        let recs: [(Date, [String: Any])] = minutes
            .compactMap { props in parseTime(props).map { ($0, props) } }
            .sorted { $0.0 < $1.0 }
        guard let (t, m) = recs.last else { return nil }
        if Double(nowUnix) - t.timeIntervalSince1970 > Double(minuteFreshMinutes * 60) {
            return nil
        }

        let gauge = flagged(m, "pcpn_amt_pst10mts")
        let windowStart = t.addingTimeInterval(-600)
        let window = recs.filter { $0.0 > windowStart && $0.0 <= t }.map(\.1)
        let tips = window.compactMap { numFlagged($0, "rnfl_amt_pst1mt") }
        let bucket: Double? = tips.count >= 8
            ? PointDays.roundHalfToEven(tips.reduce(0.0, +), decimals: 1)
            : nil
        let tipped = (bucket ?? -1.0) >= fallingTipMM

        let falling: Bool?
        if gauge == nil && bucket == nil {
            falling = nil
        } else {
            falling = ((gauge ?? -1.0) >= fallingGaugeMM) || tipped
        }

        var wb = flagged(m, "wetblb_temp")
        var wbFrom: String? = "minute"
        if wb == nil, let hourly {
            wb = flagged(hourly, "wetblb_temp")
            wbFrom = "hourly"
        }
        if wb == nil {
            wbFrom = nil
        }

        var air = numFlagged(m, "air_temp")
        if air == nil, let hourly {
            air = num(hourly, "air_temp")
        }

        return PrecipNowPayload(
            observedAt: formatISOUTC(Int(floor(t.timeIntervalSince1970))),
            falling: falling,
            phase: falling == true ? phaseOf(wetBulb: wb, airTemp: air, tipped: tipped) : nil,
            gauge10MinMM: PointDays.roundHalfToEven(gauge, decimals: 1),
            rainGauge10MinMM: bucket,
            wetBulb: PointDays.roundHalfToEven(wb, decimals: 1),
            wetBulbFrom: wbFrom,
            airTemp: PointDays.roundHalfToEven(air, decimals: 1)
        )
    }

    // MARK: - Internals: nowcast.condition & nowcast.now_forecast

    private struct ForecastHour {
        let wet: Bool?
        let phase: String?
        let cloud: Int?
        let hour: String
    }

    private static func nowForecast(
        sources: [String: PointRequest.SourceSeries],
        runs: [String: Int],
        nowUnix: Int
    ) -> ForecastHour? {
        // Filter late runs (24h), matching nowcast.load_sources().
        let pool = PointRequest.sources.map(\.id).filter { sources[$0] != nil }
        guard !pool.isEmpty else { return nil }
        let runByID: [String: Int] = Dictionary(uniqueKeysWithValues: pool.map { ($0, runs[$0] ?? nowUnix) })
        guard let newest = runByID.values.max() else { return nil }
        let active = pool.filter { newest - (runByID[$0] ?? nowUnix) <= PointHourly.lateRunHours * 3600 }
        guard !active.isEmpty else { return nil }

        // Nearest whole UTC hour to `now`, matching nowcast.now_forecast().
        let roundedUnix = floorToHour(nowUnix + 1800)
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let date = Date(timeIntervalSince1970: TimeInterval(roundedUnix))
        let c = calendar.dateComponents([.year, .month, .day, .hour], from: date)
        let key = String(format: "%04d-%02d-%02dT%02d:00", c.year ?? 0, c.month ?? 0, c.day ?? 0, c.hour ?? 0)
        let isoHour = String(format: "%04d-%02d-%02dT%02d:00:00Z", c.year ?? 0, c.month ?? 0, c.day ?? 0, c.hour ?? 0)

        var precs: [String: Double] = [:]
        var snows: [String: Double] = [:]
        var clouds: [Double?] = []

        for id in active {
            guard let series = sources[id] else { continue }
            if let idx = series.time.firstIndex(where: { String($0.prefix(13)) + ":00" == key }) {
                if let pList = series.values["precipitation"], idx < pList.count, let p = pList[idx], p.isFinite {
                    precs[id] = p
                }
                if let sList = series.values["snowfall"], idx < sList.count, let s = sList[idx], s.isFinite {
                    snows[id] = s
                }
                if let cList = series.values["cloud_cover"], idx < cList.count, let cl = cList[idx], cl.isFinite {
                    clouds.append(cl)
                }
            }
        }

        let wetSrc = precs.filter { $0.value >= wetHourMM }.map(\.key)
        var shares: [Double?] = []
        for id in wetSrc {
            if let p = precs[id], p > 0, let sn = snows[id] {
                shares.append(min(1.0, sn / PointConditions.snowWaterRatio / p))
            }
        }

        let chance: Double? = precs.isEmpty ? nil : Double(wetSrc.count) / Double(precs.count)
        let wet: Bool? = chance.map { $0 >= 0.5 }
        let phase: String? = (wet == true) ? PointConditions.phaseFromShare(PointHourly.median(shares)) : nil
        let cloud: Int? = PointHourly.median(clouds).map { Int($0.rounded(.toNearestOrEven)) }

        return ForecastHour(wet: wet, phase: phase, cloud: cloud, hour: isoHour)
    }

    private static func condition(
        for nowBlock: NowPayload,
        forecastHour fc: ForecastHour?
    ) -> (ConditionPayload, [String: String]) {
        let pn = nowBlock.precipNow
        let falling: Bool?
        let fallingBasis: String?
        if let pnFalling = pn?.falling {
            falling = pnFalling
            fallingBasis = "measured"
        } else {
            falling = fc?.wet
            fallingBasis = (fc?.wet != nil) ? "forecast" : nil
        }

        var phase: String? = nil
        var phaseBasis: String? = nil
        if falling == true {
            if fallingBasis == "measured", let pnPhase = pn?.phase, !pnPhase.isEmpty {
                phase = pnPhase
                phaseBasis = "measured"
            } else if let fcPhase = fc?.phase, !fcPhase.isEmpty {
                phase = fcPhase
                phaseBasis = "forecast"
            }
        }

        let cloud = fc?.cloud
        let cls: String?
        let clsBasis: String?
        if falling == true {
            cls = phase
            clsBasis = phaseBasis
        } else {
            cls = (falling != nil) ? PointConditions.skyClass(cloud.map(Double.init)) : nil
            clsBasis = (cls != nil) ? "forecast" : nil
        }

        let cond = ConditionPayload(
            conditionClass: cls,
            falling: falling,
            phase: phase,
            cloudPct: cloud,
            forecastHour: fc?.hour,
            method: nowcastMethod
        )

        var basis: [String: String] = [:]
        if nowBlock.temp != nil { basis["temp"] = "measured" }
        if nowBlock.dewPoint != nil { basis["dew_point"] = "measured" }
        if nowBlock.humidity != nil { basis["humidity"] = "measured" }
        if nowBlock.windKMH != nil { basis["wind_kmh"] = "measured" }
        if nowBlock.windDirDeg != nil { basis["wind_dir_deg"] = "measured" }
        if nowBlock.gustKMH != nil { basis["gust_kmh"] = "measured" }
        if nowBlock.pressureKPA != nil { basis["pressure_kpa"] = "measured" }
        if nowBlock.pressureTendency != nil { basis["pressure_tendency"] = "measured" }
        if nowBlock.pressureChange3hKPA != nil { basis["pressure_change_3h_kpa"] = "measured" }
        if nowBlock.precip1hMM != nil { basis["precip_1h_mm"] = "measured" }
        if nowBlock.highSoFar != nil { basis["high_so_far"] = "measured" }
        if nowBlock.lowSoFar != nil { basis["low_so_far"] = "measured" }
        if nowBlock.precipSoFarMM != nil { basis["precip_so_far_mm"] = "measured" }
        if let clsBasis { basis["condition"] = clsBasis }
        if let fallingBasis { basis["falling"] = fallingBasis }
        if let phaseBasis { basis["phase"] = phaseBasis }
        if cloud != nil { basis["cloud_pct"] = "forecast" }

        return (cond, basis)
    }

    // MARK: - Helpers

    private static func isBool(_ value: Any) -> Bool {
        guard let num = value as? NSNumber else { return false }
        return CFGetTypeID(num) == CFBooleanGetTypeID()
    }

    private static func isTrueBool(_ value: Any?) -> Bool {
        guard let value, isBool(value), let b = value as? Bool else { return false }
        return b
    }

    private static func stringID(_ value: Any?) -> String? {
        guard let value, !(value is NSNull) else { return nil }
        if let s = value as? String { return s }
        if isBool(value) { return nil }
        if let n = value as? NSNumber { return n.stringValue }
        return String(describing: value)
    }

    private static func finiteDouble(_ value: Any?) -> Double? {
        guard let value, !(value is NSNull), !isBool(value) else { return nil }
        guard let n = value as? NSNumber else { return nil }
        let d = n.doubleValue
        return d.isFinite ? d : nil
    }

    private static func intFlag(_ value: Any?) -> Int? {
        guard let d = finiteDouble(value), floor(d) == d else { return nil }
        return Int(d)
    }

    private static func num(_ props: [String: Any], _ key: String) -> Double? {
        guard let v = finiteDouble(props[key]) else { return nil }
        if let rawQA = props["\(key)-qa"], !(rawQA is NSNull) {
            guard intFlag(rawQA) == qaGood else { return nil }
        }
        return v
    }

    private static func numFlagged(_ props: [String: Any], _ key: String) -> Double? {
        guard intFlag(props["\(key)-qa"]) == qaGood else { return nil }
        return num(props, key)
    }

    private static func wind(
        _ props: [String: Any],
        _ reader: ([String: Any], String) -> Double?
    ) -> (Double?, Double?) {
        var spd = reader(props, windKey)
        var dir = num(props, windDirKey)
        if spd == nil {
            spd = reader(props, wind10Key)
            dir = num(props, windDir10Key)
        }
        return (spd, dir)
    }

    private static func flagged(_ props: [String: Any], _ key: String, flag: Int = derivedFlag) -> Double? {
        guard intFlag(props["\(key)-data_flag-value"]) == flag else { return nil }
        return finiteDouble(props[key])
    }

    private static func parseTime(_ props: [String: Any]) -> Date? {
        guard let s = props["date_tm-value"] as? String else { return nil }
        return parseISO8601(s)
    }

    static func parseISO8601(_ s: String) -> Date? {
        let withFrac = ISO8601DateFormatter()
        withFrac.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let d = withFrac.date(from: s) { return d }
        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        return plain.date(from: s)
    }

    private static func floorToHour(_ unix: Int) -> Int {
        let rem = ((unix % 3600) + 3600) % 3600
        return unix - rem
    }

    private static func formatISOUTC(_ unix: Int) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let date = Date(timeIntervalSince1970: TimeInterval(unix))
        let c = calendar.dateComponents([.year, .month, .day, .hour, .minute, .second], from: date)
        return String(
            format: "%04d-%02d-%02dT%02d:%02d:%02dZ",
            c.year ?? 0, c.month ?? 0, c.day ?? 0,
            c.hour ?? 0, c.minute ?? 0, c.second ?? 0
        )
    }
}
