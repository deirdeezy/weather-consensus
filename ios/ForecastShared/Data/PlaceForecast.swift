import Foundation

// Swift models for the published place file, schema version 1.
// Contract: docs/JSON_SCHEMA.md and docs/place-v1.schema.json.
// Reader rules followed here:
// - Unknown fields are ignored (synthesized Decodable never rejects extra keys).
// - Every field the schema allows to be null is optional, so a null shows as a dash, never a crash.
// - `tier` is a plain string; `CertaintyTier` works out a fallback from `certainty`.
// - Units are metric (deg C, mm, percent).

/// One published file: the forecast for one place, days 1 to 14.
nonisolated struct PlaceForecast: Codable, Equatable, Sendable {
    let schemaVersion: Int
    let place: Place
    let issuedAt: Date
    let issueDate: LocalDate
    let newestRunAt: Date?
    let freshDataAt: Date?
    let stale: Bool
    let staleAfterHours: Double
    let weightsAsOf: LocalDate?
    let units: Units
    let sources: [Source]
    private(set) var days: [Day]
    let credits: [Credit]
    /// Latest station observation. Only places with an approved station have it (docs/JSON_SCHEMA.md).
    let now: StationObservation?
    /// Each source's track record and habit fix. Older files do not have it (docs/JSON_SCHEMA.md).
    let trackRecord: TrackRecord?
    /// Pointer to the place's backtest file (the tested card). Only places with a backtest have it.
    let backtestFile: BacktestRef?
    // Beta (28 Nov 2026), unverified: Data/BetaForecast.swift.
    let today: TodayForecast?
    let hourly: ForecastSeries?
    let blocks: ForecastSeries?
    let verification: Verification?
    /// Where each day's normal comes from (29 Nov 2026).
    var normals: NormalsInfo? = nil
    /// Environment Canada's fog and mist forecast and fog advisories, as issued (29 Nov 2026).
    var fog: FogForecast? = nil
    /// Environment Canada's alerts for the place, as sent, and when they were last checked (30 Nov 2026).
    var alerts: EcccAlerts? = nil
    /// The hourly entries, then the 3-hour blocks, as the strip shows them (beta, unverified). Worked out once here, from
    /// two fields that never change: one page draw reads it about 20 times. Not in the file, so not in `CodingKeys`.
    let hourlyStrip: [ForecastHour]

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case place
        case issuedAt = "issued_at"
        case issueDate = "issue_date"
        case newestRunAt = "newest_run_at"
        case freshDataAt = "fresh_data_at"
        case stale
        case staleAfterHours = "stale_after_hours"
        case weightsAsOf = "weights_as_of"
        case units, sources, days, credits, now
        case trackRecord = "track_record"
        case backtestFile = "backtest_file"
        case today, hourly, blocks, verification, normals, fog, alerts
    }

    init(schemaVersion: Int, place: Place, issuedAt: Date, issueDate: LocalDate, newestRunAt: Date?,
         freshDataAt: Date?, stale: Bool, staleAfterHours: Double, weightsAsOf: LocalDate?, units: Units,
         sources: [Source], days: [Day], credits: [Credit], now: StationObservation? = nil,
         trackRecord: TrackRecord? = nil, backtestFile: BacktestRef? = nil, today: TodayForecast? = nil,
         hourly: ForecastSeries? = nil, blocks: ForecastSeries? = nil, verification: Verification? = nil,
         normals: NormalsInfo? = nil, fog: FogForecast? = nil, alerts: EcccAlerts? = nil) {
        self.schemaVersion = schemaVersion
        self.place = place
        self.issuedAt = issuedAt
        self.issueDate = issueDate
        self.newestRunAt = newestRunAt
        self.freshDataAt = freshDataAt
        self.stale = stale
        self.staleAfterHours = staleAfterHours
        self.weightsAsOf = weightsAsOf
        self.units = units
        self.sources = sources
        self.days = days
        self.credits = credits
        self.now = now
        self.trackRecord = trackRecord
        self.backtestFile = backtestFile
        self.today = today
        self.hourly = hourly
        self.blocks = blocks
        self.verification = verification
        self.normals = normals
        self.fog = fog
        self.alerts = alerts
        hourlyStrip = Self.strip(hourly, blocks)
    }

    /// As synthesized, except `now`, `track_record` and `backtest_file`: optional, and a block that cannot be read is dropped
    /// (logged nowhere, shown as not there) so it can never cost the forecast.
    init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        schemaVersion = try c.decode(Int.self, forKey: .schemaVersion)
        place = try c.decode(Place.self, forKey: .place)
        issuedAt = try c.decode(Date.self, forKey: .issuedAt)
        issueDate = try c.decode(LocalDate.self, forKey: .issueDate)
        newestRunAt = try c.decodeIfPresent(Date.self, forKey: .newestRunAt)
        freshDataAt = try c.decodeIfPresent(Date.self, forKey: .freshDataAt)
        stale = try c.decode(Bool.self, forKey: .stale)
        staleAfterHours = try c.decode(Double.self, forKey: .staleAfterHours)
        weightsAsOf = try c.decodeIfPresent(LocalDate.self, forKey: .weightsAsOf)
        units = try c.decode(Units.self, forKey: .units)
        sources = try c.decode([Source].self, forKey: .sources)
        days = try c.decode([Day].self, forKey: .days)
        credits = try c.decode([Credit].self, forKey: .credits)
        now = c.lenient(StationObservation.self, .now)
        trackRecord = c.lenient(TrackRecord.self, .trackRecord)
        backtestFile = c.lenient(BacktestRef.self, .backtestFile)
        today = c.lenient(TodayForecast.self, .today)
        hourly = c.lenient(ForecastSeries.self, .hourly)
        blocks = c.lenient(ForecastSeries.self, .blocks)
        hourlyStrip = Self.strip(hourly, blocks)
        verification = c.lenient(Verification.self, .verification)
        normals = c.lenient(NormalsInfo.self, .normals)
        fog = c.lenient(FogForecast.self, .fog)
        alerts = c.lenient(EcccAlerts.self, .alerts)
        // Certainty only where a truth station checks the numbers (to-do #58): a file that gives one anyway is refused.
        if !place.hasStation { days = days.map(\.withoutCertainty) }
        // A town blend (to-do #71) scores only some days: Certainty only where the file marks the high as scored.
        days = days.map { $0.highScored ? $0 : $0.withoutCertainty }
        // A block that is present (even null) but cannot be read says "not checked", never nothing (to-do #56, #99).
        if alerts == nil, c.contains(.alerts) {
            alerts = .unreadable
        }
    }

    /// The forecast models in the file, each once: `sources` and any model with weight on a day, the climate normal
    /// left out (to-do #58). The footer's N, the no-station note and the widgets all count these.
    var modelIDs: [String] {
        var seen = Set<String>()
        let ids = sources.map(\.id) + days.flatMap { $0.weights.filter { $0.weight > 0 }.map(\.id) }
        return ids.filter { $0 != "normal" && seen.insert($0).inserted }
    }

    /// A forecast the phone fetched from Open-Meteo for a searched place or the current location (`PointForecast`).
    /// Its reply carries no model run time, so its data time is unknown.
    var isPointForecast: Bool {
        place.id == PlaceForecast.pointID || place.id.hasPrefix("\(PlaceForecast.pointID)-")
    }
    static let pointID = "point"

    /// Stable `ForecastStore` id (`^[a-z0-9-]+$`) for a rounded point cell.
    static func pointStorageID(latitude: Double, longitude: Double) -> String {
        let latH = Int((latitude * 100).rounded())
        let lonH = Int((longitude * 100).rounded())
        let latDir = latH < 0 ? "s" : "n"
        let lonDir = lonH < 0 ? "w" : "e"
        return "\(pointID)-\(abs(latH))\(latDir)-\(abs(lonH))\(lonDir)"
    }

    private static func strip(_ hourly: ForecastSeries?, _ blocks: ForecastSeries?) -> [ForecastHour] {
        (hourly?.entries ?? []) + (blocks?.entries ?? [])
    }

    nonisolated struct Place: Codable, Equatable, Sendable {
        let id: String
        let name: String
        let lat: Double
        let lon: Double
        let elevationM: Double?
        let timezone: String?
        let truthStation: TruthStation?
        /// True for every place without its own truth station, whatever the file says (see `init(from:)`).
        let consensusOnly: Bool

        enum CodingKeys: String, CodingKey {
            case id, name, lat, lon
            case elevationM = "elevation_m"
            case timezone
            case truthStation = "truth_station"
            case consensusOnly = "consensus_only"
        }
    }

    nonisolated struct TruthStation: Codable, Equatable, Sendable {
        let network: String
        let id: String
        let name: String
        /// A town blend (to-do #71): the town station behind the habit fix and Certainty. Weights come from `name`.
        var townCorrection: StationRef? = nil

        enum CodingKeys: String, CodingKey {
            case network, id, name
            case townCorrection = "town_correction"
        }
    }

    nonisolated struct StationRef: Codable, Equatable, Sendable {
        let network: String
        let id: String
        let name: String
    }

    /// Which of a day's values come from the place's track record (to-do #71). Only a town blend's file has it.
    nonisolated struct DayScored: Codable, Equatable, Sendable {
        let high: Bool
        let low: Bool
        let precip: Bool
    }

    nonisolated struct Units: Codable, Equatable, Sendable {
        let temperature: String
        let precipitation: String
        let chance: String
    }

    nonisolated struct Source: Codable, Equatable, Sendable {
        let id: String
        let label: String
    }

    nonisolated struct SourceHigh: Codable, Equatable, Sendable {
        let id: String
        let high: Double
        let weight: Double
    }

    nonisolated struct Day: Codable, Equatable, Sendable, Identifiable {
        /// Lead day, 1 to 14.
        let day: Int
        let date: LocalDate
        /// Consensus high, deg C.
        let high: Double?
        /// Consensus low, deg C.
        let low: Double?
        /// Consensus precipitation amount, mm.
        let precipMM: Double?
        /// Chance of 1 mm or more, percent.
        let precipChance: Int?
        /// Chance the day's high lands within 2 deg C of `high`, percent (capped at 99, to-do #100).
        let certainty: Int?
        /// As published: "High", "Medium" or "Low" today. Other values are allowed.
        let tier: String?
        /// Weights for the high, largest first.
        let weights: [Weight]
        /// Beta (28 Nov 2026), unverified: the day's general weather over its climate day.
        var conditionRaw: String? = nil
        /// The 1991 to 2020 normal for the date (29 Nov 2026), for comparison only.
        var normal: DayNormal? = nil
        /// Beta (29 Nov 2026), unverified: on a wet day, the share of `precipMM` falling as snow, 0 to 1.
        var snowShare: Double? = nil
        /// Beta (22 Dec 2026), unverified: new snow expected, cm, less melting near freezing. Nil in older files.
        var snowCM: Double? = nil
        /// A town blend's day (to-do #71): which values are scored. Nil everywhere else.
        var scored: DayScored? = nil
        /// Each deterministic source's raw numbers for the day (10 Dec 2026). Nil in older files.
        var bySource: [SourceValues]? = nil
        /// Display only. The raw bySource values have not had their usual error removed.
        var highBySource: [SourceHigh]? = nil
        /// Beta (11 Dec 2026), unverified: true on a cloudy day (days 1 to 3) when enough models show a sunny spell in daylight.
        var skyBreaks: Bool? = nil

        /// False on a day whose high the file marks as a plain average (a town blend's days 8 to 14): no Certainty,
        /// an empty ring. True when the file says nothing (every value scored at a station place, as before).
        var highScored: Bool { scored?.high ?? true }

        var id: Int { day }
        var condition: WeatherCondition? { WeatherCondition(raw: conditionRaw) }
        var hasSunnyBreaks: Bool { condition == .cloudy && skyBreaks == true }

        /// The tier to show: the published one when the app knows it, otherwise worked out from `certainty`.
        var certaintyTier: CertaintyTier? {
            if let tier, let known = CertaintyTier(rawValue: tier) { return known }
            return certainty.map(CertaintyTier.init(certainty:))
        }

        enum CodingKeys: String, CodingKey {
            case day, date, high, low
            case precipMM = "precip_mm"
            case precipChance = "precip_chance"
            case certainty, tier, weights
            case conditionRaw = "condition"
            case normal
            case snowShare = "snow_share"
            case snowCM = "snow_cm"
            case scored
            case bySource = "by_source"
            case highBySource = "high_by_source"
            case skyBreaks = "sky_breaks"
        }
    }

    /// One deterministic source's raw numbers for a day (`by_source`, added 10 Dec 2026).
    /// Values are raw model outputs before any habit fix, for display only.
    nonisolated struct SourceValues: Codable, Equatable, Sendable, Identifiable {
        let id: String
        let high: Double?
        let low: Double?
        let precipMM: Double?

        init(id: String, high: Double? = nil, low: Double? = nil, precipMM: Double? = nil) {
            self.id = id
            self.high = high
            self.low = low
            self.precipMM = precipMM
        }

        enum CodingKeys: String, CodingKey {
            case id, high, low
            case precipMM = "precip_mm"
        }
    }

    nonisolated struct Weight: Codable, Equatable, Sendable {
        let id: String
        let weight: Double
    }

    nonisolated struct Credit: Codable, Equatable, Sendable {
        let text: String
        let licence: String
        let url: String
        let licenceURL: String?

        enum CodingKeys: String, CodingKey {
            case text, licence, url
            case licenceURL = "licence_url"
        }
    }
}

/// Certainty tiers (locked): High 75%+, Medium 50 to 74%, Low under 50%.
nonisolated enum CertaintyTier: String, Codable, Sendable, CaseIterable {
    case high = "High"
    case medium = "Medium"
    case low = "Low"

    init(certainty: Int) {
        switch certainty {
        case 75...: self = .high
        case 50..<75: self = .medium
        default: self = .low
        }
    }
}

/// A calendar date with no time or time zone, as published (`YYYY-MM-DD`).
/// Dates in the file are ECCC climate days, so they are kept as plain dates.
nonisolated struct LocalDate: Codable, Hashable, Comparable, Sendable, CustomStringConvertible {
    let year: Int
    let month: Int
    let day: Int

    init?(_ text: String) {
        let parts = text.split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 3, parts[0].count == 4, parts[1].count == 2, parts[2].count == 2,
              let year = Int(parts[0]), let month = Int(parts[1]), let day = Int(parts[2]),
              (1...12).contains(month), (1...31).contains(day)
        else { return nil }
        self.year = year
        self.month = month
        self.day = day
    }

    init(from decoder: any Decoder) throws {
        let container = try decoder.singleValueContainer()
        let text = try container.decode(String.self)
        guard let date = LocalDate(text) else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "Expected YYYY-MM-DD, got \(text)")
        }
        self = date
    }

    func encode(to encoder: any Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode(description)
    }

    /// The calendar date of a moment in a time zone.
    static func of(_ date: Date, in timeZone: TimeZone) -> LocalDate {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        return of(date, on: calendar)
    }

    /// The same with a calendar already set to the zone, for a loop over many moments.
    static func of(_ date: Date, on calendar: Calendar) -> LocalDate {
        let c = calendar.dateComponents([.year, .month, .day], from: date)
        return LocalDate(year: c.year ?? 0, month: c.month ?? 0, day: c.day ?? 0)
    }

    private init(year: Int, month: Int, day: Int) {
        self.year = year
        self.month = month
        self.day = day
    }

    var description: String {
        String(format: "%04d-%02d-%02d", year, month, day)
    }

    /// Midnight UTC on this date. Format it with a UTC time zone so the day never shifts.
    var utcMidnight: Date? {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        return calendar.date(from: DateComponents(year: year, month: month, day: day))
    }

    static func tomorrow(at now: Date, in zone: TimeZone) -> LocalDate {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let midnight = calendar.dateInterval(of: .day, for: now)!.end
        return .of(midnight, in: zone)
    }

    static func < (lhs: LocalDate, rhs: LocalDate) -> Bool {
        (lhs.year, lhs.month, lhs.day) < (rhs.year, rhs.month, rhs.day)
    }
}

extension PlaceForecast.Place {
    /// Places that have no open truth station (owner, 30 Nov 2026), even if a file says otherwise.
    /// Terrace left the list on 4 Dec 2026 (to-do #71): Terrace A (airport) and the town air station check it.
    /// MK Bay Marina left it on 23 Dec 2026: Kitimat Haisla Village, 0.8 km away, checks its highs and lows.
    nonisolated static let noStationIDs: Set<String> = ["lakelse-lake"]

    /// A station checks this place's numbers, so Certainty and the blend bar may show (to-do #58).
    nonisolated var hasStation: Bool { !consensusOnly }

    /// Catalogue places that have an approved truth station, from `config/places.json` (a place with a `truth`
    /// block). A test keeps this list in step with the config.
    nonisolated static let stationPlaces: [(id: String, name: String, lat: Double, lon: Double)] = [
        ("kitimat", "Kitimat", 54.0536, -128.6336),
        ("terrace", "Terrace", 54.52167, -128.6075),
        ("mk-bay-marina", "MK Bay Marina", 53.9806, -128.652),
        ("victoria", "Victoria", 48.4284, -123.3656),
        ("powell-river", "Powell River", 49.8353, -124.5247),
        ("squamish", "Squamish", 49.7016, -123.1558),
        ("burnaby", "Burnaby", 49.2488, -122.9805),
        ("vancouver", "Vancouver", 49.2827, -123.1207),
        ("ottawa", "Ottawa", 45.4215, -75.6972),
        ("yuma", "Yuma", 32.6927, -114.6277),
    ]

    /// A town blend (to-do #71): weights from the truth station, habit fix and Certainty from a town station, and
    /// only some days scored (`Day.scored`).
    nonisolated var isTownBlend: Bool { !consensusOnly && truthStation?.townCorrection != nil }

    /// The nearest place with a station, for the no-station info (to-do #70). Nil for a place with a station, or
    /// when none is within `withinKM` (a far-off current location gets no name).
    nonisolated func nearestStationPlace(withinKM: Double = 150) -> (name: String, km: Double)? {
        guard consensusOnly else { return nil }
        return Self.stationPlaces
            .filter { $0.id != id }
            .map { (name: $0.name, km: Self.distanceKM(lat, lon, $0.lat, $0.lon)) }
            .filter { $0.km <= withinKM }
            .min { $0.km < $1.km }
    }

    /// Great-circle distance in km (haversine, mean Earth radius 6371 km).
    nonisolated static func distanceKM(_ lat1: Double, _ lon1: Double, _ lat2: Double, _ lon2: Double) -> Double {
        let r = Double.pi / 180
        let dLat = (lat2 - lat1) * r, dLon = (lon2 - lon1) * r
        let a = sin(dLat / 2) * sin(dLat / 2) + cos(lat1 * r) * cos(lat2 * r) * sin(dLon / 2) * sin(dLon / 2)
        return 6371 * 2 * atan2(sqrt(a), sqrt(1 - a))
    }

    /// The place's own clock (`timezone` in the file). Every time on screen uses it, never the device's; the device's
    /// only when the file names none or a zone the system does not know.
    nonisolated var timeZone: TimeZone { timezone.flatMap(TimeZone.init(identifier:)) ?? .current }

    /// As synthesized, except `consensus_only` is also true for a place with no truth station or a known no-station
    /// place, so nothing downstream can treat it as checked.
    nonisolated init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        let id = try c.decode(String.self, forKey: .id)
        let station = try c.decodeIfPresent(PlaceForecast.TruthStation.self, forKey: .truthStation)
        self.init(id: id, name: try c.decode(String.self, forKey: .name),
                  lat: try c.decode(Double.self, forKey: .lat), lon: try c.decode(Double.self, forKey: .lon),
                  elevationM: try c.decodeIfPresent(Double.self, forKey: .elevationM),
                  timezone: try c.decodeIfPresent(String.self, forKey: .timezone),
                  truthStation: station,
                  consensusOnly: try c.decode(Bool.self, forKey: .consensusOnly) || station == nil
                    || Self.noStationIDs.contains(id))
    }
}

extension PlaceForecast.Day {
    nonisolated var hasDailyValues: Bool { high != nil || low != nil || precipMM != nil || condition != nil }

    /// The snow and rain parts of a wet day: the published depth, or in older files the snow water at 10 to 1.
    nonisolated func snowAndRain(share: Double) -> (snowCM: Double, rainMM: Double)? {
        guard let mm = precipMM else { return nil }
        let snow = snowCM ?? mm * share
        return (snow, max(0, mm - snow))
    }

    /// The same day with no Certainty and no tier.
    nonisolated var withoutCertainty: Self {
        Self(day: day, date: date, high: high, low: low, precipMM: precipMM, precipChance: precipChance,
             certainty: nil, tier: nil, weights: weights, conditionRaw: conditionRaw, normal: normal, snowShare: snowShare,
             snowCM: snowCM, scored: scored, bySource: bySource, highBySource: highBySource, skyBreaks: skyBreaks)
    }

    /// As the synthesized decoder, plus one rule: Certainty is about the high, so a day with no high
    /// shows no Certainty and no tier, whatever the file says (docs/JSON_SCHEMA.md; files from before
    /// 27 Nov 2026 could have both). The beta condition (28 Nov 2026), snow share (29 Nov 2026) and
    /// per-source values (10 Dec 2026) are read leniently.
    nonisolated init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        let high = try c.decodeIfPresent(Double.self, forKey: .high)
        let rawCertainty = high == nil ? nil : try c.decodeIfPresent(Int.self, forKey: .certainty)
        self.init(day: try c.decode(Int.self, forKey: .day),
                  date: try c.decode(LocalDate.self, forKey: .date),
                  high: high,
                  low: try c.decodeIfPresent(Double.self, forKey: .low),
                  precipMM: try c.decodeIfPresent(Double.self, forKey: .precipMM),
                  precipChance: try c.decodeIfPresent(Int.self, forKey: .precipChance),
                  certainty: PercentCap.cap(optional: rawCertainty),
                  tier: high == nil ? nil : try c.decodeIfPresent(String.self, forKey: .tier),
                  weights: try c.decode([PlaceForecast.Weight].self, forKey: .weights),
                  conditionRaw: c.lenient(String.self, .conditionRaw),
                  normal: c.lenient(DayNormal.self, .normal),
                  snowShare: c.lenient(Double.self, .snowShare),
                  snowCM: c.lenient(Double.self, .snowCM),
                  scored: c.lenient(PlaceForecast.DayScored.self, .scored),
                  bySource: c.lenient([PlaceForecast.SourceValues].self, .bySource),
                  highBySource: high == nil ? nil : c.lenient([PlaceForecast.SourceHigh].self, .highBySource),
                  skyBreaks: c.lenient(Bool.self, .skyBreaks))
    }
}

nonisolated extension PlaceForecast {
    func localToday(at now: Date) -> TodayForecast? {
        today?.date == LocalDate.of(now, in: place.timeZone) ? today : nil
    }

    /// Published lead numbers stay intact. Lead zero is a display row for the issue date only.
    func upcomingDays(at now: Date) -> [Day] {
        let tomorrow = LocalDate.tomorrow(at: now, in: place.timeZone)
        var future = days.filter { $0.date >= tomorrow }
        if issueDate == tomorrow && !future.contains(where: { $0.date == tomorrow }) {
            let block = today?.date == tomorrow ? today : nil
            // precipChanceRest covers only the remaining hours, unlike a daily chance.
            future.insert(Day(day: 0, date: tomorrow, high: block?.high, low: block?.low,
                              precipMM: block?.precipMM, precipChance: nil, certainty: nil,
                              tier: nil, weights: [], conditionRaw: block?.conditionRaw), at: 0)
        }
        return Array(future.prefix(14))
    }
}
