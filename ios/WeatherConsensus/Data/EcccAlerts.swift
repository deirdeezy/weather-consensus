import Foundation

/// Environment and Climate Change Canada's alerts for the place (the place file's `alerts` block, added 30 Nov 2026;
/// docs/JSON_SCHEMA.md). Every event on ECCC's public city page, exactly as sent, plus when the backend last checked
/// that page. Shown as ECCC sent it: descriptions are never changed (licence), credited, and never presented as ours.
/// Safety rule (owner, 30 Nov 2026): when the last check is old or missing the app must not imply "no alerts".
nonisolated struct EcccAlerts: Codable, Equatable, Sendable {
    let source: String
    let credit: String
    let licenceURL: String?
    /// ECCC's reporting area for the place: Lakelse Lake uses Terrace's city page, MK Bay Marina Kitimat's.
    let siteName: String?
    /// ECCC's own page for the place.
    let pageURL: String?
    /// Last successful check of ECCC's city page. Nil: never checked (or unreadable).
    let checkedAt: Date?
    let staleAfterMinutes: Int
    let events: [Event]
    /// The file's own `stale` flag: the backend could not vouch for the check when it published.
    let fileStale: Bool
    /// The backend bound the check to the saved city file (`check_verified`, to-do #56). False when absent.
    let checkVerified: Bool
    /// Why `checkVerified` is false, as the backend says it.
    let checkProblem: String?
    /// Events (or the whole list) this app could not read. Readable events are kept; the check is then incomplete.
    let unreadableEvents: Int

    enum CodingKeys: String, CodingKey {
        case source, credit, events, stale
        case licenceURL = "licence_url"
        case siteName = "site_name"
        case pageURL = "page_url"
        case checkedAt = "checked_at"
        case staleAfterMinutes = "stale_after_minutes"
        case checkVerified = "check_verified"
        case checkProblem = "check_problem"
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

    /// Everything about the check could be read and the backend vouched for it.
    var isComplete: Bool { unreadableEvents == 0 && checkVerified && !fileStale }

    /// Complete and recent on the device's clock: the only state in which "nothing in effect" may be said.
    func isCheckGood(now: Date) -> Bool { isComplete && !isStale(now: now) }

    /// The all-clear (owner rule, 30 Nov 2026; to-do #56): a complete, recent, verified check with nothing in effect.
    func allClear(now: Date) -> Bool { isCheckGood(now: now) && active(now: now).isEmpty }

    /// Fallback when a file has no threshold: the backend's own (citypage.ALERTS_STALE_AFTER_MIN).
    static let defaultStaleAfterMinutes = 90
    static let eccc = "Environment and Climate Change Canada"
    static let ecccCredit = "Data Source: Environment and Climate Change Canada"

    /// A block that is there but cannot be read at all: shown as "not checked", never as nothing.
    static let unreadable = EcccAlerts(source: eccc, credit: ecccCredit, licenceURL: nil, siteName: nil, pageURL: nil,
                                       checkedAt: nil, staleAfterMinutes: defaultStaleAfterMinutes, events: [],
                                       fileStale: true, checkVerified: false, checkProblem: "unreadable",
                                       unreadableEvents: 1)

    /// Reads what it can and never throws: a field that cannot be read makes the check incomplete instead of
    /// dropping the block, and events are read one by one so one bad event never drops a valid warning.
    init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        func read<T: Decodable>(_ type: T.Type, _ key: CodingKeys) -> (value: T?, ok: Bool) {
            guard c.contains(key) else { return (nil, true) }
            if (try? c.decodeNil(forKey: key)) == true { return (nil, true) }
            guard let value = try? c.decode(type, forKey: key) else { return (nil, false) }
            return (value, true)
        }
        source = read(String.self, .source).value ?? Self.eccc
        credit = read(String.self, .credit).value ?? Self.ecccCredit
        licenceURL = read(String.self, .licenceURL).value
        siteName = read(String.self, .siteName).value
        pageURL = read(String.self, .pageURL).value
        let checked = read(Date.self, .checkedAt)
        checkedAt = checked.value
        staleAfterMinutes = read(Int.self, .staleAfterMinutes).value ?? Self.defaultStaleAfterMinutes
        let stale = read(Bool.self, .stale)
        fileStale = stale.value ?? true
        checkVerified = read(Bool.self, .checkVerified).value ?? false
        checkProblem = read(String.self, .checkProblem).value

        var kept: [Event] = []
        var bad = (checked.ok && stale.ok) ? 0 : 1
        if var list = try? c.nestedUnkeyedContainer(forKey: .events) {
            while !list.isAtEnd {
                if let event = try? list.decode(Event.self) {
                    kept.append(event)
                } else {
                    bad += 1
                    _ = try? list.decode(Skip.self)   // step past the unreadable element
                }
            }
        } else {
            bad += 1   // no list of events at all: nothing can be said about what is in effect
        }
        events = kept
        unreadableEvents = bad
    }

    /// Consumes one JSON value of any shape.
    private struct Skip: Decodable {
        init(from decoder: any Decoder) throws {}
    }

    init(source: String, credit: String, licenceURL: String?, siteName: String?, pageURL: String?,
         checkedAt: Date?, staleAfterMinutes: Int, events: [Event], fileStale: Bool = false,
         checkVerified: Bool = true, checkProblem: String? = nil, unreadableEvents: Int = 0) {
        self.source = source
        self.credit = credit
        self.licenceURL = licenceURL
        self.siteName = siteName
        self.pageURL = pageURL
        self.checkedAt = checkedAt
        self.staleAfterMinutes = staleAfterMinutes
        self.events = events
        self.fileStale = fileStale
        self.checkVerified = checkVerified
        self.checkProblem = checkProblem
        self.unreadableEvents = unreadableEvents
    }

    func encode(to encoder: any Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(source, forKey: .source)
        try c.encode(credit, forKey: .credit)
        try c.encodeIfPresent(licenceURL, forKey: .licenceURL)
        try c.encodeIfPresent(siteName, forKey: .siteName)
        try c.encodeIfPresent(pageURL, forKey: .pageURL)
        try c.encodeIfPresent(checkedAt, forKey: .checkedAt)
        try c.encode(staleAfterMinutes, forKey: .staleAfterMinutes)
        try c.encode(events, forKey: .events)
        try c.encode(fileStale, forKey: .stale)
        try c.encode(checkVerified, forKey: .checkVerified)
        try c.encodeIfPresent(checkProblem, forKey: .checkProblem)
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

    /// Title of the warning shown when the last check is old, missing, incomplete or not verified.
    static func notChecked(_ alerts: EcccAlerts, now: Date, timeZone: TimeZone) -> String {
        if alerts.checkedAt != nil, !alerts.isStale(now: now), !alerts.isComplete { return checkIncomplete }
        guard let at = alerts.checkedAt else {
            return String(localized: "Alerts not checked yet",
                          comment: "Weather tab: Environment Canada's alerts have never been read for this place")
        }
        return String(localized: "Alerts not checked since \(time(at, now: now, timeZone: timeZone))",
                      comment: "Weather tab: the last check of Environment Canada's alerts is old. Value: local time")
    }

    static let checkIncomplete = String(localized: "Alerts check incomplete",
                                        comment: "Weather tab: the last check of Environment Canada's alerts could not be fully read or confirmed")

    /// Widgets with less room (owner, 3 Dec 2026): `notChecked` without the time. "Alerts check incomplete" when
    /// the last check is recent, "Alerts not checked" when it is old or missing.
    static func notCheckedCompact(_ alerts: EcccAlerts, now: Date) -> String {
        alerts.checkedAt != nil && !alerts.isStale(now: now)
            ? checkIncomplete
            : String(localized: "Alerts not checked",
                     comment: "Widget: Environment Canada's alerts were not checked recently (no room for the time)")
    }

    /// Lock Screen widgets, after the warning: "Check incomplete" when the last check is recent, "Not checked" when
    /// it is old or missing.
    static func notCheckedShort(_ alerts: EcccAlerts, now: Date) -> String {
        alerts.checkedAt != nil && !alerts.isStale(now: now)
            ? String(localized: "Check incomplete",
                     comment: "Lock Screen widget: the last check of Environment Canada's alerts could not be fully read or confirmed")
            : String(localized: "Not checked",
                     comment: "Lock Screen widget: Environment Canada's alerts were not checked recently")
    }

    /// ECCC's reporting area for the place: "Checked: Terrace" after a good check, "Area: Terrace" otherwise.
    /// Lakelse Lake uses Terrace's city page and MK Bay Marina Kitimat's, so the area is always named.
    /// `plain`: always "Area: Terrace" (the details sheet, where the check time is already on the line).
    static func area(_ alerts: EcccAlerts, now: Date, plain: Bool = false) -> String? {
        guard let name = alerts.siteName?.trimmingCharacters(in: .whitespaces), !name.isEmpty else { return nil }
        return alerts.isCheckGood(now: now) && !plain
            ? String(localized: "Checked: \(name)",
                     comment: "Alerts: the Environment Canada reporting area whose city page was checked. Value: area name ('Terrace')")
            : String(localized: "Area: \(name)",
                     comment: "Alerts not fully checked: the Environment Canada reporting area for the place. Value: area name ('Terrace')")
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

    /// VoiceOver: "Environment Canada alert: YELLOW ADVISORY - FOG. Until 12:01 PM. Checked: Terrace."
    static func spoken(_ event: EcccAlerts.Event, area: String? = nil, now: Date, timeZone: TimeZone) -> String {
        let until = event.expiresAt.map { " " + Self.until($0, now: now, timeZone: timeZone) + "." } ?? ""
        let text = String(localized: "Environment Canada alert: \(event.description ?? "").\(until)",
                          comment: "VoiceOver: an alert banner. Values: ECCC's description as sent, then ' Until 12:01 PM.' or nothing")
        return area.map { text + " " + $0 + "." } ?? text
    }
}

/// Links taken from a place file (`alerts.page_url`, an event's or a fog advisory's `url`) open only on Environment
/// Canada's site: https, host weather.gc.ca or one of its subdomains, no user, password or other port. Anything else
/// shows no link (to-do #63). Shared by the app, the widgets and later the Mac app.
nonisolated enum EcccLink {
    static let domain = "weather.gc.ca"

    static func page(_ text: String?) -> URL? {
        guard let text, !text.isEmpty, text.utf8.count <= 2048,
              let parts = URLComponents(string: text), let url = parts.url,
              parts.scheme?.lowercased() == "https", parts.user == nil, parts.password == nil,
              parts.port == nil || parts.port == 443,
              let host = parts.percentEncodedHost?.lowercased(), host == parts.host?.lowercased(),
              url.host()?.lowercased() == host, isOnDomain(host) else { return nil }
        return url
    }

    /// `weather.gc.ca` or `<label>.….weather.gc.ca`, every label letters, digits or hyphens.
    static func isOnDomain(_ host: String) -> Bool {
        guard host == domain || host.hasSuffix("." + domain) else { return false }
        return host.split(separator: ".", omittingEmptySubsequences: false).allSatisfy { label in
            !label.isEmpty && label.unicodeScalars.allSatisfy {
                ("a"..."z").contains($0) || ("0"..."9").contains($0) || $0 == "-"
            }
        }
    }
}
