import Foundation

/// A marine area with its own tab content: ECCC forecast site, buoy, tide station and model point.
/// Only areas with verified sources are listed (`docs/marine/README.md`); the picker lists `all`.
nonisolated struct CoastalArea: Hashable, Identifiable, Sendable {
    let rawValue, name: String
    let placeIDs: [String]
    let station, buoy, site: String
    let zone: TimeZone
    let forecastURL: URL
    /// Names shown beside the sources, so a later area never shows Douglas Channel's.
    let buoyName, tideStationName: String
    /// Where sunrise and sunset are worked out for the Fishing tiles.
    let daylightName: String
    let daylightLatitude, daylightLongitude: Double
    /// DFO recreational subarea for the launch, shown on the Fishing tiles.
    let fishingSubarea: String
    /// How far the tide station's prediction carries to the launches in this area.
    let tideNote: String
    var id: String { rawValue }

    static let douglasChannel = Self(rawValue: "douglas-channel", name: String(localized: "Douglas Channel"),
                                     placeIDs: ["kitimat", "mk-bay-marina"], station: "09140", buoy: "46181",
                                     site: "m0000152", zone: TimeZone(identifier: "America/Vancouver")!,
                                     forecastURL: URL(string: "https://weather.gc.ca/marine/forecast_e.html?mapID=01&siteID=03700")!,
                                     buoyName: "Nanakwa Shoal", tideStationName: "Kitimat",
                                     daylightName: "MK Bay", daylightLatitude: 53.9806, daylightLongitude: -128.652,
                                     fishingSubarea: "6-1",
                                     tideNote: String(localized: "The Kitimat station is at the head of Kitimat Arm, across the upper arm from MK Bay Marina. Times and heights at your launch can differ. Farther down-channel, choose a closer station on tides.gc.ca. Current and slack are not predicted here."))

    /// Every area the Marine tab offers, in picker order. Add one only with verified sources.
    static let all: [Self] = [douglasChannel]

    static func forPlace(_ id: String) -> Self? {
        all.first { $0.placeIDs.contains(id) }
    }

    static func withID(_ id: String) -> Self? {
        all.first { $0.rawValue == id }
    }

    var tideURL: URL { URL(string: "https://tides.gc.ca/en/stations/" + station)! }
    var warningsURL: URL { forecastURL }
}

/// ECCC's marine wind levels, from the "Guide to marine weather forecasts" (Marine Alerting Program, canada.ca,
/// page modified 27 Oct 2026, read 3 Dec 2026): strong wind 20 to 33 kt, gale force 34 to 47 kt, storm force
/// 48 to 63 kt, hurricane force 64 kt or more. The levels apply to the mean wind, not gusts. ECCC sets no knot
/// boundary between light and moderate winds, so everything under 20 kt is one band here.
/// Words and colours only: never "safe" or "go".
nonisolated enum MarineStrength: Int, CaseIterable, Comparable, Sendable {
    case lightToModerate, strong, gale, storm, hurricane

    static let guide = URL(string: "https://www.canada.ca/en/environment-climate-change/services/general-marine-weather-information/publications/guide-forecasts.html")!

    init(knots: Int) {
        switch knots {
        case ..<20: self = .lightToModerate
        case 20...33: self = .strong
        case 34...47: self = .gale
        case 48...63: self = .storm
        default: self = .hurricane
        }
    }

    /// From a mean wind in km/h (the published unit); nil when the value is missing or not a wind.
    init?(kmh: Double?) {
        guard let knots = MarineWind.knots(kmh) else { return nil }
        self.init(knots: knots)
    }

    static func < (a: Self, b: Self) -> Bool { a.rawValue < b.rawValue }

    /// A caution for the gusts, on the same knot steps, when they reach 20 kt or more and a higher level than the
    /// mean wind. ECCC's levels follow the mean wind, so a calm wind level must never stand alone beside strong or
    /// gale-force gusts. Nil when the gusts add nothing to the wind level.
    static func gustCaution(gustKmh: Double?, windKmh: Double?) -> Self? {
        guard let gust = Self(kmh: gustKmh), gust >= .strong else { return nil }
        if let wind = Self(kmh: windKmh), wind >= gust { return nil }
        return gust
    }

    /// The gust caution's words. Never says "safe".
    var gustName: String {
        switch self {
        case .lightToModerate: String(localized: "Light gusts", comment: "Marine gusts under 20 knots (not shown as a caution)")
        case .strong: String(localized: "Strong gusts", comment: "Marine gust caution: gusts 20 to 33 knots")
        case .gale: String(localized: "Gale-force gusts", comment: "Marine gust caution: gusts 34 to 47 knots")
        case .storm: String(localized: "Storm-force gusts", comment: "Marine gust caution: gusts 48 to 63 knots")
        case .hurricane: String(localized: "Hurricane-force gusts", comment: "Marine gust caution: gusts 64 knots or more")
        }
    }

    var name: String {
        switch self {
        case .lightToModerate: String(localized: "Light to moderate", comment: "Marine wind level under 20 knots")
        case .strong: String(localized: "Strong wind", comment: "Marine wind level, ECCC: 20 to 33 knots")
        case .gale: String(localized: "Gale force", comment: "Marine wind level, ECCC: 34 to 47 knots")
        case .storm: String(localized: "Storm force", comment: "Marine wind level, ECCC: 48 to 63 knots")
        case .hurricane: String(localized: "Hurricane force", comment: "Marine wind level, ECCC: 64 knots or more")
        }
    }

    var range: String {
        switch self {
        case .lightToModerate: String(localized: "Under 20\u{00A0}kt")
        case .strong: String(localized: "20 to 33\u{00A0}kt")
        case .gale: String(localized: "34 to 47\u{00A0}kt")
        case .storm: String(localized: "48 to 63\u{00A0}kt")
        case .hurricane: String(localized: "64\u{00A0}kt or more")
        }
    }

    /// Pill and chart colour. Light to moderate is a plain pale blue, never green: no colour here means "go".
    var fill: RGB {
        switch self {
        case .lightToModerate: RGB(0xBFE3FF)
        case .strong: RGB(0xF5C542)
        case .gale: RGB(0xF08A3C)
        case .storm: RGB(0xFF6B6B)
        case .hurricane: RGB(0xD9A6FF)
        }
    }

    /// Text on the pill.
    static let ink = RGB(0x0C2A2B)

    /// The first knot value of the level, for chart reference lines.
    var lowerKnots: Int {
        switch self {
        case .lightToModerate: 0
        case .strong: 20
        case .gale: 34
        case .storm: 48
        case .hurricane: 64
        }
    }
}

nonisolated enum MarineWind {
    static let kmhPerKnot = 1.852

    /// Whole knots from km/h, half away from zero; nil for a missing or impossible value.
    static func knots(_ kmh: Double?) -> Int? {
        guard let kmh, (0...1000).contains(kmh) else { return nil }
        return Int((kmh / kmhPerKnot).rounded())
    }

    /// "12 kt".
    static func knotsText(_ kmh: Double?) -> String {
        guard let k = knots(kmh) else { return MarineFormat.missing }
        return String(localized: "\(k)\u{00A0}kt")
    }

    /// The same wind in the app's own unit: "22 km/h" or "14 mph".
    static func appUnitText(_ kmh: Double?, _ unit: WindUnit) -> String {
        guard let kmh, (0...1000).contains(kmh) else { return MarineFormat.missing }
        return ValueText.wind(kmh, in: unit)
    }

    /// Arrow rotation for a wind from `degrees`: the arrow points the way the wind blows. nil when calm or unknown.
    static func arrow(from degrees: Double?, kmh: Double?) -> Double? {
        guard let degrees, (0...360).contains(degrees), let k = knots(kmh), k > 0 else { return nil }
        return (degrees + 180).truncatingRemainder(dividingBy: 360)
    }

    /// The highest wind speed in knots for an ECCC marine forecast product.
    /// Wave forecasts never produce a wind speed.
    static func peakKnots(for product: MarineForecast.Product) -> Int? {
        guard product.kind != "waveForecast" else { return nil }
        return peakKnots(in: product.lines)
    }

    /// The highest wind number in knots across every wind sentence in an ECCC forecast
    /// ("Wind southeast 15 knots increasing to gales 35 to 45 this evening" gives 45).
    /// Wave heights in metres and non-wind measurements (visibility, temperature, times) are ignored.
    /// nil when no wind speed is stated. ECCC's "Wind light." has no number and gives nil.
    static func peakKnots(in lines: [String]) -> Int? {
        let windWaves = try! Regex(#"(?i)\bwind\s+waves?\b"#)
        let windCue = try! Regex(#"(?i)\b(?:winds?|knots?|kts?|gales?|gusts?|gusting|storm\s+force|hurricane\s+force)\b"#)
        let nonWindTopic = try! Regex(#"(?i)\b(?:waves?|seas|swells?|visibility|temperatures?|freezing\s+spray|issued)\b|^\s*(?:highs?|lows?)\b"#)
        let clockTime = try! Regex(#"\b\d{1,2}:\d{2}\b"#)
        let nonKnotQuantity = try! Regex(#"(?i)\b\d+(?:[./]\d+)?(?:\s*(?:to|or|-)\s*\d+(?:[./]\d+)?)*\s*(?:(?:metres?|meters?|centimetres?|centimeters?|millimetres?|millimeters?|kilometres?|kilometers?|nautical\s+miles?|miles?|feet|foot|degrees?|hours?|hrs?|minutes?|mins?|days?|seconds?|secs?|percent|cm|mm|km|nm|mi|ft|m|a\.?m|p\.?m|utc|pst|pdt|est|edt|mst|mdt|cst|cdt|ast|adt|nst|ndt)(?![a-zA-Z])|°[cf]?|%)"#)

        var highest: Int?
        var inWindContext = false

        for line in lines {
            let stripped = line
                .replacing(clockTime, with: " ")
                .replacing(nonKnotQuantity, with: " ")
            for raw in sentences(in: stripped) {
                let normalized = String(raw).replacing(windWaves, with: " waves ")
                let hasWindCue = normalized.firstMatch(of: windCue) != nil
                let hasNonWindTopic = normalized.firstMatch(of: nonWindTopic) != nil

                if hasWindCue {
                    inWindContext = true
                } else if hasNonWindTopic {
                    inWindContext = false
                    continue
                } else if !inWindContext {
                    continue
                }

                let numbers = normalized
                    .split(whereSeparator: { !$0.isNumber })
                    .compactMap { Int($0) }
                    .filter { (0...200).contains($0) }
                if let maxInSentence = numbers.max() {
                    highest = max(highest ?? maxInSentence, maxInSentence)
                }
            }
        }
        return highest
    }

    /// Split on sentence-ending periods and newlines without splitting decimal numbers such as "1.5".
    private static func sentences(in line: String) -> [Substring] {
        var result: [Substring] = []
        var start = line.startIndex
        var index = start
        while index < line.endIndex {
            let char = line[index]
            let next = line.index(after: index)
            let isDecimal = char == "."
                && index > line.startIndex && line[line.index(before: index)].isNumber
                && next < line.endIndex && line[next].isNumber
            if (char == "." && !isDecimal) || char == "\n" {
                if start < index { result.append(line[start..<index]) }
                start = next
            }
            index = next
        }
        if start < line.endIndex { result.append(line[start..<line.endIndex]) }
        return result
    }
}

/// One local calendar day of model hours (partial at the ends), for the Next days rows.
nonisolated struct MarineDay: Identifiable, Sendable {
    let start: Date
    let hours: [MarineForecast.Hour]
    var id: Date { start }

    var lowWind: Double? { hours.compactMap(\.wind).min() }
    var highWind: Double? { hours.compactMap(\.wind).max() }
    var highGust: Double? { hours.compactMap(\.gust).max() }
    /// Sum of the hours that have an amount; nil when none has one.
    var rain: Double? {
        let amounts = hours.compactMap(\.rain)
        return amounts.isEmpty ? nil : amounts.reduce(0, +)
    }
    var strength: MarineStrength? { MarineStrength(kmh: highWind) }
    /// Direction of the windiest hour.
    var direction: Double? { hours.filter { $0.wind != nil }.max { $0.wind! < $1.wind! }?.direction }
    var first: Date { hours.first?.time ?? start }
    var last: Date { hours.last?.time ?? start }

    static func group(_ hours: [MarineForecast.Hour], zone: TimeZone) -> [Self] {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let groups = Dictionary(grouping: hours) { calendar.startOfDay(for: $0.time) }
        return groups.keys.sorted().map { Self(start: $0, hours: groups[$0]!.sorted { $0.time < $1.time }) }
    }
}

nonisolated struct MarineForecast: Decodable, Sendable {
    let version: Int
    let area: String
    let published: Date
    let official: Bulletin?
    let buoy: Buoy?
    let model: Model
    let tides: TideSource
    let credits: [Credit]

    struct Bulletin: Decodable, Sendable {
        let site: String
        let updated, checked: Date
        let complete: Bool
        let products: [Product]
        let events: [Event]

        /// A complete check at most 90 minutes old on the device's clock (one missed hourly check plus margin, as the
        /// land alerts). A saved copy counts the same as a fresh download while its check is that recent (to-do #84):
        /// the check's own time, not where the file came from, says how current it is.
        func warningsVerified(at now: Date) -> Bool {
            complete && checked.isRecent(at: now, hours: 1.5) && updated.isRecent(at: now, hours: 12)
        }
    }

    struct Product: Decodable, Sendable {
        let kind, location: String
        let issued: Date
        let lines: [String]
    }
    struct Event: Decodable, Sendable {
        let name, location, status: String
    }
    struct Buoy: Decodable, Sendable {
        let station: String
        let observed: Date
        let water, waves, windMS, gustMS, direction: Double?
    }
    struct TideSource: Decodable, Sendable {
        let station, mode, datum: String
    }
    struct Credit: Decodable, Sendable {
        let text: String
        let url: URL
        let licence: URL?
    }
    struct Grid: Decodable, Sendable {
        let id: String
        let lat, lon: Double
        let run: Date
    }
    struct Hour: Decodable, Identifiable, Sendable {
        let time: Date
        let wind, gust, direction, rain, visibility: Double?
        let models: [String]
        var id: Date { time }
    }
    struct WindFix: Decodable, Sendable, Equatable {
        let adjusted: Bool
        let buoy: String?
        let fit_end: String?
    }
    struct Model: Decodable, Sendable {
        let grids: [Grid]
        let hours: [Hour]
        let wind_fix: WindFix?
    }

    func hours(at now: Date) -> [Hour] {
        guard published.isRecent(at: now, hours: 6) else { return [] }
        let fresh = Set(model.grids.filter { $0.run.isRecent(at: now, hours: 18) }.map(\.id))
        return model.hours.filter { $0.time.addingTimeInterval(3600) > now &&
            !$0.models.isEmpty && $0.models.allSatisfy(fresh.contains) }
    }

    func hour(for date: Date, now: Date) -> Hour? {
        hours(at: now).first { $0.time <= date && date < $0.time.addingTimeInterval(3600) }
    }

    static func decode(_ bytes: Data, for area: CoastalArea) throws -> Self {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .secondsSince1970
        let d = try decoder.decode(Self.self, from: bytes)
        let safeRain = d.model.hours.allSatisfy { $0.rain.map { (0...100_000).contains($0) } ?? true }
        guard safeRain, d.version == 1, d.area == area.rawValue, d.tides.station == area.station,
              d.tides.mode == "linkOnly", d.tides.datum == "Chart Datum",
              d.official.map({ $0.site == area.site }) ?? true,
              d.buoy.map({ $0.station == area.buoy }) ?? true,
              zip(d.model.hours, d.model.hours.dropFirst()).allSatisfy({ $0.time < $1.time })
        else { throw CocoaError(.fileReadCorruptFile) }
        return d
    }
}

nonisolated extension Date {
    func isRecent(at now: Date, hours: Double) -> Bool {
        (0...hours * 3600).contains(now.timeIntervalSince(self))
    }
}

/// The app reads the same allowlisted Pages transport as the land forecast.
/// Separate cache and actor keep concurrent, older responses from replacing new ones.
actor MarineStore {
    static let shared = MarineStore(directory: URL.applicationSupportDirectory.appending(path: "MarineForecasts"))
    let directory: URL
    let fetch: ForecastLoader.Fetch

    /// Tests can remove the wait without changing the attempt count.
    let retryPause: Duration?
    /// The newest file this visit, for when it could not be saved (storage full).
    private var latest: [CoastalArea: MarineForecast] = [:]

    init(directory: URL, retryPause: Duration? = nil,
         fetch: @escaping ForecastLoader.Fetch = ForecastLoader.liveFetch()) {
        self.directory = directory
        self.retryPause = retryPause
        self.fetch = fetch
    }

    func saved(_ area: CoastalArea) -> MarineForecast? {
        guard let data = try? Data(contentsOf: directory.appending(path: area.rawValue + ".json")) else { return nil }
        return try? MarineForecast.decode(data, for: area)
    }

    /// The newer of the saved file and the last good download.
    private func newest(_ area: CoastalArea) -> MarineForecast? {
        guard let kept = latest[area] else { return saved(area) }
        guard let saved = saved(area), saved.published > kept.published else { return kept }
        return saved
    }

    func load(_ area: CoastalArea) async -> (MarineForecast?, cached: Bool) {
        let filename = area.rawValue + ".json"
        let url = ForecastEndpoint.base.appending(path: "marine/" + filename)
        func download() async throws -> (Data, MarineForecast) {
            var remaining = RefreshRecovery.delays[...]
            while true {
                try Task.checkCancellation()
                do {
                    let bytes = try await fetch(url)
                    do { return (bytes, try MarineForecast.decode(bytes, for: area)) }
                    catch { throw LoadProblem.unreadable(String(describing: error)) }
                } catch {
                    try Task.checkCancellation()
                    RefreshRecovery.record(ForecastLoader.problem(from: error), marine: true)
                    guard let delay = remaining.popFirst() else { throw error }
                    try await Task.sleep(for: retryPause ?? delay)
                }
            }
        }
        do {
            let (bytes, fresh) = try await download()
            if let old = newest(area), old.published > fresh.published { return (old, true) }
            latest[area] = fresh
            do {
                try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
                try bytes.write(to: directory.appending(path: filename), options: .atomic)
                var values = URLResourceValues()
                values.isExcludedFromBackup = true
                var folder = directory
                try folder.setResourceValues(values)
            } catch {
                // The valid network result is usable for this visit even when storage is full.
                return (fresh, false)
            }
            return (fresh, false)
        } catch {
            return (newest(area), true)
        }
    }
}
