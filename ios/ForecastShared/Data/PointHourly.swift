import Foundation

/// Plain (unverified) hourly forecast, 3-hour blocks and today summary for any point
/// without a station or station scores (`scores = hr.PLAIN`, `hscores = {}`, `now_block = nil`,
/// `wind_bias_kmh = nil`).
///
/// Mirrors `build()`, `hour_values()`, `feels_like()`, `wind_chill()`, `dew_point()`,
/// `humidex()`, `vector_dir()`, `agreement()`, `by_source()`, `_columns()` and
/// `today_block()` in `backend/wxc/hourly.py`, and `load_sources()` in `backend/wxc/nowcast.py`.
nonisolated enum PointHourly {
    static let hours = 48
    static let blockHours = 3
    static let blocksToHours = 96
    static let wetHourMM = 0.2
    static let wetDayMM = PointDays.wetMM
    static let nudgeFadeHours = 6.0
    static let lateRunHours = 24
    static let plainMethod = "plain_average_beta_v1"

    static let windChillMaxT = 10.0
    static let windChillMinWind = 5.0
    static let agreeWithinC = 2.0
    static let agreeMinModels = 3
    static let agreeMaxPct = 99

    struct SourceColumns: Codable, Equatable, Sendable {
        let temp: [Double?]
        let precipMM: [Double?]

        enum CodingKeys: String, CodingKey {
            case temp
            case precipMM = "precip_mm"
        }
    }

    struct Series: Codable, Equatable, Sendable {
        let from: String
        let stepH: Int
        let method: String
        let verified: Bool
        let time: [String]
        let condition: [String?]
        let temp: [Double?]
        let feelsLike: [Double?]
        let precipChance: [Int?]
        let precipMM: [Double?]
        let cloudPct: [Int?]
        let windKMH: [Double?]
        let windDirDeg: [Int?]
        let agreement: [Int?]
        let bySource: [String: SourceColumns]

        enum CodingKeys: String, CodingKey {
            case from
            case stepH = "step_h"
            case method, verified, time, condition, temp
            case feelsLike = "feels_like"
            case precipChance = "precip_chance"
            case precipMM = "precip_mm"
            case cloudPct = "cloud_pct"
            case windKMH = "wind_kmh"
            case windDirDeg = "wind_dir_deg"
            case agreement
            case bySource = "by_source"
        }
    }

    struct TodayHours: Codable, Equatable, Sendable {
        let from: String
        let to: String
    }

    struct Today: Codable, Equatable, Sendable {
        let date: String
        let hours: TodayHours
        let high: Double?
        let low: Double?
        let highFrom: String?
        let lowFrom: String?
        let precipSoFarMM: Double?
        let precipRestMM: Double?
        let precipMM: Double?
        let precipChanceRest: Int?
        let condition: String?
        let verified: Bool

        enum CodingKeys: String, CodingKey {
            case date, hours, high, low
            case highFrom = "high_from"
            case lowFrom = "low_from"
            case precipSoFarMM = "precip_so_far_mm"
            case precipRestMM = "precip_rest_mm"
            case precipMM = "precip_mm"
            case precipChanceRest = "precip_chance_rest"
            case condition
            case verified
        }
    }

    struct Result: Codable, Equatable, Sendable {
        let hourly: Series
        let blocks: Series?
        let today: Today
    }

    private struct LoadedSource {
        let id: String
        let runUnix: Int
        let temp: [String: Double]
        let precip: [String: Double]
        let cloud: [String: Double]
        let snowfall: [String: Double]
        let rh: [String: Double]
        let wind: [String: Double]
        let windDir: [String: Double]
    }

    private struct HourValues {
        let temp: Double?
        let tempBySource: [String: Double]
        let precipMM: Double?
        let chance: Double?
        let snowShare: Double?
        let cloud: Double?
        let rh: Double?
        let wind: Double?
        let windDir: Int?
        let precipBySource: [String: Double]
        let snowBySource: [String: Double]
    }

    private struct SourcePair {
        let temp: Double?
        let precipMM: Double?
    }

    private struct Entry {
        let time: String
        let condition: String?
        let temp: Double?
        let feelsLike: Double?
        let precipChance: Int?
        let precipMM: Double?
        let cloudPct: Int?
        let windKMH: Double?
        let windDirDeg: Int?
        let agreement: Int?
        let bySource: [String: SourcePair]
    }

    /// Build `hourly`, `blocks` and `today` for an unverified point from `PointRequest.split` output,
    /// run times, issue time and the `PointDays` result. When `nowBlock` is provided (for a station
    /// within 10 km), nudges hourly temperatures toward the station and mixes station so-far values
    /// into `today`, matching `hourly.build()`.
    static func build(
        sources: [String: PointRequest.SourceSeries],
        runs: [String: Int],
        issuedAt: Date,
        days: PointDays.Result,
        nowBlock: PointNow.NowPayload? = nil
    ) -> Result {
        _ = days
        let nowUnix = Int(floor(issuedAt.timeIntervalSince1970))
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt

        let shifted = Date(timeIntervalSince1970: TimeInterval(nowUnix + ClimateDay.offsetHours * 3600))
        let issueComponents = calendar.dateComponents([.year, .month, .day], from: shifted)
        let issueMidnight = calendar.date(from: issueComponents)!
        let issueDateString = formatDate(issueMidnight, calendar: calendar)
        let issueMidnightUnix = Int(issueMidnight.timeIntervalSince1970)

        let loaded = loadSources(sources: sources, runs: runs, nowUnix: nowUnix)
        let baseUnix = floorToHour(nowUnix)
        let (offset, obsUnix) = nudgeOffset(nowBlock: nowBlock, sources: loaded, calendar: calendar)

        var vals: [Int: HourValues] = [:]
        vals.reserveCapacity(blocksToHours)
        for k in 0..<blocksToHours {
            let tUnix = baseUnix + k * 3600
            let key = hourKey(tUnix, calendar: calendar)
            vals[tUnix] = hourValues(sources: loaded, key: key)
        }

        var hourlyEntries: [Entry] = []
        hourlyEntries.reserveCapacity(hours)
        for k in 0..<hours {
            let tUnix = baseUnix + k * 3600
            let v = vals[tUnix]!
            hourlyEntries.append(makeHourEntry(v: v, tUnix: tUnix, offset: offset, obsUnix: obsUnix, calendar: calendar))
        }

        var blockEntries: [Entry] = []
        for k in stride(from: hours, to: blocksToHours, by: blockHours) {
            let ts = (0..<blockHours).map { baseUnix + (k + $0) * 3600 }
            let vs = ts.map { vals[$0]! }
            blockEntries.append(makeBlockEntry(ts: ts, vs: vs, offset: offset, obsUnix: obsUnix, calendar: calendar))
        }

        let hourlySeries = makeSeries(entries: hourlyEntries, stepH: 1)
        let blocksSeries = blockEntries.isEmpty ? nil : makeSeries(entries: blockEntries, stepH: blockHours)
        let today = buildToday(
            sources: loaded,
            nowUnix: nowUnix,
            hour0Unix: baseUnix,
            issueDateString: issueDateString,
            issueMidnightUnix: issueMidnightUnix,
            nowBlock: nowBlock,
            offset: offset,
            obsUnix: obsUnix,
            calendar: calendar
        )

        return Result(hourly: hourlySeries, blocks: blocksSeries, today: today)
    }

    /// `(offset deg C, observation Unix time)` or `(0.0, nil)`, matching `hourly.nudge_offset()`.
    static func nudgeOffset(
        nowBlock: PointNow.NowPayload?,
        sources: [String: PointRequest.SourceSeries],
        runs: [String: Int],
        issuedAt: Date
    ) -> (offset: Double, obsUnix: Int?) {
        let nowUnix = Int(floor(issuedAt.timeIntervalSince1970))
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let loaded = loadSources(sources: sources, runs: runs, nowUnix: nowUnix)
        return nudgeOffset(nowBlock: nowBlock, sources: loaded, calendar: calendar)
    }

    private static func nudgeOffset(
        nowBlock: PointNow.NowPayload?,
        sources: [LoadedSource],
        calendar: Calendar
    ) -> (offset: Double, obsUnix: Int?) {
        guard let nowBlock,
              let obsTemp = nowBlock.temp,
              let ot = PointNow.parseISO8601(nowBlock.observedAt)
        else {
            return (0.0, nil)
        }
        let otUnix = Int(floor(ot.timeIntervalSince1970))
        let h0Unix = floorToHour(otUnix)
        let h1Unix = h0Unix + 3600
        let a = hourValues(sources: sources, key: hourKey(h0Unix, calendar: calendar)).temp
        let b = hourValues(sources: sources, key: hourKey(h1Unix, calendar: calendar)).temp
        guard a != nil || b != nil else {
            return (0.0, nil)
        }
        let minute = (otUnix - h0Unix) / 60
        let f = Double(minute) / 60.0
        let fc: Double
        if let a, let b {
            fc = a + (b - a) * f
        } else {
            fc = a ?? b!
        }
        return (obsTemp - fc, otUnix)
    }

    static func nudged(_ temp: Double?, tUnix: Int, offset: Double, obsUnix: Int?) -> Double? {
        guard let temp, let obsUnix else { return temp }
        let h = max(0.0, Double(tUnix - obsUnix) / 3600.0)
        return temp + offset * exp(-h / nudgeFadeHours)
    }

    // MARK: - Formulas (matching backend/wxc/hourly.py)

    static func windChill(t: Double, v: Double) -> Double {
        let vPow = pow(v, 0.16)
        return 13.12 + 0.6215 * t - 11.37 * vPow + 0.3965 * t * vPow
    }

    static func dewPoint(t: Double, rh: Double?) -> Double? {
        guard let rh, rh > 0 else { return nil }
        let g = log(rh / 100.0) + 17.625 * t / (243.04 + t)
        return 243.04 * g / (17.625 - g)
    }

    static func humidex(t: Double, td: Double) -> Double {
        let e = 6.11 * exp(5417.7530 * (1.0 / 273.16 - 1.0 / (273.15 + td)))
        return t + 0.5555 * (e - 10.0)
    }

    static func feelsLike(t: Double?, windKMH: Double?, rh: Double?) -> Double? {
        guard let t else { return nil }
        if t <= windChillMaxT, let windKMH, windKMH >= windChillMinWind {
            return min(windChill(t: t, v: windKMH), t)
        }
        if t >= 25.0, let td = dewPoint(t: t, rh: rh) {
            let h = humidex(t: t, td: td)
            if h - t >= 1.0 {
                return h
            }
        }
        return t
    }

    static func vectorDir(dirs: [Double?], speeds: [Double?]) -> Int? {
        var u = 0.0
        var v = 0.0
        var n = 0
        for (dOpt, sOpt) in zip(dirs, speeds) {
            guard let d = dOpt, let s = sOpt else { continue }
            let rad = d * .pi / 180.0
            u += -s * sin(rad)
            v += -s * cos(rad)
            n += 1
        }
        if n == 0 || (abs(u) < 1e-9 && abs(v) < 1e-9) {
            return nil
        }
        let deg = atan2(-u, -v) * 180.0 / .pi
        let modDeg = (deg + 360.0).truncatingRemainder(dividingBy: 360.0)
        let rounded = Int(modDeg.rounded(.toNearestOrEven))
        return ((rounded % 360) + 360) % 360
    }

    static func agreement(published: Double?, temps: [String: Double?]) -> Int? {
        guard let published else { return nil }
        let vals = temps.values.compactMap { $0 }
        guard vals.count >= agreeMinModels else { return nil }
        let near = vals.reduce(0) { count, x in
            let diff = PointDays.roundHalfToEven(abs(x - published), decimals: 6) ?? abs(x - published)
            return count + (diff <= agreeWithinC ? 1 : 0)
        }
        let pct = Int(100.0 * Double(near) / Double(vals.count) + 0.5)
        return min(pct, agreeMaxPct)
    }

    static func median(_ xs: [Double?]) -> Double? {
        let valid = xs.compactMap { $0 }.filter(\.isFinite).sorted()
        guard !valid.isEmpty else { return nil }
        let mid = valid.count / 2
        if valid.count % 2 == 1 {
            return valid[mid]
        }
        return (valid[mid - 1] + valid[mid]) / 2.0
    }

    // MARK: - Internals

    private static func loadSources(
        sources: [String: PointRequest.SourceSeries],
        runs: [String: Int],
        nowUnix: Int
    ) -> [LoadedSource] {
        let pool = PointRequest.sources.map(\.id)
        var out: [LoadedSource] = []
        out.reserveCapacity(pool.count)

        for id in pool {
            guard let series = sources[id] else { continue }
            out.append(LoadedSource(
                id: id,
                runUnix: runs[id] ?? nowUnix,
                temp: buildSeriesMap(time: series.time, values: series.values["temperature_2m"]),
                precip: buildSeriesMap(time: series.time, values: series.values["precipitation"]),
                cloud: buildSeriesMap(time: series.time, values: series.values["cloud_cover"]),
                snowfall: buildSeriesMap(time: series.time, values: series.values["snowfall"]),
                rh: buildSeriesMap(time: series.time, values: series.values["relative_humidity_2m"]),
                wind: buildSeriesMap(time: series.time, values: series.values["wind_speed_10m"]),
                windDir: buildSeriesMap(time: series.time, values: series.values["wind_direction_10m"])
            ))
        }

        guard let newest = out.map(\.runUnix).max() else { return [] }
        let maxLagSeconds = lateRunHours * 3600
        return out.filter { newest - $0.runUnix <= maxLagSeconds }
    }

    private static func buildSeriesMap(time: [String], values: [Double?]?) -> [String: Double] {
        guard let values else { return [:] }
        var map: [String: Double] = [:]
        map.reserveCapacity(min(time.count, values.count))
        for (t, vOpt) in zip(time, values) {
            guard let v = vOpt, v.isFinite else { continue }
            let key = String(t.prefix(13)) + ":00"
            map[key] = v
        }
        return map
    }

    private static func hourValues(sources: [LoadedSource], key: String) -> HourValues {
        var tempBySource: [String: Double] = [:]
        var tempValues: [Double] = []
        tempValues.reserveCapacity(sources.count)

        var precipBySource: [String: Double] = [:]
        var snowBySource: [String: Double] = [:]
        var precipValues: [Double] = []
        precipValues.reserveCapacity(sources.count)
        var wetCount = 0
        var snowShares: [Double?] = []

        var clouds: [Double?] = []
        var rhs: [Double?] = []
        var winds: [Double?] = []
        var dirs: [Double?] = []
        clouds.reserveCapacity(sources.count)
        rhs.reserveCapacity(sources.count)
        winds.reserveCapacity(sources.count)
        dirs.reserveCapacity(sources.count)

        for src in sources {
            if let f = src.temp[key] {
                tempBySource[src.id] = f
                tempValues.append(f)
            }
            if let p = src.precip[key] {
                precipBySource[src.id] = p
                precipValues.append(p)
                if let sn = src.snowfall[key] {
                    snowBySource[src.id] = sn
                    if p >= wetHourMM && p > 0 {
                        snowShares.append(min(1.0, sn / PointConditions.snowWaterRatio / p))
                    }
                }
                if p >= wetHourMM {
                    wetCount += 1
                }
            }
            clouds.append(src.cloud[key])
            rhs.append(src.rh[key])
            winds.append(src.wind[key])
            dirs.append(src.windDir[key])
        }

        // Match Python's `sum(fc[m] * w[m]) / w.sum()` and `sum(vals[m] * w[m])` with equal weight `1/n`
        // so exact `.x5` midpoints round the same way.
        let temp: Double?
        if tempValues.isEmpty {
            temp = nil
        } else {
            let w = 1.0 / Double(tempValues.count)
            var num = 0.0
            var den = 0.0
            for f in tempValues {
                num += f * w
                den += w
            }
            temp = num / den
        }

        let precipCount = precipValues.count
        let precipMM: Double?
        if precipValues.isEmpty {
            precipMM = nil
        } else {
            let w = 1.0 / Double(precipCount)
            var total = 0.0
            for p in precipValues {
                total += p * w
            }
            precipMM = total
        }
        let chance: Double? = precipCount > 0 ? Double(wetCount) / Double(precipCount) : nil

        return HourValues(
            temp: temp,
            tempBySource: tempBySource,
            precipMM: precipMM,
            chance: chance,
            snowShare: median(snowShares),
            cloud: median(clouds),
            rh: median(rhs),
            wind: median(winds),
            windDir: vectorDir(dirs: dirs, speeds: winds),
            precipBySource: precipBySource,
            snowBySource: snowBySource
        )
    }

    private static func makeHourEntry(
        v: HourValues,
        tUnix: Int,
        offset: Double,
        obsUnix: Int?,
        calendar: Calendar
    ) -> Entry {
        let temp = nudged(v.temp, tUnix: tUnix, offset: offset, obsUnix: obsUnix)
        let roundedTemp = PointDays.roundHalfToEven(temp, decimals: 1)
        var srcTemps: [String: Double?] = [:]
        for (m, x) in v.tempBySource {
            srcTemps[m] = PointDays.roundHalfToEven(nudged(x, tUnix: tUnix, offset: offset, obsUnix: obsUnix), decimals: 1)
        }
        var srcPrecip: [String: Double?] = [:]
        for (m, p) in v.precipBySource {
            srcPrecip[m] = PointDays.roundHalfToEven(max(p, 0.0), decimals: 1)
        }
        var bySrc: [String: SourcePair] = [:]
        let allIDs = Set(srcTemps.keys).union(srcPrecip.keys)
        for m in allIDs {
            bySrc[m] = SourcePair(
                temp: srcTemps[m] ?? nil,
                precipMM: srcPrecip[m] ?? nil
            )
        }

        return Entry(
            time: isoHour(tUnix, calendar: calendar),
            condition: PointConditions.conditionOf(
                chance: v.chance,
                snowShare: v.snowShare,
                temp: temp,
                cloud: v.cloud
            ),
            temp: roundedTemp,
            feelsLike: PointDays.roundHalfToEven(feelsLike(t: temp, windKMH: v.wind, rh: v.rh), decimals: 1),
            precipChance: v.chance.map { Int((100.0 * $0).rounded(.toNearestOrEven)) },
            precipMM: v.precipMM.flatMap { PointDays.roundHalfToEven(max($0, 0.0), decimals: 1) },
            cloudPct: v.cloud.map { Int($0.rounded(.toNearestOrEven)) },
            windKMH: v.wind.flatMap { PointDays.roundHalfToEven($0, decimals: 0) },
            windDirDeg: v.windDir,
            agreement: agreement(published: roundedTemp, temps: srcTemps),
            bySource: bySrc
        )
    }

    private static func makeBlockEntry(
        ts: [Int],
        vs: [HourValues],
        offset: Double,
        obsUnix: Int?,
        calendar: Calendar
    ) -> Entry {
        let temps = zip(vs, ts).compactMap { nudged($0.0.temp, tUnix: $0.1, offset: offset, obsUnix: obsUnix) }
        let temp: Double? = temps.isEmpty ? nil : temps.reduce(0.0, +) / Double(temps.count)

        var totals: [String: Double] = [:]
        var snows: [String: Double] = [:]
        for v in vs {
            for (m, p) in v.precipBySource {
                totals[m, default: 0.0] += p
                if let sn = v.snowBySource[m] {
                    snows[m, default: 0.0] += sn
                }
            }
        }
        let wetCount = totals.values.reduce(0) { $0 + ($1 >= wetHourMM ? 1 : 0) }
        var blockShares: [Double?] = []
        for (m, total) in totals where total >= wetHourMM {
            if let sn = snows[m], total > 0 {
                blockShares.append(min(1.0, sn / PointConditions.snowWaterRatio / total))
            }
        }
        let chance: Double? = totals.isEmpty ? nil : Double(wetCount) / Double(totals.count)

        let amounts = vs.compactMap(\.precipMM)
        let precipMM: Double? = amounts.count == blockHours
            ? PointDays.roundHalfToEven(max(amounts.reduce(0.0, +), 0.0), decimals: 1)
            : nil

        let mid = vs[1]
        let cloud = median(vs.map(\.cloud))

        var srcTemps: [String: Double?] = [:]
        let tempIDs = Set(vs.flatMap { $0.tempBySource.keys }).sorted()
        for m in tempIDs {
            let xs = zip(vs, ts).compactMap { pair -> Double? in
                guard let raw = pair.0.tempBySource[m] else { return nil }
                return nudged(raw, tUnix: pair.1, offset: offset, obsUnix: obsUnix)
            }
            if xs.count == blockHours {
                srcTemps[m] = PointDays.roundHalfToEven(xs.reduce(0.0, +) / Double(blockHours), decimals: 1)
            }
        }

        var srcPrecip: [String: Double?] = [:]
        for (m, total) in totals {
            if vs.allSatisfy({ $0.precipBySource[m] != nil }) {
                srcPrecip[m] = PointDays.roundHalfToEven(max(total, 0.0), decimals: 1)
            }
        }

        var bySrc: [String: SourcePair] = [:]
        let allIDs = Set(srcTemps.keys).union(srcPrecip.keys)
        for m in allIDs {
            bySrc[m] = SourcePair(
                temp: srcTemps[m] ?? nil,
                precipMM: srcPrecip[m] ?? nil
            )
        }

        let roundedTemp = PointDays.roundHalfToEven(temp, decimals: 1)
        return Entry(
            time: isoHour(ts[0], calendar: calendar),
            condition: PointConditions.conditionOf(
                chance: chance,
                snowShare: median(blockShares),
                temp: temp,
                cloud: cloud
            ),
            temp: roundedTemp,
            feelsLike: PointDays.roundHalfToEven(feelsLike(t: temp, windKMH: mid.wind, rh: mid.rh), decimals: 1),
            precipChance: chance.map { Int((100.0 * $0).rounded(.toNearestOrEven)) },
            precipMM: precipMM,
            cloudPct: cloud.map { Int($0.rounded(.toNearestOrEven)) },
            windKMH: mid.wind.flatMap { PointDays.roundHalfToEven($0, decimals: 0) },
            windDirDeg: mid.windDir,
            agreement: agreement(published: roundedTemp, temps: srcTemps),
            bySource: bySrc
        )
    }

    private static func makeSeries(entries: [Entry], stepH: Int) -> Series {
        let ids = Set(entries.flatMap { $0.bySource.keys }).sorted()
        var bySrc: [String: SourceColumns] = [:]
        for m in ids {
            let tempCol = entries.map { $0.bySource[m]?.temp }
            let precipCol = entries.map { $0.bySource[m]?.precipMM }
            let hasAny = tempCol.contains { $0 != nil } || precipCol.contains { $0 != nil }
            if hasAny {
                bySrc[m] = SourceColumns(temp: tempCol, precipMM: precipCol)
            }
        }

        return Series(
            from: entries[0].time,
            stepH: stepH,
            method: plainMethod,
            verified: false,
            time: entries.map(\.time),
            condition: entries.map(\.condition),
            temp: entries.map(\.temp),
            feelsLike: entries.map(\.feelsLike),
            precipChance: entries.map(\.precipChance),
            precipMM: entries.map(\.precipMM),
            cloudPct: entries.map(\.cloudPct),
            windKMH: entries.map(\.windKMH),
            windDirDeg: entries.map(\.windDirDeg),
            agreement: entries.map(\.agreement),
            bySource: bySrc
        )
    }

    private static func buildToday(
        sources: [LoadedSource],
        nowUnix: Int,
        hour0Unix: Int,
        issueDateString: String,
        issueMidnightUnix: Int,
        nowBlock: PointNow.NowPayload?,
        offset: Double,
        obsUnix: Int?,
        calendar: Calendar
    ) -> Today {
        // Climate day: 06 UTC of issue_date to 06 UTC next day (CLIMATE_DAY_OFFSET_H = -6).
        let startUnix = issueMidnightUnix - ClimateDay.offsetHours * 3600
        let endUnix = startUnix + 24 * 3600

        var temps: [Double] = []
        var restAmounts: [Double] = []
        var restKeys: [String] = []
        var totals: [String: Double] = [:]
        var snows: [String: Double] = [:]

        var tUnix = startUnix
        while tUnix < endUnix {
            let key = hourKey(tUnix, calendar: calendar)
            let v = hourValues(sources: sources, key: key)
            if let temp = nudged(v.temp, tUnix: tUnix, offset: offset, obsUnix: obsUnix) {
                temps.append(temp)
            }
            if tUnix >= hour0Unix {
                restKeys.append(key)
                if let p = v.precipMM {
                    restAmounts.append(p)
                }
            }
            if tUnix >= nowUnix {
                for (m, p) in v.precipBySource {
                    totals[m, default: 0.0] += p
                    if let sn = v.snowBySource[m] {
                        snows[m, default: 0.0] += sn
                    }
                }
            }
            tUnix += 3600
        }

        let startISO = isoHour(startUnix, calendar: calendar)
        let sameDay = nowBlock?.soFarSince == startISO
        let hs = sameDay ? nowBlock?.highSoFar : nil
        let ls = sameDay ? nowBlock?.lowSoFar : nil
        let hiF = temps.max()
        let loF = temps.min()
        let high = [hs, hiF].compactMap { $0 }.max()
        let low = [ls, loF].compactMap { $0 }.min()
        let highFrom: String? = high == nil ? nil : ((hs != nil && (hiF == nil || hs! >= hiF!)) ? "observed" : "forecast")
        let lowFrom: String? = low == nil ? nil : ((ls != nil && (loF == nil || ls! <= loF!)) ? "observed" : "forecast")
        let soFar = sameDay ? nowBlock?.precipSoFarMM : nil

        if let nowBlock, soFar != nil, let seen = observedThrough(nowBlock) {
            // Both are hour-ending: only the hours after the station's last one, up to 06 UTC, so none counts twice.
            restAmounts = stride(from: seen + 3600, through: endUnix, by: 3600).compactMap {
                hourValues(sources: sources, key: hourKey($0, calendar: calendar)).precipMM
            }
        }

        let restMM: Double? = restAmounts.isEmpty ? nil : max(restAmounts.reduce(0.0, +), 0.0)
        let totalPrecipMM: Double? = (soFar != nil || restMM != nil)
            ? PointDays.roundHalfToEven((soFar ?? 0.0) + (restMM ?? 0.0), decimals: 1)
            : nil
        let wetCount = totals.values.reduce(0) { $0 + ($1 >= wetDayMM ? 1 : 0) }
        let chance: Double? = totals.isEmpty ? nil : Double(wetCount) / Double(totals.count)

        var todayShares: [Double?] = []
        for (m, total) in totals where total >= wetDayMM {
            if let sn = snows[m], total > 0 {
                todayShares.append(min(1.0, sn / PointConditions.snowWaterRatio / total))
            }
        }
        let sourceClouds: [Double?] = sources.map { src in
            median(restKeys.map { src.cloud[$0] })
        }
        let cloud = median(sourceClouds)
        let cond: String?
        if let chance, chance >= 0.5 {
            cond = PointConditions.phaseFromShare(median(todayShares), temp: hiF)
        } else {
            cond = PointConditions.skyClass(cloud)
        }

        return Today(
            date: issueDateString,
            hours: TodayHours(
                from: startISO,
                to: isoHour(endUnix, calendar: calendar)
            ),
            high: PointDays.roundHalfToEven(high, decimals: 1),
            low: PointDays.roundHalfToEven(low, decimals: 1),
            highFrom: highFrom,
            lowFrom: lowFrom,
            precipSoFarMM: soFar,
            precipRestMM: PointDays.roundHalfToEven(restMM, decimals: 1),
            precipMM: totalPrecipMM,
            precipChanceRest: chance.map { Int((100.0 * $0).rounded(.toNearestOrEven)) },
            condition: cond,
            verified: false
        )
    }

    /// The last whole hour the station's so-far values reach (`hourly.observed_through`).
    private static func observedThrough(_ now: PointNow.NowPayload) -> Int? {
        guard let at = try? Date(now.valuesFrom.hourlyAt, strategy: .iso8601) else { return nil }
        return floorToHour(Int(at.timeIntervalSince1970) + 600)
    }

    private static func floorToHour(_ unix: Int) -> Int {
        let rem = ((unix % 3600) + 3600) % 3600
        return unix - rem
    }

    private static func formatDate(_ date: Date, calendar: Calendar) -> String {
        let c = calendar.dateComponents([.year, .month, .day], from: date)
        return String(format: "%04d-%02d-%02d", c.year ?? 0, c.month ?? 0, c.day ?? 0)
    }

    private static func hourKey(_ unix: Int, calendar: Calendar) -> String {
        let date = Date(timeIntervalSince1970: TimeInterval(unix))
        let c = calendar.dateComponents([.year, .month, .day, .hour], from: date)
        return String(
            format: "%04d-%02d-%02dT%02d:00",
            c.year ?? 0,
            c.month ?? 0,
            c.day ?? 0,
            c.hour ?? 0
        )
    }

    private static func isoHour(_ unix: Int, calendar: Calendar) -> String {
        let date = Date(timeIntervalSince1970: TimeInterval(unix))
        let c = calendar.dateComponents([.year, .month, .day, .hour], from: date)
        return String(
            format: "%04d-%02d-%02dT%02d:00:00Z",
            c.year ?? 0,
            c.month ?? 0,
            c.day ?? 0,
            c.hour ?? 0
        )
    }
}
