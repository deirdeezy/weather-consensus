import Foundation

/// Environment and Climate Change Canada's alerts for the place (the place file's `alerts` block, added 30 Nov 2026;
/// docs/JSON_SCHEMA.md). Every event on ECCC's public city page, exactly as sent, plus when the backend last checked
/// that page. Shown as ECCC sent it: descriptions are never changed (licence), credited, and never presented as ours.
/// Safety rule (owner, 30 Nov 2026): when the last check is old or missing the app must not imply "no alerts".
nonisolated struct EcccAlerts: Codable, Equatable, Sendable {
    let source: String
    let credit: String
    let licenceURL: String?
    let siteName: String?
    /// ECCC's own page for the place.
    let pageURL: String?
    /// Last successful check of ECCC's city page. Nil: never checked.
    let checkedAt: Date?
    let staleAfterMinutes: Int
    let events: [Event]

    enum CodingKeys: String, CodingKey {
        case source, credit, events
        case licenceURL = "licence_url"
        case siteName = "site_name"
        case pageURL = "page_url"
        case checkedAt = "checked_at"
        case staleAfterMinutes = "stale_after_minutes"
    }

    nonisolated struct Event: Codable, Equatable, Sendable, Identifiable {
        /// As sent: warning, watch, advisory, statement, ended; other values allowed.
        let type: String?
        let priority: String?
        /// ECCC's alert colour level as sent: yellow, orange, red.
        let colour: String?
        /// Exactly as ECCC sent it ("YELLOW ADVISORY - FOG"). Never altered.
        let description: String?
        let issuedAt: Date?
        let expiresAt: Date?
        /// ECCC's page for the alert, with the full text.
        let url: String?

        var id: String { "\(description ?? "")-\(issuedAt?.timeIntervalSince1970 ?? 0)-\(url ?? "")" }

        enum CodingKeys: String, CodingKey {
            case type, priority, colour, description, url
            case issuedAt = "issued_at"
            case expiresAt = "expires_at"
        }

        var level: AlertLevel { AlertLevel(colour) }
    }

    /// Events in effect on the device's clock: a description, not ended, not expired.
    func active(now: Date) -> [Event] {
        events.filter { e in
            guard let d = e.description, !d.isEmpty, e.type?.lowercased() != "ended" else { return false }
            return e.expiresAt.map { $0 > now } ?? true
        }
    }

    /// The last check is missing or older than `staleAfterMinutes` on the device's clock. The file on the phone
    /// can be old too (offline), so this never trusts the file's own `stale` flag alone.
    func isStale(now: Date) -> Bool {
        guard let checkedAt else { return true }
        return now.timeIntervalSince(checkedAt) > TimeInterval(staleAfterMinutes * 60)
    }

    /// Fallback when a file has no threshold: the backend's own (citypage.ALERTS_STALE_AFTER_MIN).
    static let defaultStaleAfterMinutes = 90

    init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        source = try c.decode(String.self, forKey: .source)
        credit = try c.decode(String.self, forKey: .credit)
        licenceURL = try c.decodeIfPresent(String.self, forKey: .licenceURL)
        siteName = try c.decodeIfPresent(String.self, forKey: .siteName)
        pageURL = try c.decodeIfPresent(String.self, forKey: .pageURL)
        checkedAt = try c.decodeIfPresent(Date.self, forKey: .checkedAt)
        staleAfterMinutes = (try c.decodeIfPresent(Int.self, forKey: .staleAfterMinutes)) ?? Self.defaultStaleAfterMinutes
        events = (try? c.decode([Event].self, forKey: .events)) ?? []
    }

    init(source: String, credit: String, licenceURL: String?, siteName: String?, pageURL: String?,
         checkedAt: Date?, staleAfterMinutes: Int, events: [Event]) {
        self.source = source
        self.credit = credit
        self.licenceURL = licenceURL
        self.siteName = siteName
        self.pageURL = pageURL
        self.checkedAt = checkedAt
        self.staleAfterMinutes = staleAfterMinutes
        self.events = events
    }
}

/// ECCC's alert colour level. Banner fill and text colours keep 4.5:1 or more (WCAG 2.x, tested), and are the same in
/// light and dark mode, so the banner reads the same on every sky.
nonisolated enum AlertLevel: Equatable, Sendable {
    case yellow, orange, red, other

    init(_ colour: String?) {
        switch colour?.lowercased() {
        case "yellow": self = .yellow
        case "orange": self = .orange
        case "red": self = .red
        default: self = .other
        }
    }

    var fill: RGB {
        switch self {
        case .yellow: RGB(0xF5C542)
        case .orange: RGB(0xF08A3C)
        case .red: RGB(0xB3261E)
        case .other: RGB(0x3D4F6B)
        }
    }

    var text: RGB {
        switch self {
        case .yellow, .orange: RGB(0x1A1A1A)
        case .red, .other: RGB(0xFFFFFF)
        }
    }
}

/// Words around the alerts. ECCC's own descriptions are never built here; they are shown verbatim.
nonisolated enum AlertText {
    /// "10:56 AM" today, "Mon 10:56 AM" on another day, in the place's time zone.
    static func time(_ date: Date, now: Date, timeZone: TimeZone) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let style = Date.FormatStyle(timeZone: timeZone)
        return calendar.isDate(date, inSameDayAs: now)
            ? date.formatted(style.hour().minute())
            : date.formatted(style.weekday(.abbreviated).hour().minute())
    }

    static func checked(_ alerts: EcccAlerts, now: Date, timeZone: TimeZone) -> String {
        guard let at = alerts.checkedAt else {
            return String(localized: "Environment Canada alerts not checked yet",
                          comment: "Weather tab: the backend has never read Environment Canada's alerts for the place")
        }
        return String(localized: "Alerts checked \(time(at, now: now, timeZone: timeZone))",
                      comment: "When Environment Canada's alerts were last checked. Value: local time ('10:56 AM' or 'Mon 10:56 AM')")
    }

    /// Shown when there are no events and the last check is recent.
    static func none(_ alerts: EcccAlerts, now: Date, timeZone: TimeZone) -> String {
        let at = alerts.checkedAt.map { time($0, now: now, timeZone: timeZone) } ?? ""
        return String(localized: "No Environment Canada alerts as of \(at)",
                      comment: "Weather tab: the last check of Environment Canada's alerts found none. Value: local time")
    }

    /// Title of the warning shown when the last check is old or missing.
    static func notChecked(_ alerts: EcccAlerts, now: Date, timeZone: TimeZone) -> String {
        guard let at = alerts.checkedAt else {
            return String(localized: "Alerts not checked yet",
                          comment: "Weather tab: Environment Canada's alerts have never been read for this place")
        }
        return String(localized: "Alerts not checked since \(time(at, now: now, timeZone: timeZone))",
                      comment: "Weather tab: the last check of Environment Canada's alerts is old. Value: local time")
    }

    static let mayBeInEffect = String(localized: "Environment Canada alerts may be in effect. Check weather.gc.ca.",
                                      comment: "Weather tab: under 'Alerts not checked since...'; plain safety advice")

    static func until(_ date: Date, now: Date, timeZone: TimeZone) -> String {
        String(localized: "Until \(time(date, now: now, timeZone: timeZone))",
               comment: "When Environment Canada's alert expires. Value: local time, with the weekday when not today")
    }

    static func issued(_ date: Date, now: Date, timeZone: TimeZone) -> String {
        time(date, now: now, timeZone: timeZone)
    }

    static let independence = String(localized: "Shown exactly as Environment Canada sent it. Weather Consensus is an independent app, not Environment Canada.",
                                      comment: "Alert details: the alert is repeated as sent; no official status or endorsement")

    static let fullText = String(localized: "Environment Canada's city page gives this headline. The full alert is on its page.",
                                 comment: "Alert details: why the full text is one tap away")

    /// VoiceOver: "Environment Canada alert: YELLOW ADVISORY - FOG. Until 12:01 PM."
    static func spoken(_ event: EcccAlerts.Event, now: Date, timeZone: TimeZone) -> String {
        let until = event.expiresAt.map { " " + Self.until($0, now: now, timeZone: timeZone) + "." } ?? ""
        return String(localized: "Environment Canada alert: \(event.description ?? "").\(until)",
                      comment: "VoiceOver: an alert banner. Values: ECCC's description as sent, then ' Until 12:01 PM.' or nothing")
    }
}
