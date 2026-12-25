import Foundation

/// "Feels like": each country's own official rule, in its own range. Mirrors `wxc.hourly.feels_like` and
/// `web/js/feels.js`; `tests/fixtures/feels_like/cases.json` keeps the three equal.
///
/// Canada, and places outside the US:
/// - Wind chill at 10 °C (50 °F) or below (owner decision, 30 Nov 2026: the NWS range; ECCC itself stops at 0 °C),
///   ECCC's two equations (5 km/h (3 mph) or more, and under 5 km/h):
///   https://climate.weather.gc.ca/glossary_e.html and
///   https://www.canada.ca/en/services/environment/weather/severeweather/wind-chill-index.html
/// - Humidex at 20 °C (68 °F) or above:
///   https://www.canada.ca/en/services/environment/weather/severeweather/humidex.html
///
/// United States:
/// - Wind chill at 50 °F (10 °C) or below with wind over 3 mph (4.8 km/h):
///   https://www.weather.gov/safety/cold-wind-chill-chart
/// - Heat index at 80 °F (26.7 °C) or above: https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml
///
/// Pages checked 25 Dec 2026. Just past the edge of a range its effect fades out over 5 °C (9 °F): our own rule,
/// so the number never jumps. Wind never makes it warmer and humidity never makes it cooler than the air.
nonisolated enum FeelsLike: Equatable, Sendable {
    case windChill(Double)
    case humidex(Double)
    case heatIndex(Double)
    /// Just outside an official range: not a value a weather service would publish, so it is not named.
    case eased(Double)
    case air(Double)

    static let fadeC = 5.0
    /// Owner decision, 30 Nov 2026 (ECCC itself stops at 0 °C).
    static let canadaChillMaxC = 10.0
    static let kmhPerMPH = 1.609344

    var value: Double {
        switch self {
        case .windChill(let v), .humidex(let v), .heatIndex(let v), .eased(let v), .air(let v): v
        }
    }

    // MARK: Official formulas

    /// ECCC, deg C, for 5 km/h or more.
    static func windChill(temp: Double, windKMH: Double) -> Double {
        let v: Double = pow(windKMH, 0.16)
        return 13.12 + 0.6215 * temp - 11.37 * v + 0.3965 * temp * v
    }

    /// NWS, deg F, for more than 3 mph.
    static func usWindChill(fahrenheit f: Double, mph: Double) -> Double {
        let v: Double = pow(mph, 0.16)
        return 35.74 + 0.6215 * f - 35.75 * v + 0.4275 * f * v
    }

    static func humidex(temp: Double, dewPoint: Double) -> Double {
        let e: Double = 6.11 * exp(5417.7530 * (1 / 273.15 - 1 / (dewPoint + 273.15)))
        return temp + 0.5555 * (e - 10.0)
    }

    /// NWS, deg F: Steadman's simple form averaged with the temperature, or from 80 the Rothfusz regression.
    static func heatIndex(fahrenheit f: Double, humidity rh: Double) -> Double {
        let steadman: Double = 0.5 * (f + 61.0 + (f - 68.0) * 1.2 + rh * 0.094)
        let simple: Double = (steadman + f) / 2
        if simple < 80 { return simple }
        let linear: Double = -42.379 + 2.04901523 * f + 10.14333127 * rh - 0.22475541 * f * rh
        let squares: Double = -0.00683783 * f * f - 0.05481717 * rh * rh
        let mixed: Double = 0.00122874 * f * f * rh + 0.00085282 * f * rh * rh - 0.00000199 * f * f * rh * rh
        let index: Double = linear + squares + mixed
        if rh < 13 && f >= 80 && f <= 112 {
            let root: Double = ((17 - abs(f - 95)) / 17).squareRoot()
            return index - (13 - rh) / 4 * root
        }
        if rh > 85 && f >= 80 && f <= 87 {
            return index + (rh - 85) / 10 * (87 - f) / 5
        }
        return index
    }

    /// Magnus formula (a = 17.625, b = 243.04 °C).
    static func dewPoint(temp: Double, humidity: Double?) -> Double? {
        guard let humidity, humidity > 0 else { return nil }
        let g: Double = log(humidity / 100.0) + 17.625 * temp / (243.04 + temp)
        return 243.04 * g / (17.625 - g)
    }

    static func humidity(temp: Double, dewPoint: Double) -> Double {
        100 * exp(17.625 * dewPoint / (243.04 + dewPoint) - 17.625 * temp / (243.04 + temp))
    }

    // MARK: The rule

    /// From the dew point, as a station reports it. Nil only when the air temperature is missing.
    static func from(temp: Double?, windKMH: Double?, dewPoint: Double?, us: Bool = false) -> FeelsLike? {
        guard let temp else { return nil }
        let rh: Double? = dewPoint.map { humidity(temp: temp, dewPoint: $0) }
        return rule(temp: temp, windKMH: windKMH, humidity: rh, dewPoint: dewPoint, us: us)
    }

    /// From the relative humidity, as the models give it.
    static func from(temp: Double?, windKMH: Double?, humidity: Double?, us: Bool = false) -> FeelsLike? {
        guard let temp else { return nil }
        let dew: Double? = Self.dewPoint(temp: temp, humidity: humidity)
        return rule(temp: temp, windKMH: windKMH, humidity: humidity, dewPoint: dew, us: us)
    }

    private static func fade(_ pastEdge: Double) -> Double {
        min(1, max(0, 1 - pastEdge / fadeC))
    }

    private static func rule(temp: Double, windKMH: Double?, humidity: Double?, dewPoint: Double?, us: Bool) -> FeelsLike {
        if let windKMH, windKMH > 0 {
            let cold = us ? usCold(temp: temp, windKMH: windKMH) : canadaCold(temp: temp, windKMH: windKMH)
            if cold.effect < 0 {
                return cold.official ? .windChill(temp + cold.effect) : .eased(temp + cold.effect)
            }
        }
        return us ? usHeat(temp: temp, humidity: humidity) : canadaHeat(temp: temp, dewPoint: dewPoint)
    }

    private static func canadaCold(temp: Double, windKMH: Double) -> (effect: Double, official: Bool) {
        let at: Double = min(temp, canadaChillMaxC)
        let effect: Double = windKMH >= 5
            ? windChill(temp: at, windKMH: windKMH) - at
            : (-1.59 + 0.1345 * at) / 5 * windKMH
        return (min(0, effect) * fade(temp - canadaChillMaxC), temp <= canadaChillMaxC && windKMH >= 5)
    }

    private static func usCold(temp: Double, windKMH: Double) -> (effect: Double, official: Bool) {
        let f: Double = temp * 1.8 + 32
        let mph: Double = windKMH / kmhPerMPH
        let at: Double = min(f, 50)
        let full: Double = (usWindChill(fahrenheit: at, mph: max(mph, 3)) - at) / 1.8
        let effect: Double = min(0, full * min(1, mph / 3))
        return (effect * fade((f - 50) / 1.8), f <= 50 && mph > 3)
    }

    private static func canadaHeat(temp: Double, dewPoint: Double?) -> FeelsLike {
        guard let dewPoint else { return .air(temp) }
        let excess: Double = humidex(temp: 0, dewPoint: dewPoint)
        let effect: Double = max(0, excess) * fade(20 - temp)
        if effect <= 0 { return .air(temp) }
        // ECCC shows a humidex "at least one degree higher than the temperature".
        return temp >= 20 && excess >= 1 ? .humidex(temp + effect) : .eased(temp + effect)
    }

    private static func usHeat(temp: Double, humidity: Double?) -> FeelsLike {
        guard let humidity, humidity > 0 else { return .air(temp) }
        let f: Double = temp * 1.8 + 32
        let at: Double = max(f, 80)
        let full: Double = (heatIndex(fahrenheit: at, humidity: min(humidity, 100)) - at) / 1.8
        let effect: Double = max(0, full) * fade((80 - f) / 1.8)
        if effect <= 0 { return .air(temp) }
        return f >= 80 ? .heatIndex(temp + effect) : .eased(temp + effect)
    }
}
