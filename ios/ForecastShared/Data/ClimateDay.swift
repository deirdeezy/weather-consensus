import Foundation

/// Climate-day daily aggregation (06 UTC to 06 UTC, at least 22 of 24 hourly values).
///
/// Mirrors `hourly_to_daily()`, `CLIMATE_DAY_OFFSET_H` and `MIN_HOURS` in `backend/wxc/daily.py`.
nonisolated enum ClimateDay {
    static let offsetHours = -6
    static let minHours = 22

    struct Daily: Equatable, Sendable {
        let date: String
        let tmax: Double?
        let tmin: Double?
        let pcp: Double?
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

    /// Aggregate hourly GMT ISO timestamps (`YYYY-MM-DDTHH:MM`) into climate-day daily values.
    static func daily(
        time: [String],
        temp: [Double?],
        precip: [Double?]?,
        hourEndingRain: Bool = false
    ) -> [Daily] {
        var allDates = Set<String>()
        var tempByDate: [String: TempAccumulator] = [:]
        var rainByDate: [String: RainAccumulator] = [:]

        for i in 0..<time.count {
            guard let parsed = parseISO(time[i]) else { continue }

            let tempDate = shiftedDateString(parsed, shiftHours: offsetHours)
            allDates.insert(tempDate)

            if i < temp.count, let t = temp[i], !t.isNaN {
                tempByDate[tempDate, default: TempAccumulator()].add(t)
            }

            if let precip {
                let rainDate = hourEndingRain
                    ? shiftedDateString(parsed, shiftHours: offsetHours - 1)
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
