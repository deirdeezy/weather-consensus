import Foundation

/// Solar elevation, daylit hours and "Cloudy with sunny breaks" model counts for any point.
///
/// Mirrors `solar_elevation()`, `daylit_hours()`, `local_day_times()`, `breaks_count()`,
/// `sunny_breaks()`, `shows_breaks()`, `median_of()` and their constants in `backend/wxc/sky.py`.
nonisolated enum SkyBreaks {
    /// Pacific standard time offset; a local day runs 08 UTC to 08 UTC (`sky.PST_OFFSET_H`).
    static let pstOffsetHours = 8
    /// Minimum sun elevation in degrees at HH:05 (`sky.BREAKS_MIN_ELEV`).
    static let minElevation = 5.0
    /// Minimum number of deterministic models with enough daylit hours (`sky.BREAKS_MIN_MODELS`).
    static let minModels = 5
    /// Maximum mean daylit cloud percent to count as showing sun (`sky.BREAKS_MAX_CLOUD`).
    static let maxCloud = 70.0
    /// Sunny breaks are published for lead days 1 to 3 only (`publish.add_beta`).
    static let maxLeadDay = 3

    static func medianOf(_ values: [Double?]) -> Double? {
        let valid = values.compactMap { $0 }.filter(\.isFinite).sorted()
        guard !valid.isEmpty else { return nil }
        let mid = valid.count / 2
        if valid.count % 2 == 1 {
            return valid[mid]
        }
        return (valid[mid - 1] + valid[mid]) / 2.0
    }

    /// True when cloud cover is in the partly or clear class (70% or less), nil when cloud is nil.
    static func showsBreaks(_ cloud: Double?) -> Bool? {
        guard let cls = PointConditions.skyClass(cloud) else { return nil }
        return cls != "cloudy"
    }

    /// Sun elevation in degrees at a UTC time (NOAA general solar position equations).
    static func solarElevation(lat: Double, lon: Double, when: Date) -> Double {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let c = calendar.dateComponents([.hour, .minute, .second], from: when)
        let doy = Double(calendar.ordinality(of: .day, in: .year, for: when) ?? 1)
        let hour = Double(c.hour ?? 0) + Double(c.minute ?? 0) / 60.0 + Double(c.second ?? 0) / 3600.0
        let g = 2.0 * .pi / 365.0 * (doy - 1.0 + (hour - 12.0) / 24.0)
        let eqtime = 229.18 * (
            0.000075
            + 0.001868 * cos(g)
            - 0.032077 * sin(g)
            - 0.014615 * cos(2.0 * g)
            - 0.040849 * sin(2.0 * g)
        )
        let decl = (
            0.006918
            - 0.399912 * cos(g)
            + 0.070257 * sin(g)
            - 0.006758 * cos(2.0 * g)
            + 0.000907 * sin(2.0 * g)
            - 0.002697 * cos(3.0 * g)
            + 0.00148 * sin(3.0 * g)
        )
        let tst = hour * 60.0 + eqtime + 4.0 * lon
        let ha = (tst / 4.0 - 180.0) * .pi / 180.0
        let la = lat * .pi / 180.0
        let cz = sin(la) * sin(decl) + cos(la) * cos(decl) * cos(ha)
        let clamped = max(-1.0, min(1.0, cz))
        return 90.0 - acos(clamped) * 180.0 / .pi
    }

    /// UTC hours of a UTC date (`YYYY-MM-DD`) whose sun elevation at HH:05 is `minElev` degrees or more.
    static func daylitHours(
        lat: Double,
        lon: Double,
        day: String,
        minElev: Double = minElevation
    ) -> [Int] {
        guard let midnightUnix = PointConditions.parseUTCDateMidnight(day) else { return [] }
        var out: [Int] = []
        for h in 0..<24 {
            let when = Date(timeIntervalSince1970: TimeInterval(midnightUnix + h * 3600 + 5 * 60))
            if solarElevation(lat: lat, lon: lon, when: when) >= minElev {
                out.append(h)
            }
        }
        return out
    }

    /// Daylit UTC hours (sun `minElev` or higher at HH:05) of one local (PST) day (`YYYY-MM-DD`),
    /// optionally restricted to UTC hours in `hours`. `zone`: a searched place's own day (`ClimateDay`).
    static func localDayTimes(
        lat: Double,
        lon: Double,
        day: String,
        minElev: Double = minElevation,
        hours: Set<Int>? = nil,
        zone: TimeZone? = nil
    ) -> [Date] {
        guard let date = LocalDate(day), let midnightUnix = PointConditions.parseUTCDateMidnight(day) else { return [] }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let startUnix = midnightUnix + pstOffsetHours * 3600
        let times: [Int] = zone == nil ? (0..<24).map { startUnix + $0 * 3600 } : ClimateDay.hours(of: date, zone: zone)
        var out: [Date] = []
        for tUnix in times {
            let t = Date(timeIntervalSince1970: TimeInterval(tUnix))
            let utcHour = calendar.component(.hour, from: t)
            if let hours, !hours.contains(utcHour) {
                continue
            }
            let atFive = Date(timeIntervalSince1970: TimeInterval(tUnix + 5 * 60))
            if solarElevation(lat: lat, lon: lon, when: atFive) >= minElev {
                out.append(t)
            }
        }
        return out
    }

    /// Format a UTC `Date` as `YYYY-MM-DDTHH:00`, matching `nowcast.hour_key()`.
    static func hourKey(_ date: Date) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        let c = calendar.dateComponents([.year, .month, .day, .hour], from: date)
        return String(
            format: "%04d-%02d-%02dT%02d:00",
            c.year ?? 0,
            c.month ?? 0,
            c.day ?? 0,
            c.hour ?? 0
        )
    }

    /// Count how many deterministic models show a sunny spell in daylight for one PST day.
    ///
    /// Returns `(n, used)`: `n` is the number of models in `models` whose mean daylit cloud
    /// (sun >= 5 deg at HH:05) is 70% or less, and `used` is how many models had at least half
    /// of the daylit hours present.
    static func breaksCount(
        cloudBySource: [String: [String: Double]],
        day: String,
        lat: Double,
        lon: Double,
        models: [String] = PointRequest.sources.map(\.id),
        zone: TimeZone? = nil
    ) -> (n: Int, used: Int) {
        let hours = localDayTimes(lat: lat, lon: lon, day: day, minElev: minElevation, zone: zone)
        if hours.isEmpty {
            return (0, 0)
        }
        let keys = hours.map(hourKey)
        var n = 0
        var used = 0
        for m in models {
            guard let cloud = cloudBySource[m] else { continue }
            var sum = 0.0
            var count = 0
            for k in keys {
                if let v = cloud[k], v.isFinite {
                    sum += v
                    count += 1
                }
            }
            if count * 2 < keys.count {
                continue
            }
            used += 1
            if sum / Double(count) <= maxCloud {
                n += 1
            }
        }
        return (n, used)
    }

    /// True when a cloudy day has at least `k` of `>= minModels` models showing sun.
    static func sunnyBreaks(
        condition: String?,
        n: Int,
        used: Int,
        k: Int?,
        minModels: Int = minModels
    ) -> Bool {
        guard condition == "cloudy", let k else { return false }
        return used >= minModels && n >= k
    }
}
