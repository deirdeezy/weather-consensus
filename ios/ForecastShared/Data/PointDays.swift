import Foundation

/// Plain (unverified) daily consensus for any point: equal weights across models present,
/// late-run drop (`LATE_RUN_H`), precipitation chance (`WET_MM`), `weights`, `source_counts`,
/// `by_source`, `sources`, and `newest_run_at`.
///
/// Mirrors `publish.build()` (unverified path) in `backend/wxc/publish.py`.
nonisolated enum PointDays {
    /// Sources whose newest run is more than this many hours older than the newest run of any source are dropped.
    static let lateRunHours = 24

    /// Daily precipitation threshold in mm for a wet model vote (`consensus.WET_MM`).
    static let wetMM = 1.0

    /// Lead days published (`score.ALL_LEADS = range(1, 15)`).
    static let leads = 1...14

    /// Display labels from `config/sources.json`.
    static let labels: [String: String] = [
        "ecmwf_ifs": "ECMWF IFS",
        "ecmwf_aifs025_single": "ECMWF AIFS",
        "gfs_seamless": "NOAA GFS",
        "gem_seamless": "ECCC GEM (HRDPS near term)",
        "icon_seamless": "DWD ICON",
        "ukmo_seamless": "UK Met Office",
        "jma_seamless": "JMA",
        "cma_grapes_global": "CMA",
        "meteofrance_seamless": "Meteo-France",
    ]

    struct SourceCounts: Codable, Equatable, Sendable {
        let high: Int
        let low: Int
        let precip: Int
    }

    struct Day: Codable, Equatable, Sendable, Identifiable {
        let day: Int
        let date: String
        let high: Double?
        let low: Double?
        let precipMM: Double?
        let precipChance: Int?
        let certainty: Int?
        let tier: String?
        let weights: [PlaceForecast.Weight]
        let sourceCounts: SourceCounts
        let bySource: [PlaceForecast.SourceValues]
        let condition: String?
        let snowShare: Double?
        let skyBreaks: Bool?

        var id: Int { day }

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
    }

    struct Result: Codable, Equatable, Sendable {
        let days: [Day]
        let sources: [PlaceForecast.Source]
        let newestRunAt: String?

        enum CodingKeys: String, CodingKey {
            case days, sources
            case newestRunAt = "newest_run_at"
        }
    }

    private struct Pull {
        let id: String
        let byDate: [String: ClimateDay.Daily]
        let runUnix: Int
    }

    /// Build `days`, `sources`, and `newest_run_at` for an unverified point from `PointRequest.split` output.
    ///
    /// When `latitude`, `longitude`, and `skyBreaksK` are provided, `skyBreaks` is evaluated for lead days 1 to 3;
    /// when `skyBreaksK` is nil, `skyBreaks` is never set.
    static func build(
        sources: [String: PointRequest.SourceSeries],
        runs: [String: Int],
        issuedAt: Date,
        latitude: Double? = nil,
        longitude: Double? = nil,
        skyBreaksK: [String: Int]? = nil
    ) -> Result {
        let nowUnix = Int(floor(issuedAt.timeIntervalSince1970))
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt

        let shifted = Date(timeIntervalSince1970: TimeInterval(nowUnix + ClimateDay.offsetHours * 3600))
        let issueComponents = calendar.dateComponents([.year, .month, .day], from: shifted)
        let issueMidnight = calendar.date(from: issueComponents)!

        let pool = PointRequest.sources.map(\.id)
        var pulls: [Pull] = []
        pulls.reserveCapacity(pool.count)

        for id in pool {
            guard let series = sources[id], let temp = series.values["temperature_2m"] else {
                continue
            }
            let dailyRows = ClimateDay.daily(
                time: series.time,
                temp: temp,
                precip: series.values["precipitation"],
                hourEndingRain: false
            )
            let byDate = Dictionary(uniqueKeysWithValues: dailyRows.map { ($0.date, $0) })
            let runUnix = runs[id] ?? nowUnix
            pulls.append(Pull(id: id, byDate: byDate, runUnix: runUnix))
        }

        let newestRun = pulls.map(\.runUnix).max()
        let maxLagSeconds = lateRunHours * 3600
        let used = pulls.filter { pull in
            guard let newestRun else { return false }
            return newestRun - pull.runUnix <= maxLagSeconds
        }

        let hourlySources = PointConditions.loadHourlySources(sources: sources, runs: runs, issuedAt: issuedAt)
        let cloudBySource = Dictionary(uniqueKeysWithValues: hourlySources.map { ($0.id, $0.cloud) })

        var shown = Set<String>()
        var days: [Day] = []
        days.reserveCapacity(leads.count)

        for lead in leads {
            let targetDate = calendar.date(byAdding: .day, value: lead, to: issueMidnight)!
            let dateString = formatDate(targetDate, calendar: calendar)

            var tmaxPairs: [(String, Double)] = []
            var tminValues: [Double] = []
            var pcpValues: [Double] = []

            for pull in used {
                guard let row = pull.byDate[dateString] else { continue }
                if let v = row.tmax, v.isFinite {
                    tmaxPairs.append((pull.id, v))
                }
                if let v = row.tmin, v.isFinite {
                    tminValues.append(v)
                }
                if let v = row.pcp, v.isFinite {
                    pcpValues.append(v)
                }
            }

            let hi = mean(tmaxPairs.map(\.1))
            let lo = mean(tminValues)
            let mm = mean(pcpValues)

            let pop: Double?
            if pcpValues.isEmpty {
                pop = nil
            } else {
                let wetCount = pcpValues.reduce(0) { $0 + ($1 >= wetMM ? 1 : 0) }
                pop = Double(wetCount) / Double(pcpValues.count)
            }

            let weights: [PlaceForecast.Weight]
            if tmaxPairs.isEmpty {
                weights = []
            } else {
                let share = roundHalfToEven(1.0 / Double(tmaxPairs.count), decimals: 3) ?? 0.0
                weights = tmaxPairs.map { PlaceForecast.Weight(id: $0.0, weight: share) }
                for entry in weights {
                    shown.insert(entry.id)
                }
            }

            var bySource: [PlaceForecast.SourceValues] = []
            for pull in used {
                let row = pull.byDate[dateString]
                let hiM = roundHalfToEven(row?.tmax, decimals: 1)
                let loM = roundHalfToEven(row?.tmin, decimals: 1)
                let pcpM = roundHalfToEven(row?.pcp, decimals: 1).map { max(0.0, $0) }
                if hiM == nil && loM == nil && pcpM == nil {
                    continue
                }
                bySource.append(PlaceForecast.SourceValues(id: pull.id, high: hiM, low: loM, precipMM: pcpM))
            }

            let roundedHigh = roundHalfToEven(hi, decimals: 1)
            let roundedLow = roundHalfToEven(lo, decimals: 1)
            let chancePct = pct(pop)
            let dc = PointConditions.dayCondition(
                sources: hourlySources,
                date: dateString,
                chancePct: chancePct,
                high: roundedHigh,
                low: roundedLow
            )
            var skyBreaks: Bool? = nil
            if lead >= 1 && lead <= SkyBreaks.maxLeadDay,
               let lat = latitude,
               let lon = longitude,
               let k = skyBreaksK?[String(lead)] {
                let counts = SkyBreaks.breaksCount(
                    cloudBySource: cloudBySource,
                    day: dateString,
                    lat: lat,
                    lon: lon,
                    models: pool
                )
                if SkyBreaks.sunnyBreaks(condition: dc.conditionClass, n: counts.n, used: counts.used, k: k) {
                    skyBreaks = true
                }
            }

            days.append(Day(
                day: lead,
                date: dateString,
                high: roundedHigh,
                low: roundedLow,
                precipMM: mm.flatMap { roundHalfToEven(max($0, 0.0), decimals: 1) },
                precipChance: chancePct,
                certainty: nil,
                tier: nil,
                weights: weights,
                sourceCounts: SourceCounts(
                    high: tmaxPairs.count,
                    low: tminValues.count,
                    precip: pcpValues.count
                ),
                bySource: bySource,
                condition: dc.conditionClass,
                snowShare: dc.snowShare,
                skyBreaks: skyBreaks
            ))
        }

        let usedSources = pool
            .filter { shown.contains($0) }
            .map { PlaceForecast.Source(id: $0, label: labels[$0] ?? $0) }

        return Result(
            days: days,
            sources: usedSources,
            newestRunAt: newestRun.map { formatISOUTC($0, calendar: calendar) }
        )
    }

    private static func mean(_ values: [Double]) -> Double? {
        guard !values.isEmpty else { return nil }
        var sum = 0.0
        for v in values {
            sum += v
        }
        return sum / Double(values.count)
    }

    /// Round a finite Double to `decimals` places using exact binary-to-decimal round-half-to-even,
    /// matching CPython's `round(float(x), nd)` (both rely on David Gay's exact dtoa).
    static func roundHalfToEven(_ value: Double?, decimals: Int) -> Double? {
        guard let value, value.isFinite else { return nil }
        var buffer = [CChar](repeating: 0, count: 64)
        _ = withVaList([Int32(decimals), value]) { args in
            vsnprintf(&buffer, buffer.count, "%.*f", args)
        }
        let text = String(cString: buffer)
        guard let rounded = Double(text) else { return nil }
        return rounded == 0.0 ? 0.0 : rounded
    }

    /// Percentage rounding matching `publish._pct`: round to 6 decimals, multiply by 100, banker's round to Int.
    static func pct(_ value: Double?) -> Int? {
        guard let p = roundHalfToEven(value, decimals: 6) else { return nil }
        return Int((100.0 * p).rounded(.toNearestOrEven))
    }

    private static func formatDate(_ date: Date, calendar: Calendar) -> String {
        let c = calendar.dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", c.year ?? 0, c.month ?? 0, c.day ?? 0)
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
}
