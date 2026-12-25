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
    /// When ECCC sent the city page file the check vouches for. Nil: missing or unreadable (stale).
    let fileSentAt: Date?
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
        case fileSentAt = "file_sent_at"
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
        let text: String?
        let impact: String?
        let confidence: String?
        let area: String?
        /// Set for a US National Weather Service warning (`UsWarnings`), never in a place file.
        var us: UsWarnings.Detail? = nil
        var usID: String? = nil

        /// When the alert ends, for the card. A US message can run out before the weather does, so only a real end counts.
        var endsAt: Date? { us == nil ? expiresAt : us?.endsAt }

        var id: String { usID ?? "\(description ?? "")-\(issuedAt?.timeIntervalSince1970 ?? 0)-\(url ?? "")" }

        enum CodingKeys: String, CodingKey {
            case type, priority, colour, description, url, text, impact, confidence, area
            case issuedAt = "issued_at"
            case expiresAt = "expires_at"
        }

        var level: AlertLevel { AlertLevel(colour) }

        /// True when both `description` and `type` contain non-whitespace text.
        var hasReadableText: Bool {
            !EcccAlerts.isBlank(description) && !EcccAlerts.isBlank(type)
        }

        /// True when `type` is "ended" (ignoring case and surrounding whitespace).
        var isEnded: Bool {
            type?.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() == "ended"
        }

        init(type: String?, priority: String?, colour: String?, description: String?,
             issuedAt: Date?, expiresAt: Date?, url: String?,
             text: String? = nil, impact: String? = nil, confidence: String? = nil, area: String? = nil) {
            self.type = type
            self.priority = priority
            self.colour = colour
            self.description = description
            self.issuedAt = issuedAt
            self.expiresAt = expiresAt
            self.url = url
            self.text = text
            self.impact = impact
            self.confidence = confidence
            self.area = area
        }

        init(from decoder: any Decoder) throws {
            self = try EcccAlerts.DecodedEvent(from: decoder).event
        }

        func encode(to encoder: any Encoder) throws {
            var c = encoder.container(keyedBy: CodingKeys.self)
            try c.encodeIfPresent(type, forKey: .type)
            try c.encodeIfPresent(priority, forKey: .priority)
            try c.encodeIfPresent(colour, forKey: .colour)
            try c.encodeIfPresent(description, forKey: .description)
            try c.encodeIfPresent(issuedAt, forKey: .issuedAt)
            try c.encodeIfPresent(expiresAt, forKey: .expiresAt)
            try c.encodeIfPresent(url, forKey: .url)
            try c.encodeIfPresent(text, forKey: .text)
            try c.encodeIfPresent(impact, forKey: .impact)
            try c.encodeIfPresent(confidence, forKey: .confidence)
            try c.encodeIfPresent(area, forKey: .area)
        }
    }

    fileprivate static func isBlank(_ text: String?) -> Bool {
        text?.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ?? true
    }

    /// From the US National Weather Service, not ECCC.
    var isUS: Bool { source == UsWarnings.source }

    /// Events in effect on the device's clock: a non-blank description, not ended, not expired.
    func active(now: Date) -> [Event] {
        events.filter { e in
            guard !Self.isBlank(e.description), !e.isEnded else { return false }
            return e.expiresAt.map { $0 > now } ?? true
        }
    }

    /// Clock-based staleness on the device's clock: non-positive threshold, missing `checkedAt` or `fileSentAt`,
    /// older than their age limits, or more than `futureSkewSeconds` ahead of `now`.
    private func isClockStale(now: Date) -> Bool {
        guard staleAfterMinutes > 0, let checkedAt, let fileSentAt else { return true }
        let checkAge = now.timeIntervalSince(checkedAt)
        if checkAge > TimeInterval(staleAfterMinutes) * 60 || checkAge < -Self.futureSkewSeconds { return true }
        let fileAge = now.timeIntervalSince(fileSentAt)
        if fileAge > TimeInterval(Self.fileMaxAgeMinutes) * 60 || fileAge < -Self.futureSkewSeconds { return true }
        return false
    }

    /// The last check or ECCC's file is missing, too old, too far ahead on the device's clock, `staleAfterMinutes`
    /// is not positive, or the backend published `stale: true`.
    func isStale(now: Date) -> Bool {
        fileStale || isClockStale(now: now)
    }

    /// True when the check and ECCC's file are recent on the device's clock (ignoring `fileStale` and completeness
    /// flags), so UI copy distinguishes "check incomplete" from "not checked since".
    func hasRecentClockCheck(now: Date) -> Bool {
        checkedAt != nil && !isClockStale(now: now)
    }

    /// Everything about the check could be read, every event has non-blank text, and the backend vouched for it.
    var isComplete: Bool {
        unreadableEvents == 0
            && checkVerified
            && !fileStale
            && checkProblem == nil
            && events.allSatisfy(\.hasReadableText)
    }

    /// Complete and recent on the device's clock: the only state in which "nothing in effect" may be said.
    func isCheckGood(now: Date) -> Bool { isComplete && !isStale(now: now) }

    /// Fallback when a file has no threshold: the backend's own (citypage.ALERTS_STALE_AFTER_MIN).
    static let defaultStaleAfterMinutes = 90
    /// ECCC sends a city page at least hourly; older counts as stale (citypage.ALERTS_FILE_MAX_AGE_MIN).
    static let fileMaxAgeMinutes = 120
    /// Small clock-skew and retry slack for check, file and alert times (citypage.FUTURE_SKEW_S).
    static let futureSkewSeconds: TimeInterval = 300
    static let eccc = "Environment and Climate Change Canada"
    static let ecccCredit = "Data Source: Environment and Climate Change Canada"

    /// A block that is there but cannot be read at all: shown as "not checked", never as nothing.
    static let unreadable = EcccAlerts(source: eccc, credit: ecccCredit, licenceURL: nil, siteName: nil, pageURL: nil,
                                       checkedAt: nil, fileSentAt: nil, staleAfterMinutes: defaultStaleAfterMinutes,
                                       events: [], fileStale: true, checkVerified: false, checkProblem: "unreadable",
                                       unreadableEvents: 1)

    /// Reads what it can and never throws: a field that cannot be read makes the check incomplete instead of
    /// dropping the block, and events are read field by field so one bad field never drops a valid warning.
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
        let fileSent = read(Date.self, .fileSentAt)
        fileSentAt = fileSent.value
        let staleAfter = read(Int.self, .staleAfterMinutes)
        staleAfterMinutes = staleAfter.value ?? Self.defaultStaleAfterMinutes
        let stale = read(Bool.self, .stale)
        fileStale = stale.value ?? true
        let verified = read(Bool.self, .checkVerified)
        checkVerified = verified.value ?? false
        let problem = read(String.self, .checkProblem)
        checkProblem = problem.value

        var kept: [Event] = []
        var bad = (checked.ok && fileSent.ok && staleAfter.ok && stale.ok && verified.ok && problem.ok) ? 0 : 1
        if var list = try? c.nestedUnkeyedContainer(forKey: .events) {
            while !list.isAtEnd {
                if let decoded = try? list.decode(DecodedEvent.self) {
                    kept.append(decoded.event)
                    if decoded.malformed { bad += 1 }
                } else {
                    bad += 1
                    if (try? list.decodeNil()) != true {
                        _ = try? list.decode(Skip.self)   // step past the unreadable element
                    }
                }
            }
        } else {
            bad += 1   // no list of events at all: nothing can be said about what is in effect
        }
        events = kept
        unreadableEvents = bad
    }

    /// Reads an event object field by field so one malformed field keeps the warning and marks the check incomplete.
    fileprivate nonisolated struct DecodedEvent: Decodable {
        let event: Event
        let malformed: Bool

        init(from decoder: any Decoder) throws {
            let c = try decoder.container(keyedBy: Event.CodingKeys.self)
            func read<T: Decodable>(_ type: T.Type, _ key: Event.CodingKeys) -> (value: T?, ok: Bool) {
                guard c.contains(key) else { return (nil, true) }
                if (try? c.decodeNil(forKey: key)) == true { return (nil, true) }
                guard let value = try? c.decode(type, forKey: key) else { return (nil, false) }
                return (value, true)
            }
            let type = read(String.self, .type)
            let priority = read(String.self, .priority)
            let colour = read(String.self, .colour)
            let description = read(String.self, .description)
            let issuedAt = read(Date.self, .issuedAt)
            let expiresAt = read(Date.self, .expiresAt)
            let url = read(String.self, .url)
            let text = read(String.self, .text)
            let impact = read(String.self, .impact)
            let confidence = read(String.self, .confidence)
            let area = read(String.self, .area)
            event = Event(type: type.value, priority: priority.value, colour: colour.value,
                          description: description.value, issuedAt: issuedAt.value,
                          expiresAt: expiresAt.value, url: url.value, text: text.value,
                          impact: impact.value, confidence: confidence.value, area: area.value)
            let allFieldsOK = type.ok && priority.ok && colour.ok && description.ok
                && issuedAt.ok && expiresAt.ok && url.ok && text.ok && impact.ok && confidence.ok && area.ok
            malformed = !allFieldsOK || !event.hasReadableText
        }
    }

    /// Consumes one JSON value of any shape.
    private nonisolated struct Skip: Decodable {
        init(from decoder: any Decoder) throws {}
    }

    init(source: String, credit: String, licenceURL: String?, siteName: String?, pageURL: String?,
         checkedAt: Date?, staleAfterMinutes: Int, events: [Event], fileStale: Bool = false,
         checkVerified: Bool = true, checkProblem: String? = nil, unreadableEvents: Int = 0) {
        self.init(source: source, credit: credit, licenceURL: licenceURL, siteName: siteName, pageURL: pageURL,
                  checkedAt: checkedAt, fileSentAt: checkedAt, staleAfterMinutes: staleAfterMinutes, events: events,
                  fileStale: fileStale, checkVerified: checkVerified, checkProblem: checkProblem,
                  unreadableEvents: unreadableEvents)
    }

    init(source: String, credit: String, licenceURL: String?, siteName: String?, pageURL: String?,
         checkedAt: Date?, fileSentAt: Date?, staleAfterMinutes: Int, events: [Event], fileStale: Bool = false,
         checkVerified: Bool = true, checkProblem: String? = nil, unreadableEvents: Int = 0) {
        self.source = source
        self.credit = credit
        self.licenceURL = licenceURL
        self.siteName = siteName
        self.pageURL = pageURL
        self.checkedAt = checkedAt
        self.fileSentAt = fileSentAt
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
        try c.encodeIfPresent(fileSentAt, forKey: .fileSentAt)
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
        switch colour?.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() {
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

    /// The level's colour on the navy card: red and "other" are lighter than their fills so the icon stays visible.
    var accent: RGB {
        switch self {
        case .yellow, .orange: fill
        case .red: RGB(0xFF6259)
        case .other: RGB(0xC9D6EA)
        }
    }

    var text: RGB {
        switch self {
        case .yellow, .orange: RGB(0x1A1A1A)
        case .red, .other: RGB(0xFFFFFF)
        }
    }

    /// The tinted card on Weather (owner's pick, 24 Dec 2026): navy with 30% of the level's colour, behind white words.
    /// Same colours as `.alert-banner.is-tinted` on the website.
    var tint: RGB { RGB(0x081430).mixed(with: accent, 0.3) }
    static let tintOpacity = 0.92

    /// The round chip behind the warning triangle, and the triangle on it.
    var chip: RGB {
        switch self {
        case .yellow, .orange, .other: accent
        case .red: RGB(0xE0443B)
        }
    }

    var chipInk: RGB {
        switch self {
        case .yellow, .orange: RGB(0x1A1A1A)
        case .red: RGB(0xFFFFFF)
        case .other: RGB(0x1A2A48)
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
        if alerts.isUS, !alerts.isCheckGood(now: now) { return usNotChecked(alerts, now: now, timeZone: timeZone) }
        guard let at = alerts.checkedAt else {
            return String(localized: "Environment Canada alerts not checked yet",
                          comment: "Weather tab: the backend has never read Environment Canada's alerts for the place")
        }
        return String(localized: "Alerts checked \(time(at, now: now, timeZone: timeZone))",
                      comment: "When Environment Canada's alerts were last checked. Value: local time ('10:56 AM' or 'Mon 10:56 AM')")
    }

    /// Title of the warning shown when the last check is old, missing, incomplete or not verified.
    static func notChecked(_ alerts: EcccAlerts, now: Date, timeZone: TimeZone) -> String {
        if alerts.isUS { return usNotChecked(alerts, now: now, timeZone: timeZone) }
        if alerts.hasRecentClockCheck(now: now), !alerts.isComplete { return checkIncomplete }
        guard let at = alerts.checkedAt else {
            return String(localized: "Alerts not checked yet",
                          comment: "Weather tab: Environment Canada's alerts have never been read for this place")
        }
        let checkAge = now.timeIntervalSince(at)
        if alerts.staleAfterMinutes <= 0 || checkAge < -EcccAlerts.futureSkewSeconds {
            return checkIncomplete
        }
        if checkAge <= TimeInterval(alerts.staleAfterMinutes) * 60 {
            if let sent = alerts.fileSentAt, now.timeIntervalSince(sent) > TimeInterval(EcccAlerts.fileMaxAgeMinutes) * 60 {
                return String(localized: "Alerts not checked since \(time(sent, now: now, timeZone: timeZone))",
                              comment: "Weather tab: the last check of Environment Canada's alerts is old. Value: local time")
            }
            return checkIncomplete
        }
        return String(localized: "Alerts not checked since \(time(at, now: now, timeZone: timeZone))",
                      comment: "Weather tab: the last check of Environment Canada's alerts is old. Value: local time")
    }

    private static func usNotChecked(_ alerts: EcccAlerts, now: Date, timeZone: TimeZone) -> String {
        if alerts.checkProblem == UsWarnings.pendingProblem {
            return String(localized: "Checking US warnings", comment: "Weather tab: waiting for the US National Weather Service's first answer")
        }
        if alerts.checkProblem == nil, alerts.unreadableEvents > 0 {
            return String(localized: "Some US warnings could not be read", comment: "Weather tab: part of the US National Weather Service's answer was damaged")
        }
        guard let at = alerts.checkedAt else {
            return String(localized: "Could not check US warnings", comment: "Weather tab: the US National Weather Service did not answer")
        }
        return String(localized: "Could not check US warnings since \(time(at, now: now, timeZone: timeZone))",
                      comment: "Weather tab: the last good check of US warnings is old, or a later one failed. Value: local time")
    }

    /// A place with no warnings service in the app. Never worded as "no warnings".
    static let notCovered = String(localized: "Warnings are not covered here yet",
                                   comment: "Weather tab: the app has no warnings for this place")
    static let notCoveredInfo = [
        String(localized: "Cedar Sky shows warnings for its own list of places in Canada, and for places in the United States.",
               comment: "Behind the i button next to 'Warnings are not covered here yet'"),
        String(localized: "For this place, check the official weather service. In Canada, that is weather.gc.ca.",
               comment: "Behind the i button next to 'Warnings are not covered here yet'"),
    ]

    /// "NWS Buffalo NY, issued 4:32 AM": the office and issue time on a US warning's card. Nil for ECCC.
    static func usSource(_ event: EcccAlerts.Event, now: Date, timeZone: TimeZone) -> String? {
        guard let us = event.us else { return nil }
        let office = us.office ?? UsWarnings.source
        guard let issued = event.issuedAt else { return office }
        return String(localized: "\(office), issued \(time(issued, now: now, timeZone: timeZone))",
                      comment: "US warning card. Values: the issuing office as sent ('NWS Buffalo NY'), then local time")
    }

    static func independence(_ alerts: EcccAlerts) -> String {
        alerts.isUS
            ? String(localized: "Shown exactly as the US National Weather Service sent it. Cedar Sky is an independent app, not the National Weather Service. The card's colour follows the severity the service gives.",
                     comment: "US warning details: repeated as sent; no official status or endorsement")
            : independence
    }

    static func mayBeInEffect(_ alerts: EcccAlerts) -> String {
        alerts.isUS
            ? String(localized: "Warnings may be in effect. Check weather.gov.",
                     comment: "Weather tab: under 'Could not check US warnings'; plain safety advice")
            : mayBeInEffect
    }

    static let checkIncomplete = String(localized: "Alerts check incomplete",
                                        comment: "Weather tab: the last check of Environment Canada's alerts could not be fully read or confirmed")

    /// Widgets with less room (owner, 3 Dec 2026): `notChecked` without the time. "Alerts check incomplete" when
    /// the last check is recent, "Alerts not checked" when it is old or missing.
    static func notCheckedCompact(_ alerts: EcccAlerts, now: Date) -> String {
        alerts.hasRecentClockCheck(now: now)
            ? checkIncomplete
            : String(localized: "Alerts not checked",
                     comment: "Widget: Environment Canada's alerts were not checked recently (no room for the time)")
    }

    /// Lock Screen widgets, after the warning: "Check incomplete" when the last check is recent, "Not checked" when
    /// it is old or missing.
    static func notCheckedShort(_ alerts: EcccAlerts, now: Date) -> String {
        alerts.hasRecentClockCheck(now: now)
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

    static let independence = String(localized: "Shown exactly as Environment Canada sent it. Cedar Sky is an independent app, not Environment Canada.",
                                      comment: "Alert details: the alert is repeated as sent; no official status or endorsement")

    static let fullText = String(localized: "Environment Canada's city page gives this headline. The full alert is on its page.",
                                 comment: "Alert details: why the full text is one tap away")

    /// VoiceOver: "Environment Canada alert: YELLOW ADVISORY - FOG. Until 12:01 PM. Checked: Terrace."
    static func spoken(_ event: EcccAlerts.Event, area: String? = nil, now: Date, timeZone: TimeZone) -> String {
        let until = event.endsAt.map { " " + Self.until($0, now: now, timeZone: timeZone) + "." } ?? ""
        if event.us != nil {
            let from = usSource(event, now: now, timeZone: timeZone) ?? UsWarnings.source
            return String(localized: "US National Weather Service warning: \(event.description ?? ""). \(from).\(until)",
                          comment: "VoiceOver: a US warning card. Values: its name as sent, 'NWS Buffalo NY, issued 4:32 AM', then ' Until 7:00 AM.' or nothing")
        }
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
