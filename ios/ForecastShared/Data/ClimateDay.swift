import Foundation

/// The day a place's high, low and rain belong to, and daily values over it (at least 22 hourly values).
///
/// - British Columbia, and a place with no time zone: ECCC's climate day, 06 UTC to 06 UTC, the day the station
///   readings and the published places there use (https://climate.weather.gc.ca/glossary_e.html).
/// - United States: midnight to midnight local standard time, all year
///   (https://www.weather.gov/lot/weather_observations_faq, checked 25 Dec 2026).
/// - Everywhere else: the place's own calendar day, 23 or 25 hours long when its clocks change.
///
/// Mirrors `backend/wxc/placeday.py` and `backend/wxc/daily.py`; `tests/fixtures/region/days.json` keeps them equal.
nonisolated enum ClimateDay {
    static let offsetHours = -6
    static let minHours = 22

    struct Daily: Equatable, Sendable {
        let date: String
        let tmax: Double?
        let tmin: Double?
        let pcp: Double?
    }

    /// The time zone whose day a place uses, or nil for the ECCC climate day.
    static func zone(_ identifier: String?) -> TimeZone? {
        guard let identifier, !PlaceRegion.isBC(identifier) else { return nil }
        return TimeZone(identifier: identifier)
    }

    private static var utcCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        return calendar
    }

    private static func shiftSeconds(at unix: Int, zone: TimeZone?) -> Int {
        let date = Date(timeIntervalSince1970: TimeInterval(unix))
        guard let zone else { return offsetHours * 3600 }
        guard PlaceRegion.isUS(zone) else { return zone.secondsFromGMT(for: date) }
        // Local standard time, whatever the clocks say.
        let calendar = utcCalendar
        let year: Int = calendar.component(.year, from: date)
        let offsets: [Int] = [1, 7].compactMap { month -> Int? in
            calendar.date(from: DateComponents(year: year, month: month, day: 1)).map { zone.secondsFromGMT(for: $0) }
        }
        return offsets.min() ?? zone.secondsFromGMT(for: date)
    }

    /// The date of the day that holds this moment.
    static func date(at unix: Int, zone: TimeZone?) -> LocalDate {
        let shifted: Int = unix + shiftSeconds(at: unix, zone: zone)
        return LocalDate.of(Date(timeIntervalSince1970: TimeInterval(shifted)), in: .gmt)
    }

    /// The first whole UTC hour of that day. Zones run from UTC-12 to UTC+14.
    static func start(of day: LocalDate, zone: TimeZone?) -> Int {
        let midnight: Int = day.utcMidnight.map { Int($0.timeIntervalSince1970) } ?? 0
        guard zone != nil else { return midnight - offsetHours * 3600 }
        var unix: Int = midnight - 15 * 3600
        while date(at: unix, zone: zone) < day { unix += 3600 }
        return unix
    }

    static func adding(_ days: Int, to day: LocalDate) -> LocalDate {
        let midnight: Int = day.utcMidnight.map { Int($0.timeIntervalSince1970) } ?? 0
        return LocalDate.of(Date(timeIntervalSince1970: TimeInterval(midnight + days * 86_400)), in: .gmt)
    }

    /// Every whole UTC hour of that day.
    static func hours(of day: LocalDate, zone: TimeZone?) -> [Int] {
        let end: Int = start(of: adding(1, to: day), zone: zone)
        return Array(stride(from: start(of: day, zone: zone), to: end, by: 3600))
    }

    /// `verification.day_condition_hours` in the document.
    static func described(zone: TimeZone?) -> String {
        guard let zone else {
            return "the climate day, 06 UTC to 06 UTC, the same 24 hours as the day's high, low and precipitation"
        }
        let clock = PlaceRegion.isUS(zone) ? "local standard time" : "local time"
        return "the place's own day, midnight to midnight \(clock), the same hours as the day's high, low and precipitation"
    }

    private struct TempAccumulator {
        var count = 0
        var maxVal = -Double.infinity
        var minVal = Double.infinity

        mutating func add(_ value: Double) {
            count += 1
            if value > maxVal { maxVal = value }
            if value < minVal { minVal = value }
        }
    }

    private struct RainAccumulator {
        var count = 0
        var sum = 0.0

        mutating func add(_ value: Double) {
            count += 1
            sum += value
        }
    }

    /// Aggregate hourly GMT ISO timestamps (`YYYY-MM-DDTHH:MM`) into daily values, on the climate day or in `zone`.
    static func daily(
        time: [String],
        temp: [Double?],
        precip: [Double?]?,
        hourEndingRain: Bool = false,
        zone: TimeZone? = nil
    ) -> [Daily] {
        var allDates = Set<String>()
        var tempByDate: [String: TempAccumulator] = [:]
        var rainByDate: [String: RainAccumulator] = [:]

        for i in 0..<time.count {
            guard let parsed = parseISO(time[i]) else { continue }

            let tempDate = dayString(parsed, hoursBack: 0, zone: zone)
            allDates.insert(tempDate)

            if i < temp.count, let t = temp[i], !t.isNaN {
                tempByDate[tempDate, default: TempAccumulator()].add(t)
            }

            if let precip {
                let rainDate = hourEndingRain
                    ? dayString(parsed, hoursBack: 1, zone: zone)
                    : tempDate
                allDates.insert(rainDate)

                if i < precip.count, let p = precip[i], !p.isNaN {
                    rainByDate[rainDate, default: RainAccumulator()].add(p)
                }
            }
        }

        return allDates.sorted().map { date in
            let tAcc = tempByDate[date]
            let hasTemp = (tAcc?.count ?? 0) >= minHours
            let tmax = hasTemp ? tAcc?.maxVal : nil
            let tmin = hasTemp ? tAcc?.minVal : nil

            let pcp: Double?
            if precip != nil, let rAcc = rainByDate[date], rAcc.count >= minHours {
                pcp = rAcc.sum
            } else {
                pcp = nil
            }

            return Daily(date: date, tmax: tmax, tmin: tmin, pcp: pcp)
        }
    }

    private struct ParsedDateTime {
        let year: Int
        let month: Int
        let day: Int
        let hour: Int
    }

    /// Parse `YYYY-MM-DDTHH:MM` (with optional trailing seconds/zone) without locale or timezone state.
    private static func parseISO(_ iso: String) -> ParsedDateTime? {
        let bytes = Array(iso.utf8)
        guard bytes.count >= 16,
              bytes[4] == 45,   // '-'
              bytes[7] == 45,   // '-'
              bytes[10] == 84,  // 'T'
              bytes[13] == 58   // ':'
        else {
            return nil
        }
        guard let year = parseDigits(bytes, start: 0, count: 4),
              let month = parseDigits(bytes, start: 5, count: 2),
              let day = parseDigits(bytes, start: 8, count: 2),
              let hour = parseDigits(bytes, start: 11, count: 2),
              parseDigits(bytes, start: 14, count: 2) != nil
        else {
            return nil
        }
        return ParsedDateTime(year: year, month: month, day: day, hour: hour)
    }

    private static func parseDigits(_ bytes: [UInt8], start: Int, count: Int) -> Int? {
        var value = 0
        for offset in 0..<count {
            let b = bytes[start + offset]
            guard b >= 48 && b <= 57 else { return nil }
            value = value * 10 + Int(b - 48)
        }
        return value
    }

    private static func dayString(_ dt: ParsedDateTime, hoursBack: Int, zone: TimeZone?) -> String {
        guard let zone else { return shiftedDateString(dt, shiftHours: offsetHours - hoursBack) }
        let parts = DateComponents(year: dt.year, month: dt.month, day: dt.day, hour: dt.hour)
        guard let moment = utcCalendar.date(from: parts) else { return shiftedDateString(dt, shiftHours: 0) }
        return date(at: Int(moment.timeIntervalSince1970) - hoursBack * 3600, zone: zone).description
    }

    /// Shift a GMT date-time by a small negative hour offset (such as -6 or -7) and format as `YYYY-MM-DD`.
    private static func shiftedDateString(_ dt: ParsedDateTime, shiftHours: Int) -> String {
        var year = dt.year
        var month = dt.month
        var day = dt.day
        var hour = dt.hour + shiftHours

        while hour < 0 {
            hour += 24
            if day > 1 {
                day -= 1
            } else if month > 1 {
                month -= 1
                day = daysInMonth(year: year, month: month)
            } else {
                year -= 1
                month = 12
                day = 31
            }
        }
        while hour >= 24 {
            hour -= 24
            let dim = daysInMonth(year: year, month: month)
            if day < dim {
                day += 1
            } else if month < 12 {
                month += 1
                day = 1
            } else {
                year += 1
                month = 1
                day = 1
            }
        }

        return formatDate(year: year, month: month, day: day)
    }

    private static func daysInMonth(year: Int, month: Int) -> Int {
        switch month {
        case 1, 3, 5, 7, 8, 10, 12:
            return 31
        case 4, 6, 9, 11:
            return 30
        case 2:
            let leap = (year % 4 == 0 && year % 100 != 0) || (year % 400 == 0)
            return leap ? 29 : 28
        default:
            return 30
        }
    }

    private static func formatDate(year: Int, month: Int, day: Int) -> String {
        let y = String(year)
        let yPad = y.count < 4 ? String(repeating: "0", count: 4 - y.count) + y : y
        let mPad = month < 10 ? "0\(month)" : "\(month)"
        let dPad = day < 10 ? "0\(day)" : "\(day)"
        return "\(yPad)-\(mPad)-\(dPad)"
    }
}
