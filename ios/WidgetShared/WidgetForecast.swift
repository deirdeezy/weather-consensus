import Foundation
import WidgetKit

nonisolated enum ForecastLayout: String, CaseIterable {
    case small, medium, large, portrait
    #if os(macOS)
    case extraLarge
    #else
    case inline, circular, rectangular
    #endif

    var family: WidgetFamily {
        switch self {
        case .small: .systemSmall
        case .medium: .systemMedium
        case .large: .systemLarge
        case .portrait: .systemExtraLargePortrait
        #if os(macOS)
        case .extraLarge: .systemExtraLarge
        #else
        case .inline: .accessoryInline
        case .circular: .accessoryCircular
        case .rectangular: .accessoryRectangular
        #endif
        }
    }

    var accessory: Bool {
        #if os(macOS)
        false
        #else
        self == .inline || self == .circular || self == .rectangular
        #endif
    }
    /// Inline and Circular: no room for a check note unless a warning is shown. Mac has neither family.
    var noRoomForCheckNote: Bool {
        #if os(macOS)
        false
        #else
        self == .inline || self == .circular
        #endif
    }
    var days: Int {
        switch self {
        case .medium: 4
        case .large: 7
        case .portrait: 14
        #if os(macOS)
        case .extraLarge: 14
        #endif
        default: 0
        }
    }
    var hours: Int { days == 14 ? 24 : self == .large ? 12 : 0 }
    var linkedCredit: Bool { days > 0 }
}

/// A widget URL identifies a published place. Legacy URLs carrying `?alert=` still open the place without opening a sheet.
nonisolated struct WidgetRoute: Equatable {
    let placeID: String

    var url: URL? {
        var parts = URLComponents()
        parts.scheme = "weatherconsensus"
        parts.host = "forecast"
        parts.path = "/" + placeID
        return parts.url
    }

    init(placeID: String) { self.placeID = placeID }

    /// Any app can open `weatherconsensus://`, so everything is checked (to-do #63): exactly
    /// `weatherconsensus://forecast/<place id>` with at most one legacy `alert` value (ignored), no user, password,
    /// port or fragment.
    init?(_ url: URL) {
        guard url.absoluteString.utf8.count <= 4096,
              let parts = URLComponents(url: url, resolvingAgainstBaseURL: false),
              parts.scheme?.lowercased() == "weatherconsensus", parts.host?.lowercased() == "forecast",
              parts.user == nil, parts.password == nil, parts.port == nil, parts.fragment == nil,
              parts.path.hasPrefix("/") else { return nil }
        let id = String(parts.path.dropFirst())
        guard id.utf8.count <= Self.maxPlaceID, ForecastStore.isValidPlaceID(id) else { return nil }
        let items = parts.queryItems ?? []
        guard items.count <= 1, items.allSatisfy({ $0.name == "alert" }) else { return nil }
        let event = items.first?.value
        if let event {
            guard !event.isEmpty, event.utf8.count <= Self.maxEventID,
                  !event.unicodeScalars.contains(where: { CharacterSet.controlCharacters.contains($0) }) else { return nil }
        }
        guard items.isEmpty || event != nil else { return nil }
        self.init(placeID: id)
    }

    static let maxPlaceID = 64
    static let maxEventID = 1024
}

nonisolated struct WidgetDay: Identifiable {
    let day: PlaceForecast.Day
    let certainty: Int?
    var issueValuesBeta = false
    var id: LocalDate { day.date }
}

/// Words for an ECCC alerts check that is not complete, recent and verified, as in the app (owner, 3 Dec 2026).
/// Longest first: a Home Screen size shows the first that fits; the Lock Screen sizes show `short`.
nonisolated struct WidgetCheckNote: Equatable {
    /// The app's title: "Alerts check incomplete", "Alerts not checked since 10:56 AM", "Alerts not checked yet".
    let full: String
    /// "Alerts check incomplete" or "Alerts not checked".
    let compact: String
    /// "Check incomplete" or "Not checked".
    let short: String
    var all: [String] { [full, compact, short] }
}

/// Alerts: only an event still in effect can appear, and `checkNote` marks a check that is not complete, recent and
/// verified. No all-clear string exists in this presentation model.
nonisolated struct WidgetForecast: TimelineEntry {
    let date: Date
    let layout: ForecastLayout
    let name: String
    let units: UnitChoice
    let zone: TimeZone
    let sky: SkyStyle
    let night: Bool
    let freshness: Freshness?
    let alert: EcccAlerts.Event?
    /// Active events in effect on the device's clock, most serious warning first.
    let alerts: [EcccAlerts.Event]
    let checkNote: WidgetCheckNote?
    let route: WidgetRoute?
    let current: Double?
    let high: Double?
    let low: Double?
    let extremaSoFar: Bool
    let currentBeta: Bool
    let condition: WeatherCondition?
    let wetCall: String?
    let days: [WidgetDay]
    let hours: [ForecastHour]
    /// Hours (by start time) that fall at night at the place, so an hour's icon shows the moon, not the sun.
    let nightHours: Set<Date>
    let todayCertainty: Int?
    let weights: [PlaceForecast.Weight]
    let modelCount: Int?
    var hourlyBeta: Bool { !hours.isEmpty }
    var skyAndPhaseBeta: Bool { days.contains { $0.day.condition != nil } }
    /// No truth station: every forecast value is a plain model average, marked Beta (to-do #58; Mac since #62).
    let modelAverageBeta: Bool
    let isPoint: Bool

    init(layout: ForecastLayout, forecast f: PlaceForecast?, place: WidgetPlace, preferences: WidgetPreferences,
         date: Date) {
        self.layout = layout
        self.date = date
        units = preferences.units
        name = f?.place.name ?? place.name
        isPoint = place.id == nil
        let placeZone = f?.place.timeZone ?? .gmt
        zone = placeZone
        freshness = f.map { Freshness(forecast: $0, now: date) }
        let time = f.map { SkyTime.at(date, place: $0.place) } ?? .day
        night = time == .night
        sky = SkyStyle.current(for: f, now: date, living: preferences.livingSky)
        modelCount = f?.modelIDs.count
        let activeWarnings = f?.alerts.map { Self.warnings($0, at: date) } ?? []
        alerts = activeWarnings
        let warning = activeWarnings.first
        alert = warning
        checkNote = f?.alerts.flatMap { Self.checkNote($0, layout: layout, warning: warning, at: date, zone: placeZone) }
        route = place.id.map(WidgetRoute.init(placeID:))

        let todayDate = LocalDate.of(date, in: placeZone)
        let today = f?.localToday(at: date)
        let dated = f?.days.first { $0.date == todayDate }
        let obs = f?.now.flatMap { (0...ObservationAge.dimAfter).contains(date.timeIntervalSince($0.observedAt)) ? $0 : nil }
        let measured = obs.flatMap { $0.isBlended ? $0.stationValues?.temp : $0.temp }
        let hour = f?.hourly?.entries.first { $0.time <= date && date < $0.time.addingTimeInterval(3600) }
        let usableBlend = obs.flatMap { date.timeIntervalSince($0.cardAsOf) <= ObservationAge.dimAfter ? $0.temp : nil }
        current = layout.accessory ? measured : usableBlend ?? measured ?? hour?.temp
        let observedDay = obs.flatMap { o in
            o.soFarSince.map { LocalDate.of($0.addingTimeInterval(-6 * 3600), in: .gmt) == todayDate } == true ? o : nil
        }
        let verifiedToday = today?.verified == true
        // The existing daily blend is verified at station places. No-station files explicitly hide Certainty.
        let station = f?.place.hasStation ?? false
        modelAverageBeta = f != nil && !station
        if layout.accessory && !verifiedToday {
            if station, let dated {
                high = dated.high
                low = dated.low
                extremaSoFar = false
            } else {
                high = observedDay?.highSoFar ?? (today?.highFrom == "observed" ? today?.high : nil)
                low = observedDay?.lowSoFar ?? (today?.lowFrom == "observed" ? today?.low : nil)
                extremaSoFar = high != nil || low != nil
            }
        } else {
            high = today?.high ?? dated?.high
            low = today?.low ?? dated?.low
            extremaSoFar = false
        }
        let unverified = !layout.accessory && ((usableBlend != nil && obs?.isBlended == true)
            || (current != nil && usableBlend == nil && measured == nil)
            || (today != nil && !verifiedToday && (today?.high != nil || today?.low != nil)))
        // Lock Screen sizes show only measured values, so they need no mark.
        currentBeta = unverified || (!layout.accessory && modelAverageBeta && (current != nil || high != nil || low != nil))
        condition = layout.accessory || alert != nil || checkNote != nil ? nil : obs?.condition?.condition ?? hour?.condition ?? today?.condition
        // A wet call is about total precipitation (rain or snow), never a claim about phase.
        #if os(macOS)
        wetCall = nil
        #else
        if layout == .rectangular, verifiedToday, let mm = today?.precipMM {
            wetCall = mm >= 1 ? "Wet" : "Dry"
        } else {
            wetCall = nil
        }
        #endif
        let future = f?.upcomingDays(at: date) ?? []
        let end = date.addingTimeInterval(Double(layout.hours) * 3600)
        let upcomingHours = layout.hours == 0 ? [] : (f?.hourly?.entries ?? []).filter {
            $0.hours == 1 && $0.time >= date && $0.time < end
        }.prefix(layout.hours).map { $0 }
        hours = upcomingHours
        nightHours = f.map { f in Set(upcomingHours.filter { Daylight.isNight($0.time.addingTimeInterval(1800), place: f.place) }.map(\.time)) } ?? []
        days = future.prefix(Self.dayCount(layout, nothingNow: current == nil && high == nil && low == nil,
                                           hours: upcomingHours.count)).map { day in
            WidgetDay(day: day, certainty: station ? day.certainty : nil,
                      issueValuesBeta: day.day == 0 && day.hasDailyValues && f?.today?.verified != true)
        }
        todayCertainty = layout == .medium && station ? dated?.certainty : nil
        // The blend bar, like Certainty, only where a truth station sets the weights (the app hides it there too).
        weights = layout.hours > 0 && station ? (dated ?? future.first)?.weights ?? [] : []
    }

    /// Days shown. A place with no right-now values (no station reading, today block or hourly data yet: to-do #75)
    /// never shows dashes: the small and Lock Screen widgets lead with the next day instead, and the large one, with
    /// no hours to show, fills the space with all 14 days.
    static func dayCount(_ layout: ForecastLayout, nothingNow: Bool, hours: Int) -> Int {
        guard nothingNow else { return layout.days }
        if layout == .small || layout.accessory { return 1 }
        if layout == .large && hours == 0 { return 14 }
        return layout.days
    }

    /// Right-now values to show: the temperature now or today's high or low.
    var hasNow: Bool { current != nil || high != nil || low != nil }

    /// The first upcoming day, shown in place of right-now values where there are none.
    var leadDay: WidgetDay? { hasNow ? nil : days.first }

    /// A complete, recent, verified check on the phone's clock with every event readable (to-do #56, #99). Only then do
    /// the widgets show an event without a note.
    static func isCheckGood(_ alerts: EcccAlerts, at date: Date) -> Bool {
        alerts.isCheckGood(now: date)
    }

    /// Words about a check that is not good, as in the app (owner, 3 Dec 2026). Nil after a good check, and on
    /// Inline and Circular with nothing in effect (no room). Never an all-clear.
    static func checkNote(_ alerts: EcccAlerts, layout: ForecastLayout, warning: EcccAlerts.Event?, at date: Date,
                          zone: TimeZone) -> WidgetCheckNote? {
        guard !isCheckGood(alerts, at: date),
              warning != nil || !layout.noRoomForCheckNote else { return nil }
        // A recent check that is not good for any reason is incomplete; an old or missing one is not checked.
        let recent = alerts.hasRecentClockCheck(now: date)
        return WidgetCheckNote(full: recent ? AlertText.checkIncomplete : AlertText.notChecked(alerts, now: date, timeZone: zone),
                               compact: AlertText.notCheckedCompact(alerts, now: date),
                               short: AlertText.notCheckedShort(alerts, now: date))
    }

    /// Active events in effect in the saved file on the device's clock, most serious warning first:
    /// red, orange, yellow, other warnings, then other active events.
    static func warnings(_ alerts: EcccAlerts, at date: Date) -> [EcccAlerts.Event] {
        // Up to 5 minutes of clock difference between ECCC and this device never hides an event (#99 R1.6).
        let cutoff = date.addingTimeInterval(EcccAlerts.futureSkewSeconds)
        let active = alerts.active(now: date).filter { ($0.issuedAt ?? .distantPast) <= cutoff }
        func level(_ event: EcccAlerts.Event) -> Int {
            switch event.level { case .red: 0; case .orange: 1; case .yellow: 2; case .other: 3 }
        }
        // Warnings first (red, orange, yellow, other), then other events in the same colour order.
        func rank(_ event: EcccAlerts.Event) -> Int {
            let isWarning = event.type?.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() == "warning"
            return (isWarning ? 0 : 4) + level(event)
        }
        return active.enumerated()
            .sorted { a, b in
                let ra = rank(a.element), rb = rank(b.element)
                return ra != rb ? ra < rb : a.offset < b.offset
            }
            .map(\.element)
    }

    /// The most serious event in effect in the saved file on the phone's clock, whatever the check: expired, ended
    /// and not yet issued (beyond clock skew) events never. Warnings rank ahead of other alerts; within each group,
    /// red ranks ahead of orange ahead of yellow. With a check that is not good, `checkNote` says so beside it.
    static func warning(_ alerts: EcccAlerts, at date: Date) -> EcccAlerts.Event? {
        warnings(alerts, at: date).first
    }

    func temp(_ c: Double?) -> String { ValueText.shortTemperature(c, in: units.temperature) }

    /// "Tomorrow 5° / 2°": the lead day's heading with its high and low, the way the daily panel writes them.
    func leadLine(_ d: WidgetDay) -> String {
        "\(ValueText.dayHeading(d.day.date, at: date, in: zone)) \(temp(d.day.high)) / \(temp(d.day.low))"
    }

    /// The Inline family's one line. WidgetKit accepts one text line, so age goes ahead of text it may truncate.
    var inlineText: String {
        let range = [low, high].compactMap { $0 }.map(temp).joined(separator: "–")
        let measured = extremaSoFar ? " obs." : ""
        let warning = alert?.description.map { text in checkNote.map { text + " · " + $0.short } ?? text }
        let details = warning ?? leadDay.map { "\(name) · \(leadLine($0))" }
            ?? ([nameAndNow, range.isEmpty ? nil : range + measured].compactMap { $0 }.joined(separator: " · "))
        return "\(age) · \(details)"
    }

    /// "Kitimat 6°", or the name alone when there is no reading now (today's high and low can still be known): never
    /// a dash in the temperature's place.
    var nameAndNow: String { current.map { "\(name) \(temp($0))" } ?? name }

    var age: String {
        guard let freshness else { return "Age unavailable" }
        let hours = freshness.hoursSinceUpdate
        let elapsed = hours == 0 ? "<1\u{00a0}h" : "\(hours)\u{00a0}h"
        if hours >= 24 && layout.accessory {
            let day = freshness.updatedAt.formatted(Date.FormatStyle(timeZone: zone).month(.abbreviated).day())
            return "Stale · " + day
        }
        if hours >= 24 {
            let stamp = freshness.updatedAt.formatted(Date.FormatStyle(timeZone: zone).month(.abbreviated).day().hour().minute())
            return "Stale · \(stamp)"
        }
        if layout.accessory { return freshness.isStale ? "Stale \(elapsed)" : "\(elapsed) ago" }
        return freshness.isStale ? "Stale · Updated \(elapsed) ago" : "Updated \(elapsed) ago"
    }
}

nonisolated enum WidgetSchedule {
    /// Cache-only transitions remain available when WidgetKit defers the next network reload.
    static func dates(_ forecast: PlaceForecast?, from now: Date) -> [Date] {
        guard let f = forecast else { return [now] }
        let updated = f.freshDataAt ?? f.issuedAt
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = f.place.timeZone
        var dates = Set([now, calendar.dateInterval(of: .day, for: now)!.end])
        for h in 1...24 { dates.insert(updated.addingTimeInterval(Double(h) * 3600)) }
        dates.insert(min(f.issuedAt, updated).addingTimeInterval(f.staleAfterHours * 3600 + 1))
        if let a = f.alerts {
            if let checked = a.checkedAt, a.staleAfterMinutes > 0 {
                dates.insert(checked.addingTimeInterval(Double(a.staleAfterMinutes) * 60 + 1))
            }
            if let sent = a.fileSentAt {
                dates.insert(sent.addingTimeInterval(Double(EcccAlerts.fileMaxAgeMinutes * 60) + 1))
            }
            for event in a.events {
                if let end = event.expiresAt { dates.insert(end) }
                if let start = event.issuedAt {
                    dates.insert(start)
                    dates.insert(start.addingTimeInterval(-EcccAlerts.futureSkewSeconds))
                }
            }
        }
        if let obs = f.now {
            for time in [obs.observedAt, obs.cardAsOf] { dates.insert(time.addingTimeInterval(ObservationAge.dimAfter + 1)) }
        }
        // Keep the daily rollover and current forecast hour correct while offline.
        let hourStart = floor(now.timeIntervalSince1970 / 3600) * 3600
        for h in 1...24 { dates.insert(Date(timeIntervalSince1970: hourStart + Double(h) * 3600)) }
        return dates.filter { $0 >= now && $0 <= now.addingTimeInterval(86400) }.sorted()
    }

    static func reload(after now: Date) -> Date {
        let hourStart = floor(now.timeIntervalSince1970 / 3600) * 3600
        let publish = Date(timeIntervalSince1970: hourStart + Double(RefreshPolicy.expectedMinute * 60))
        return publish > now ? publish : publish.addingTimeInterval(3600)
    }
}
