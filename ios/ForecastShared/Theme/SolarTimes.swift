import Foundation

/// Sunrise and sunset for a place and day, from NOAA's "General Solar Position Calculations"
/// (NOAA Global Monitoring Laboratory, https://gml.noaa.gov/grad/solcalc/solareqns.PDF).
/// Accurate to a minute or two at mid latitudes, which is plenty for choosing a sky colour.
nonisolated struct SolarTimes: Equatable, Sendable {
    enum Kind: Equatable, Sendable {
        /// The sun rises and sets on this day.
        case normal(sunrise: Date, sunset: Date)
        /// The sun stays up all day (polar summer).
        case alwaysUp
        /// The sun stays down all day (polar winter).
        case alwaysDown
    }

    let kind: Kind

    init(kind: Kind) {
        self.kind = kind
    }

    /// Sun times on the local calendar day that contains `date` in `timeZone`.
    /// `longitude` is degrees east (west is negative), as in the published file.
    init(date: Date, latitude: Double, longitude: Double, timeZone: TimeZone) {
        var local = Calendar(identifier: .gregorian)
        local.timeZone = timeZone
        let parts = local.dateComponents([.year, .month, .day], from: date)

        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = .gmt
        guard let utcMidnight = utc.date(from: DateComponents(year: parts.year, month: parts.month, day: parts.day)),
              let dayOfYear = utc.ordinality(of: .day, in: .year, for: utcMidnight),
              let year = utc.dateInterval(of: .year, for: utcMidnight)
        else {
            kind = .alwaysUp
            return
        }

        // Days in this year (365 or 366). Not `range(of: .day, in: .year)`: that gives day-of-month values.
        let daysInYear = (year.duration / 86_400).rounded()
        // Fractional year (radians) at local solar noon, close enough for the whole day.
        let gamma = 2 * Double.pi / daysInYear * Double(dayOfYear - 1)
        let eqTime = 229.18 * (0.000075 + 0.001868 * cos(gamma) - 0.032077 * sin(gamma)
            - 0.014615 * cos(2 * gamma) - 0.040849 * sin(2 * gamma))
        let decl = 0.006918 - 0.399912 * cos(gamma) + 0.070257 * sin(gamma)
            - 0.006758 * cos(2 * gamma) + 0.000907 * sin(2 * gamma)
            - 0.002697 * cos(3 * gamma) + 0.00148 * sin(3 * gamma)

        let lat = latitude * .pi / 180
        // 90.833 degrees: the sun's upper edge on the horizon, with average refraction.
        let zenith = 90.833 * Double.pi / 180
        let cosHA = cos(zenith) / (cos(lat) * cos(decl)) - tan(lat) * tan(decl)
        if cosHA > 1 { kind = .alwaysDown; return }
        if cosHA < -1 { kind = .alwaysUp; return }
        let haDegrees = acos(cosHA) * 180 / .pi

        // Minutes after midnight UTC on this calendar date (may run past 1440 for western places).
        let riseMinutes = 720 - 4 * (longitude + haDegrees) - eqTime
        let setMinutes = 720 - 4 * (longitude - haDegrees) - eqTime
        // Samoa, Tonga and Kiritimati keep dates a day ahead of their longitude: move solar noon to the local day.
        let localNoon = Double(720 * 60 - timeZone.secondsFromGMT(for: utcMidnight))
        let solarNoon = (riseMinutes + setMinutes) / 2 * 60
        let shift = ((localNoon - solarNoon) / 86_400).rounded() * 86_400
        kind = .normal(sunrise: utcMidnight.addingTimeInterval(riseMinutes * 60 + shift),
                       sunset: utcMidnight.addingTimeInterval(setMinutes * 60 + shift))
    }
}

/// The Moon's phase and lit fraction at a moment, worked out on the phone (Now card tile, owner 28 Nov 2026).
/// Method: the Moon's and the Sun's ecliptic longitudes from the standard low-precision series (Astronomical
/// Almanac, as given in Meeus, "Astronomical Algorithms", 2nd ed.), good to well under a degree; the Moon moves
/// about 12 degrees a day, so the phase is right to within an hour or so. Lit fraction from the elongation E
/// (Moon minus Sun): (1 - cos E) / 2. Phase names as NASA uses them (https://science.nasa.gov/moon/moon-phases/,
/// checked 28 Nov 2026), each covering 45 degrees of elongation centred on new (0), first quarter (90),
/// full (180) and last quarter (270). Checked in the tests against the 8 Apr 2024 total solar eclipse (new) and
/// the 14 Mar 2025 total lunar eclipse (full).
nonisolated struct MoonPhase: Equatable, Sendable {
    enum Phase: Int, CaseIterable, Sendable {
        case new, waxingCrescent, firstQuarter, waxingGibbous, full, waningGibbous, lastQuarter, waningCrescent
    }

    /// Moon minus Sun ecliptic longitude, 0 to 360 degrees (0 new, 180 full).
    let elongation: Double

    init(date: Date) {
        let n = date.timeIntervalSince1970 / 86_400 + 2_440_587.5 - 2_451_545.0   // days from J2000.0
        let t = n / 36_525
        func sind(_ d: Double) -> Double { sin(d * .pi / 180) }
        // Sun (low precision).
        let l = 280.460 + 0.9856474 * n
        let g = 357.528 + 0.9856003 * n
        let sun = l + 1.915 * sind(g) + 0.020 * sind(2 * g)
        // Moon (low precision).
        let moon = 218.32 + 481_267.881 * t
            + 6.29 * sind(134.9 + 477_198.85 * t)
            - 1.27 * sind(259.2 - 413_335.38 * t)
            + 0.66 * sind(235.7 + 890_534.23 * t)
            + 0.21 * sind(269.9 + 954_397.70 * t)
            - 0.19 * sind(357.5 + 35_999.05 * t)
            - 0.11 * sind(186.6 + 966_404.05 * t)
        let e = (moon - sun).truncatingRemainder(dividingBy: 360)
        elongation = e < 0 ? e + 360 : e
    }

    /// Fraction of the disc that is lit, 0 to 1.
    var illuminated: Double { (1 - cos(elongation * .pi / 180)) / 2 }

    var phase: Phase {
        Phase(rawValue: Int(((elongation + 22.5).truncatingRemainder(dividingBy: 360)) / 45)) ?? .new
    }

    var symbol: String {
        switch phase {
        case .new: "moonphase.new.moon"
        case .waxingCrescent: "moonphase.waxing.crescent"
        case .firstQuarter: "moonphase.first.quarter"
        case .waxingGibbous: "moonphase.waxing.gibbous"
        case .full: "moonphase.full.moon"
        case .waningGibbous: "moonphase.waning.gibbous"
        case .lastQuarter: "moonphase.last.quarter"
        case .waningCrescent: "moonphase.waning.crescent"
        }
    }

    var name: String {
        switch phase {
        case .new: String(localized: "New moon")
        case .waxingCrescent: String(localized: "Waxing crescent")
        case .firstQuarter: String(localized: "First quarter")
        case .waxingGibbous: String(localized: "Waxing gibbous")
        case .full: String(localized: "Full moon")
        case .waningGibbous: String(localized: "Waning gibbous")
        case .lastQuarter: String(localized: "Last quarter")
        case .waningCrescent: String(localized: "Waning crescent")
        }
    }

    /// "62% lit".
    var litText: String {
        String(localized: "\(Int((illuminated * 100).rounded()))% lit", comment: "Moon tile: share of the Moon lit")
    }
}
