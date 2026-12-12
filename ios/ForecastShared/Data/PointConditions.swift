import Foundation

/// Weather condition words and snow share for any point.
///
/// Mirrors `CLASSES`, `phase_from_share()`, `condition_of()` and `day_condition()` in
/// `backend/wxc/hourly.py`, and `sky_class()` in `backend/wxc/nowcast.py`.
nonisolated enum PointConditions {
    static let classes: [String] = ["clear", "partly", "cloudy", "rain", "snow", "mixed"]
    static let clearMax = 30.0
    static let partlyMax = 70.0
    static let minDayHours = 20
    static let snowWaterRatio = 0.7

    struct SourceHourly: Equatable, Sendable {
        let id: String
        let cloud: [String: Double]
        let precip: [String: Double]
        let snowfall: [String: Double]
    }

    struct DayCondition: Equatable, Sendable {
        let conditionClass: String?
        let cloudPct: Int?
        let sources: Int
        let snowShare: Double?
    }

    /// Sky class from cloud cover percent: `< 30` clear, `30...70` partly, `> 70` cloudy.
    static func skyClass(_ cloud: Double?) -> String? {
        guard let cloud, cloud.isFinite else { return nil }
        if cloud < clearMax { return "clear" }
        if cloud <= partlyMax { return "partly" }
        return "cloudy"
    }

    /// Precipitation phase from snow share (0...1), or temperature fallback when snowfall is absent.
    static func phaseFromShare(_ share: Double?, temp: Double? = nil) -> String? {
        if let share, share.isFinite {
            if share >= 0.8 { return "snow" }
            if share <= 0.2 { return "rain" }
            return "mixed"
        }
        guard let temp, temp.isFinite else { return nil }
        if temp <= 0.0 { return "snow" }
        if temp >= 2.0 { return "rain" }
        return "mixed"
    }

    /// Condition class for an hour or 3-hour block.
    static func conditionOf(
        chance: Double?,
        snowShare: Double?,
        temp: Double?,
        cloud: Double?
    ) -> String? {
        if let chance, chance.isFinite, chance >= 0.5 {
            return phaseFromShare(snowShare, temp: temp)
        }
        if chance == nil && cloud == nil {
            return nil
        }
        return skyClass(cloud)
    }

    /// General weather over a climate day (06 UTC to 06 UTC), matching `hourly.day_condition()`.
    static func dayCondition(
        sources: [SourceHourly],
        date: String,
        chancePct: Int?,
        high: Double?,
        low: Double?
    ) -> DayCondition {
        guard let midnightUnix = parseUTCDateMidnight(date) else {
            return DayCondition(conditionClass: nil, cloudPct: nil, sources: 0, snowShare: nil)
        }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt

        // Climate day start: date 00:00 UTC - CLIMATE_DAY_OFFSET_H (-6h) = date 06:00 UTC.
        let startUnix = midnightUnix - ClimateDay.offsetHours * 3600
        let keys = (0..<24).map { hourKey(startUnix + $0 * 3600, calendar: calendar) }

        var clouds: [Double] = []
        var shares: [Double] = []
        clouds.reserveCapacity(sources.count)
        shares.reserveCapacity(sources.count)

        for src in sources {
            var cloudSum = 0.0
            var cloudCount = 0
            var precipSum = 0.0
            var precipCount = 0
            var snowSum = 0.0
            var snowCount = 0

            for k in keys {
                if let c = src.cloud[k] {
                    cloudSum += c
                    cloudCount += 1
                }
                if let p = src.precip[k] {
                    precipSum += p
                    precipCount += 1
                }
                if let sn = src.snowfall[k] {
                    snowSum += sn
                    snowCount += 1
                }
            }

            if cloudCount >= minDayHours {
                clouds.append(cloudSum / Double(cloudCount))
            }
            if precipCount >= minDayHours && snowCount >= minDayHours && precipSum >= PointDays.wetMM {
                shares.append(min(1.0, snowSum / snowWaterRatio / precipSum))
            }
        }

        let cloud = median(clouds)
        var share: Double? = nil
        let cls: String?

        if let chancePct, chancePct >= 50 {
            share = median(shares)
            if let share {
                cls = phaseFromShare(share)
            } else if let high, let low {
                cls = phaseFromShare(nil, temp: (high + low) / 2.0)
            } else {
                cls = nil
            }
        } else {
            cls = skyClass(cloud)
        }

        return DayCondition(
            conditionClass: cls,
            cloudPct: cloud.map { Int($0.rounded(.toNearestOrEven)) },
            sources: clouds.count,
            snowShare: share.flatMap { PointDays.roundHalfToEven($0, decimals: 2) }
        )
    }

    /// Filter split sources by the 24-hour late-run rule (`nowcast.load_sources()`) and map hourly
    /// cloud, precipitation and snowfall series by `YYYY-MM-DDTHH:00` key.
    static func loadHourlySources(
        sources: [String: PointRequest.SourceSeries],
        runs: [String: Int],
        issuedAt: Date
    ) -> [SourceHourly] {
        let nowUnix = Int(floor(issuedAt.timeIntervalSince1970))
        let pool = PointRequest.sources.map(\.id)
        var loaded: [(runUnix: Int, source: SourceHourly)] = []
        loaded.reserveCapacity(pool.count)

        for id in pool {
            guard let series = sources[id] else { continue }
            let src = SourceHourly(
                id: id,
                cloud: buildSeriesMap(time: series.time, values: series.values["cloud_cover"]),
                precip: buildSeriesMap(time: series.time, values: series.values["precipitation"]),
                snowfall: buildSeriesMap(time: series.time, values: series.values["snowfall"])
            )
            loaded.append((runs[id] ?? nowUnix, src))
        }

        guard let newest = loaded.map(\.runUnix).max() else { return [] }
        let maxLagSeconds = PointDays.lateRunHours * 3600
        return loaded
            .filter { newest - $0.runUnix <= maxLagSeconds }
            .map(\.source)
    }

    static func parseUTCDateMidnight(_ date: String) -> Int? {
        let parts = date.split(separator: "-")
        guard parts.count == 3,
              let year = Int(parts[0]),
              let month = Int(parts[1]),
              let day = Int(parts[2])
        else {
            return nil
        }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        var comps = DateComponents()
        comps.year = year
        comps.month = month
        comps.day = day
        comps.hour = 0
        comps.minute = 0
        comps.second = 0
        guard let d = calendar.date(from: comps) else { return nil }
        return Int(d.timeIntervalSince1970)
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

    private static func median(_ xs: [Double]) -> Double? {
        let valid = xs.filter(\.isFinite).sorted()
        guard !valid.isEmpty else { return nil }
        let mid = valid.count / 2
        if valid.count % 2 == 1 {
            return valid[mid]
        }
        return (valid[mid - 1] + valid[mid]) / 2.0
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
}
