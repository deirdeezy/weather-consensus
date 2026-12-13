import Foundation

/// Fog and mist as Environment and Climate Change Canada's public city forecast states them, and ECCC fog advisories
/// (the place file's `fog` block, added 29 Nov 2026; docs/JSON_SCHEMA.md). Repeated as issued: the sentences and the
/// alert descriptions are shown exactly as ECCC sent them, credited to ECCC, with no accuracy claim. When the block is
/// missing, unreadable or more than a day old, the app shows nothing about fog.
nonisolated struct FogForecast: Codable, Equatable, Sendable {
    let source: String
    let credit: String
    let licenceURL: String?
    let siteName: String?
    let issuedAt: Date
    let mentions: [Mention]
    let alerts: [Alert]

    /// A forecast older than this is not shown (the backend stops publishing it at the same age).
    static let maxAge: TimeInterval = 24 * 3600

    enum CodingKeys: String, CodingKey {
        case source, credit, mentions, alerts
        case licenceURL = "licence_url"
        case siteName = "site_name"
        case issuedAt = "issued_at"
    }

    nonisolated struct Mention: Codable, Equatable, Sendable, Identifiable {
        /// The ECCC period's date; `period` "day" or "night" (the night runs into the next morning).
        let date: LocalDate
        let period: String
        /// As ECCC names the period: "Tonight", "Monday night".
        let periodName: String
        /// fog, fog patches, mist, ice fog, freezing fog; other values allowed.
        let kind: String?
        /// The forecast sentence, exactly as sent.
        let text: String
        let parts: [Part]
        let from: Date
        let to: Date

        var id: String { "\(date)-\(period)-\(text)" }

        enum CodingKeys: String, CodingKey {
            case date, period, kind, text, parts, from, to
            case periodName = "period_name"
        }
    }

    nonisolated struct Part: Codable, Equatable, Sendable {
        let date: LocalDate
        /// night (0 to 6), morning, afternoon, evening (18 to 24), local.
        let part: String

        /// The slot `DayPart` uses: 0 night, 1 morning, 2 afternoon, 3 evening.
        var slot: Int? { ["night": 0, "morning": 1, "afternoon": 2, "evening": 3][part] }
    }

    nonisolated struct Alert: Codable, Equatable, Sendable, Identifiable {
        let type: String?
        let colour: String?
        /// Exactly as ECCC sent it ("YELLOW ADVISORY - FOG"). The licence asks that alerts are not altered.
        let description: String?
        let issuedAt: Date?
        let expiresAt: Date?
        let url: String?

        var id: String { "\(description ?? "")-\(issuedAt?.timeIntervalSince1970 ?? 0)" }

        enum CodingKeys: String, CodingKey {
            case type, colour, description, url
            case issuedAt = "issued_at"
            case expiresAt = "expires_at"
        }
    }

    /// Shown at all: issued within `maxAge` of now.
    func isCurrent(now: Date) -> Bool {
        now.timeIntervalSince(issuedAt) <= Self.maxAge
    }

    /// Mentions still to come, by the ECCC period's date (a day row shows its day and its night).
    func mentions(on date: LocalDate, now: Date) -> [Mention] {
        guard isCurrent(now: now) else { return [] }
        return mentions.filter { $0.date == date && $0.to > now }
    }

    /// Mentions that cover one of the app's parts of the day (`DayPart`): its local date and slot.
    func mentions(date: LocalDate, slot: Int, now: Date) -> [Mention] {
        guard isCurrent(now: now) else { return [] }
        return mentions.filter { m in m.to > now && m.parts.contains { $0.date == date && $0.slot == slot } }
    }

    /// Alerts in effect now.
    func activeAlerts(now: Date) -> [Alert] {
        guard isCurrent(now: now) else { return [] }
        return alerts.filter { a in
            guard let description = a.description, !description.isEmpty else { return false }
            return a.expiresAt.map { $0 > now } ?? true
        }
    }
}

/// The 1991 to 2020 normal for one day (`days[].normal`, added 29 Nov 2026), deg C.
nonisolated struct DayNormal: Codable, Equatable, Sendable {
    let high: Double?
    let low: Double?
}

/// Where the normals come from (`normals`, added 29 Nov 2026).
nonisolated struct NormalsInfo: Codable, Equatable, Sendable {
    let station: Station
    let years: [Int]

    nonisolated struct Station: Codable, Equatable, Sendable {
        let name: String?
    }
}

/// Words for the normals and the fog lines.
nonisolated enum NormalText {
    /// How far a forecast value is from its normal, worked out from the two numbers as the opened day shows them
    /// (one decimal in the chosen unit), so the stated difference always matches them (owner, 29 Nov 2026):
    /// "1.2° above normal", "0.5° below normal"; under half a degree "near normal". Nil when either is missing.
    static func compare(_ value: Double?, normal: Double?, unit: TemperatureUnit) -> String? {
        guard let value, let normal else { return nil }
        let tenths = { (c: Double) in Int((ValueText.converted(c, to: unit) * 10).rounded()) }
        let diff = tenths(value) - tenths(normal)
        if abs(diff) < 5 { return String(localized: "near normal", comment: "Opened day: the forecast is within half a degree of the normal") }
        let amount = (Double(abs(diff)) / 10).formatted(.number.precision(.fractionLength(1))) + "°"
        return diff > 0
            ? String(localized: "\(amount) above normal", comment: "Opened day: degrees above the 1991 to 2020 normal, one decimal ('1.2°')")
            : String(localized: "\(amount) below normal", comment: "Opened day: degrees below the 1991 to 2020 normal, one decimal ('0.5°')")
    }

    /// "High 3° above normal · low near normal".
    static func line(_ day: PlaceForecast.Day, unit: TemperatureUnit) -> String? {
        guard let normal = day.normal,
              let high = compare(day.high, normal: normal.high, unit: unit),
              let low = compare(day.low, normal: normal.low, unit: unit) else { return nil }
        return String(localized: "High \(high) · low \(low)",
                      comment: "Opened day: the high and low compared with the normal. Values: '3° above normal', 'near normal'")
    }

    /// "1991 to 2020 average from Environment Canada station records, Kitimat Townsite" (owner's wording, 29 Nov 2026),
    /// for the opened day and About.
    static func source(_ info: NormalsInfo?) -> String {
        let years = info.flatMap { $0.years.count == 2 ? "\($0.years[0]) to \($0.years[1])" : nil } ?? "1991 to 2020"
        if let name = info?.station.name {
            return String(localized: "\(years) average from Environment Canada station records, \(name)",
                          comment: "Where the normal comes from. Values: years ('1991 to 2020'), ECCC station name")
        }
        return String(localized: "\(years) average from Environment Canada station records",
                      comment: "Where the normal comes from, no station name. Value: years ('1991 to 2020')")
    }
}

nonisolated enum FogText {
    /// "Issued 5:00 AM", in the place's time zone; shown with the ECCC credit line.
    static func issued(_ fog: FogForecast, timeZone: TimeZone) -> String {
        let time = fog.issuedAt.formatted(Date.FormatStyle(timeZone: timeZone).hour().minute())
        return String(localized: "Issued \(time)",
                      comment: "Fog lines: when Environment Canada issued the forecast. Value: local time")
    }

    /// "Tonight: Fog patches developing after midnight." The sentence is ECCC's own.
    static func sentence(_ m: FogForecast.Mention) -> String {
        "\(m.periodName): \(m.text)"
    }

    /// Short word for a closed row or a part of the day: "Fog" or "Mist".
    static func short(_ mentions: [FogForecast.Mention]) -> String {
        mentions.allSatisfy { $0.kind == "mist" }
            ? String(localized: "Mist", comment: "Short label: Environment Canada's forecast names mist")
            : String(localized: "Fog", comment: "Short label: Environment Canada's forecast names fog")
    }

    /// VoiceOver: "Environment Canada forecast: Tonight: Fog patches developing after midnight."
    static func spoken(_ mentions: [FogForecast.Mention]) -> String {
        let text = mentions.map(sentence).joined(separator: " ")
        return String(localized: "Environment Canada forecast: \(text)",
                      comment: "VoiceOver: fog or mist sentences from Environment Canada's forecast")
    }

    /// "Until 12:01 PM", in the place's time zone.
    static func until(_ date: Date, timeZone: TimeZone) -> String {
        let time = date.formatted(Date.FormatStyle(timeZone: timeZone).weekday(.abbreviated).hour().minute())
        return String(localized: "Until \(time)", comment: "When Environment Canada's alert expires. Value: local time, with the weekday when not today")
    }

    /// Now card fog chip and popover title (owner, 13 Dec 2026).
    static let possibleFog = String(localized: "Possible fog",
                                    comment: "Now card chip and popover title: fog possible from the station reading or Environment Canada's forecast")

    /// Possible fog popover: heading for the station reading section.
    static let stationReadingHeading = String(localized: "Station reading",
                                              comment: "Possible fog popover: heading for the station's own reading")

    /// Possible fog popover: honest accuracy note from the Terrace airport tests (docs/ALGORITHM.md, rule D2).
    static let stationHintExplainer = String(localized: "When the station reads like this, fog was there about 3 times in 4 in our tests at Terrace airport. It misses about half of fog, so no tag does not mean no fog.",
                                             comment: "Possible fog popover: how accurate the station reading rule was at Terrace airport")

    /// A temperature difference in deg C converted to the chosen unit (x 1.8 for deg F, one decimal, joined with NBSP).
    static func spread(_ celsius: Double, in unit: TemperatureUnit) -> String {
        let scaled = unit == .celsius ? celsius : celsius * 1.8
        let tenths = (abs(scaled) * 10).rounded() / 10
        let symbol = unit == .celsius ? "°C" : "°F"
        return (tenths == 0 ? 0 : tenths).formatted(.number.precision(.fractionLength(1))) + ValueText.nbsp + symbol
    }

    /// Possible fog popover: extra note on the station line when precipitation is falling too.
    static let stationWhileFallingNote = String(localized: "Rain or snow can also cut visibility.",
                                                comment: "Possible fog popover: note added when precipitation is falling alongside a station fog reading")

    /// "Humidity 98%, air and dew point 0.5 °C apart, wind 2 km/h." in the user's chosen units,
    /// plus the rain/snow visibility note when precipitation is falling.
    static func stationReading(_ hint: StationObservation.FogHint, units: UnitChoice) -> String {
        let humidity = ValueText.percent(hint.humidity)
        let spreadText = spread(hint.spreadC, in: units.temperature)
        let wind = ValueText.wind(hint.windKMH, in: units.wind)
        let reading = String(localized: "Humidity \(humidity), air and dew point \(spreadText) apart, wind \(wind).",
                             comment: "Possible fog popover: station's humidity, temperature-dew point spread and wind speed")
        guard hint.whileFalling else { return reading }
        return reading + " " + stationWhileFallingNote
    }

    /// VoiceOver label for the Now card's "Possible fog" chip.
    static func spokenNow(hint: StationObservation.FogHint?, mentions: [FogForecast.Mention], units: UnitChoice) -> String {
        var parts: [String] = [possibleFog]
        if let hint { parts.append(stationReading(hint, units: units)) }
        if !mentions.isEmpty { parts.append(spoken(mentions)) }
        return parts.joined(separator: ". ")
    }
}
