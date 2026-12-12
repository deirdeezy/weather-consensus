import Foundation

/// Assembles a full plain-place forecast document (schema version 1) as JSON `Data`
/// from the piece 1 to 7 outputs (`PointRequest`, `ClimateDay`, `PointDays`, `PointHourly`,
/// `PointConditions`, `SkyBreaks`), ready for `ForecastDecoder.decode(_:)`.
///
/// Mirrors `publish.build()` (unverified plain path) and `publish.add_beta()` in
/// `backend/wxc/publish.py`, with app point-forecast credits.
nonisolated enum PointDocument {
    static let schemaVersion = 1
    static let staleAfterHours = 6
    static let verificationNote = "local track record unavailable"
    static let betaUnverified: [String] = [
        "days.condition",
        "days.snow_share",
        "days.sky_breaks",
        "today",
        "hourly",
        "blocks",
    ]
    static let dayConditionHours = "the climate day, 06 UTC to 06 UTC, the same 24 hours as the day's high, low and precipitation"
    static let betaVerificationNote = "Beta. Not yet checked against station history. No accuracy claim is made for these values (docs/BUILD_PLAN.md)."

    /// ECCC climate issue date (UTC minus 6 hours) for a moment in time, matching `publish.issue_date_at()`.
    static func climateIssueDate(for date: Date) -> LocalDate {
        let nowUnix = Int(floor(date.timeIntervalSince1970))
        let shifted = Date(timeIntervalSince1970: TimeInterval(nowUnix + ClimateDay.offsetHours * 3600))
        return LocalDate.of(shifted, in: .gmt)
    }

    static let ecccCredit = PlaceForecast.Credit(
        text: "Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.",
        licence: "ECCC Data Servers End-use Licence",
        url: "https://eccc-msc.github.io/open-data/licence/readme_en/",
        licenceURL: "https://eccc-msc.github.io/open-data/licence/readme_en/"
    )

    /// Credits for a point forecast: Open-Meteo CC BY 4.0, ECCC when a station `now` block is included,
    /// plus the "changes made" notice carrying the UK Met Office CC BY-SA 4.0 share-alike credit when `ukmo_seamless` is used.
    static func credits(for usedModels: Set<String>, hasNow: Bool = false) -> [PlaceForecast.Credit] {
        let openMeteo = PlaceForecast.Credit(
            text: "Weather data by Open-Meteo.com",
            licence: "CC BY 4.0",
            url: "https://open-meteo.com/",
            licenceURL: "https://creativecommons.org/licenses/by/4.0/"
        )
        let summary = "Point forecasts average Open-Meteo model data in this app."
        let derived: PlaceForecast.Credit
        if usedModels.contains("ukmo_seamless") {
            derived = PlaceForecast.Credit(
                text: "\(summary) Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0.",
                licence: "CC BY-SA 4.0",
                url: "https://open-meteo.com/en/docs/ukmo-api",
                licenceURL: "https://creativecommons.org/licenses/by-sa/4.0/"
            )
        } else {
            derived = PlaceForecast.Credit(
                text: summary,
                licence: "CC BY 4.0",
                url: "https://open-meteo.com/",
                licenceURL: "https://creativecommons.org/licenses/by/4.0/"
            )
        }
        return hasNow ? [openMeteo, ecccCredit, derived] : [openMeteo, derived]
    }

    /// Build a full plain-place JSON document directly from a multi-model Open-Meteo reply.
    static func build(
        replyData: Data,
        id: String = PlaceForecast.pointID,
        name: String,
        latitude: Double,
        longitude: Double,
        timezone: String? = nil,
        runs: [String: Int] = [:],
        issuedAt: Date = .now,
        fetchedAt: Date? = nil,
        skyBreaksK: [String: Int]? = nil,
        nowBlock: PointNow.NowPayload? = nil
    ) throws -> Data {
        let replyMeta = try JSONDecoder().decode(ReplyMeta.self, from: replyData)
        let split = try PointRequest.split(replyData)
        guard !split.isEmpty else {
            throw LoadProblem.unreadable("No model values available")
        }
        return try build(
            sources: split,
            id: id,
            name: name,
            latitude: latitude,
            longitude: longitude,
            elevationM: replyMeta.elevation,
            timezone: timezone,
            runs: runs,
            issuedAt: issuedAt,
            fetchedAt: fetchedAt,
            skyBreaksK: skyBreaksK,
            nowBlock: nowBlock
        )
    }

    /// Build a full plain-place JSON document from split per-source hourly series.
    static func build(
        sources: [String: PointRequest.SourceSeries],
        id: String = PlaceForecast.pointID,
        name: String,
        latitude: Double,
        longitude: Double,
        elevationM: Double? = nil,
        timezone: String? = nil,
        runs: [String: Int] = [:],
        issuedAt: Date = .now,
        fetchedAt: Date? = nil,
        skyBreaksK: [String: Int]? = nil,
        nowBlock: PointNow.NowPayload? = nil
    ) throws -> Data {
        let daysResult = PointDays.build(
            sources: sources,
            runs: runs,
            issuedAt: issuedAt,
            latitude: latitude,
            longitude: longitude,
            skyBreaksK: skyBreaksK
        )
        guard !daysResult.sources.isEmpty else {
            throw LoadProblem.unreadable("No model values available")
        }
        // Owner rule (11 Dec 2026): nudge hourly forecast only when the station is within 10 km.
        let hourlyNow: PointNow.NowPayload? = (nowBlock?.shouldNudgeHourly == true) ? nowBlock : nil
        let hourlyResult = PointHourly.build(
            sources: sources,
            runs: runs,
            issuedAt: issuedAt,
            days: daysResult,
            nowBlock: hourlyNow
        )

        let nowUnix = Int(floor(issuedAt.timeIntervalSince1970))
        let freshUnix: Int? = sources.isEmpty ? nil : Int(floor((fetchedAt ?? issuedAt).timeIntervalSince1970))
        let stale = freshUnix.map { nowUnix - $0 > staleAfterHours * 3600 } ?? true

        var usedModels = Set(daysResult.sources.map(\.id))
        usedModels.formUnion(hourlyResult.hourly.bySource.keys)
        if let blocks = hourlyResult.blocks {
            usedModels.formUnion(blocks.bySource.keys)
        }

        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt

        let unverified = nowBlock != nil ? betaUnverified + ["now.condition"] : betaUnverified

        let payload = DocumentPayload(
            schemaVersion: schemaVersion,
            place: PlacePayload(
                id: id,
                name: name,
                lat: latitude,
                lon: longitude,
                elevationM: elevationM,
                timezone: timezone,
                consensusOnly: true,
                verificationNote: verificationNote
            ),
            issuedAt: formatISOUTC(nowUnix, calendar: calendar),
            issueDate: climateIssueDate(for: issuedAt).description,
            newestRunAt: daysResult.newestRunAt,
            freshDataAt: freshUnix.map { formatISOUTC($0, calendar: calendar) },
            stale: stale,
            staleAfterHours: staleAfterHours,
            units: UnitsPayload(temperature: "degC", precipitation: "mm", chance: "percent"),
            sources: daysResult.sources,
            days: daysResult.days.map(DayPayload.init),
            credits: credits(for: usedModels, hasNow: nowBlock != nil),
            now: nowBlock,
            today: TodayPayload(hourlyResult.today),
            hourly: hourlyResult.hourly,
            blocks: hourlyResult.blocks,
            verification: VerificationPayload(
                verified: [],
                unverified: unverified,
                conditionsVerified: [],
                dayConditionHours: dayConditionHours,
                note: betaVerificationNote
            )
        )

        let encoder = JSONEncoder()
        encoder.outputFormatting = [.withoutEscapingSlashes]
        return try encoder.encode(payload)
    }

    // MARK: - Helpers

    private struct ReplyMeta: Decodable {
        let elevation: Double?
    }

    private static func formatISOUTC(_ unix: Int, calendar: Calendar) -> String {
        let date = Date(timeIntervalSince1970: TimeInterval(unix))
        let c = calendar.dateComponents([.year, .month, .day, .hour, .minute, .second], from: date)
        return String(
            format: "%04d-%02d-%02dT%02d:%02d:%02dZ",
            c.year ?? 0,
            c.month ?? 0,
            c.day ?? 0,
            c.hour ?? 0,
            c.minute ?? 0,
            c.second ?? 0
        )
    }

    // MARK: - Explicit-null Encodable Payloads

    private struct UnitsPayload: Encodable {
        let temperature: String
        let precipitation: String
        let chance: String
    }

    private struct PlacePayload: Encodable {
        let id: String
        let name: String
        let lat: Double
        let lon: Double
        let elevationM: Double?
        let timezone: String?
        let consensusOnly: Bool
        let verificationNote: String

        enum CodingKeys: String, CodingKey {
            case id, name, lat, lon
            case elevationM = "elevation_m"
            case timezone
            case truthStation = "truth_station"
            case consensusOnly = "consensus_only"
            case verificationNote = "verification_note"
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(id, forKey: .id)
            try c.encode(name, forKey: .name)
            try c.encode(lat, forKey: .lat)
            try c.encode(lon, forKey: .lon)
            try c.encode(elevationM, forKey: .elevationM)
            try c.encode(timezone, forKey: .timezone)
            try c.encodeNil(forKey: .truthStation)
            try c.encode(consensusOnly, forKey: .consensusOnly)
            try c.encode(verificationNote, forKey: .verificationNote)
        }
    }

    private struct DaySourceValuesPayload: Encodable {
        let id: String
        let high: Double?
        let low: Double?
        let precipMM: Double?

        init(_ source: PlaceForecast.SourceValues) {
            self.id = source.id
            self.high = source.high
            self.low = source.low
            self.precipMM = source.precipMM
        }

        enum CodingKeys: String, CodingKey {
            case id, high, low
            case precipMM = "precip_mm"
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(id, forKey: .id)
            try c.encode(high, forKey: .high)
            try c.encode(low, forKey: .low)
            try c.encode(precipMM, forKey: .precipMM)
        }
    }

    private struct DayPayload: Encodable {
        let day: Int
        let date: String
        let high: Double?
        let low: Double?
        let precipMM: Double?
        let precipChance: Int?
        let weights: [PlaceForecast.Weight]
        let sourceCounts: PointDays.SourceCounts
        let bySource: [DaySourceValuesPayload]
        let condition: String?
        let snowShare: Double?
        let skyBreaks: Bool?

        init(_ d: PointDays.Day) {
            self.day = d.day
            self.date = d.date
            self.high = d.high
            self.low = d.low
            self.precipMM = d.precipMM
            self.precipChance = d.precipChance
            self.weights = d.weights
            self.sourceCounts = d.sourceCounts
            self.bySource = d.bySource.map(DaySourceValuesPayload.init)
            self.condition = d.condition
            self.snowShare = d.snowShare
            self.skyBreaks = d.skyBreaks
        }

        enum CodingKeys: String, CodingKey {
            case day, date, high, low
            case precipMM = "precip_mm"
            case precipChance = "precip_chance"
            case certainty, tier, weights
            case sourceCounts = "source_counts"
            case bySource = "by_source"
            case condition
            case snowShare = "snow_share"
            case skyBreaks = "sky_breaks"
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(day, forKey: .day)
            try c.encode(date, forKey: .date)
            try c.encode(high, forKey: .high)
            try c.encode(low, forKey: .low)
            try c.encode(precipMM, forKey: .precipMM)
            try c.encode(precipChance, forKey: .precipChance)
            try c.encodeNil(forKey: .certainty)
            try c.encodeNil(forKey: .tier)
            try c.encode(weights, forKey: .weights)
            try c.encode(sourceCounts, forKey: .sourceCounts)
            try c.encode(bySource, forKey: .bySource)
            try c.encode(condition, forKey: .condition)
            if let snowShare {
                try c.encode(snowShare, forKey: .snowShare)
            }
            if skyBreaks == true {
                try c.encode(true, forKey: .skyBreaks)
            }
        }
    }

    private struct TodayPayload: Encodable {
        let today: PointHourly.Today

        init(_ today: PointHourly.Today) {
            self.today = today
        }

        enum CodingKeys: String, CodingKey {
            case date, hours, high, low
            case highFrom = "high_from"
            case lowFrom = "low_from"
            case precipSoFarMM = "precip_so_far_mm"
            case precipRestMM = "precip_rest_mm"
            case precipMM = "precip_mm"
            case precipChanceRest = "precip_chance_rest"
            case condition, verified
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(today.date, forKey: .date)
            try c.encode(today.hours, forKey: .hours)
            try c.encode(today.high, forKey: .high)
            try c.encode(today.low, forKey: .low)
            try c.encode(today.highFrom, forKey: .highFrom)
            try c.encode(today.lowFrom, forKey: .lowFrom)
            try c.encode(today.precipSoFarMM, forKey: .precipSoFarMM)
            try c.encode(today.precipRestMM, forKey: .precipRestMM)
            try c.encode(today.precipMM, forKey: .precipMM)
            try c.encode(today.precipChanceRest, forKey: .precipChanceRest)
            try c.encode(today.condition, forKey: .condition)
            try c.encode(today.verified, forKey: .verified)
        }
    }

    private struct VerificationPayload: Encodable {
        let verified: [String]
        let unverified: [String]
        let conditionsVerified: [String]
        let dayConditionHours: String
        let note: String

        enum CodingKeys: String, CodingKey {
            case verified, unverified
            case conditionsVerified = "conditions_verified"
            case dayConditionHours = "day_condition_hours"
            case note
        }
    }

    private struct DocumentPayload: Encodable {
        let schemaVersion: Int
        let place: PlacePayload
        let issuedAt: String
        let issueDate: String
        let newestRunAt: String?
        let freshDataAt: String?
        let stale: Bool
        let staleAfterHours: Int
        let units: UnitsPayload
        let sources: [PlaceForecast.Source]
        let days: [DayPayload]
        let credits: [PlaceForecast.Credit]
        let now: PointNow.NowPayload?
        let today: TodayPayload
        let hourly: PointHourly.Series
        let blocks: PointHourly.Series?
        let verification: VerificationPayload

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
            case scoresComputedAt = "scores_computed_at"
            case units, sources, days, credits, now, today, hourly, blocks, verification
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encode(schemaVersion, forKey: .schemaVersion)
            try c.encode(place, forKey: .place)
            try c.encode(issuedAt, forKey: .issuedAt)
            try c.encode(issueDate, forKey: .issueDate)
            try c.encode(newestRunAt, forKey: .newestRunAt)
            try c.encode(freshDataAt, forKey: .freshDataAt)
            try c.encode(stale, forKey: .stale)
            try c.encode(staleAfterHours, forKey: .staleAfterHours)
            try c.encodeNil(forKey: .weightsAsOf)
            try c.encodeNil(forKey: .scoresComputedAt)
            try c.encode(units, forKey: .units)
            try c.encode(sources, forKey: .sources)
            try c.encode(days, forKey: .days)
            try c.encode(credits, forKey: .credits)
            if let now {
                try c.encode(now, forKey: .now)
            }
            try c.encode(today, forKey: .today)
            try c.encode(hourly, forKey: .hourly)
            if let blocks {
                try c.encode(blocks, forKey: .blocks)
            }
            try c.encode(verification, forKey: .verification)
        }
    }
}
