import Foundation

/// US National Weather Service warnings for a place in the United States, read by this device.
///
/// Service: weather.gov documentation, "API Web Service" and "Alerts Web Service" (checked 25 Dec 2026): open data,
/// no key, a User-Agent naming the app, at most one request every 30 seconds
/// (https://www.weather.gov/documentation/services-web-api, https://www.weather.gov/documentation/services-web-alerts).
/// The result is an `EcccAlerts`, so the Canadian cards' safety rules apply unchanged: an old, failed or partly read
/// check always says so. Mirrors `web/js/us-warnings.js`; `tests/fixtures/nws/` keeps them equal.
nonisolated enum UsWarnings {
    static let source = "US National Weather Service"
    static let site = URL(string: "https://www.weather.gov/")!
    static let staleAfterMinutes = 30
    /// While a place stays on screen: ask again after 10 minutes, or a minute after a failed check.
    static let recheck: TimeInterval = 600
    static let retry: TimeInterval = 60

    static let pendingProblem = "pending"
    static let failedProblem = "failed"

    /// Before the first answer.
    static let pending = alerts(checkedAt: nil, listUpdatedAt: nil, events: [], problem: pendingProblem, unreadable: 0)

    /// What a US warning has beyond ECCC's fields. The words are exactly as sent.
    nonisolated struct Detail: Equatable, Sendable {
        let headline: String?
        let instruction: String?
        let office: String?
        let severity: String?
        /// When the weather ends. Nil: the service gave no end.
        let endsAt: Date?
    }

    /// Keeps what was read before, and says that it could not be checked again.
    static func failed(keeping old: EcccAlerts?) -> EcccAlerts {
        alerts(checkedAt: old?.checkedAt, listUpdatedAt: old?.fileSentAt, events: old?.events ?? [],
               problem: failedProblem, unreadable: old?.unreadableEvents ?? 0)
    }

    private static func alerts(checkedAt: Date?, listUpdatedAt: Date?, events: [EcccAlerts.Event],
                               problem: String?, unreadable: Int) -> EcccAlerts {
        EcccAlerts(source: source, credit: "Source: \(source)", licenceURL: nil, siteName: nil, pageURL: nil,
                   checkedAt: checkedAt, fileSentAt: listUpdatedAt, staleAfterMinutes: staleAfterMinutes,
                   events: events, checkProblem: problem, unreadableEvents: unreadable)
    }

    // MARK: Request

    static func url(latitude: Double, longitude: Double) -> URL {
        let point = [latitude, longitude].map { value -> String in
            let rounded: Double = (value * 10_000).rounded() / 10_000
            return "\(rounded)"
        }
        return URL(string: "https://api.weather.gov/alerts/active?point=\(point.joined(separator: ","))&status=actual")!
    }

    /// One request, with nothing kept on disk.
    static func fetch(latitude: Double, longitude: Double) async throws -> Data {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.httpShouldSetCookies = false
        configuration.urlCredentialStorage = nil
        configuration.urlCache = nil
        configuration.timeoutIntervalForRequest = 25
        let session = URLSession(configuration: configuration)
        defer { session.finishTasksAndInvalidate() }
        var request = URLRequest(url: url(latitude: latitude, longitude: longitude))
        request.setValue(PointNow.userAgent, forHTTPHeaderField: "User-Agent")
        request.setValue("application/geo+json", forHTTPHeaderField: "Accept")
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }
        guard http.statusCode == 200 else { throw LoadProblem.httpStatus(http.statusCode) }
        return data
    }

    // MARK: Reading

    /// Throws when there is no list of warnings in the reply: nothing can then be said about what is in effect.
    static func read(_ data: Data, checkedAt: Date) throws -> EcccAlerts {
        let reply = try JSONDecoder().decode(Reply.self, from: data)
        var events: [EcccAlerts.Event] = []
        var unreadable = 0
        for feature in reply.features {
            guard let sent = feature.properties else { unreadable += 1; continue }
            // Tests, exercises and cancellations are not warnings.
            if (sent.status ?? "Actual") != "Actual" || sent.messageType == "Cancel" { continue }
            if !sent.isReadable { unreadable += 1 }
            events.append(sent.event)
        }
        let order: [AlertLevel] = [.red, .orange, .yellow, .other]
        let sorted = events.enumerated().sorted { a, b in
            let ra: Int = order.firstIndex(of: a.element.level) ?? 3
            let rb: Int = order.firstIndex(of: b.element.level) ?? 3
            return ra != rb ? ra < rb : a.offset < b.offset
        }
        return alerts(checkedAt: checkedAt, listUpdatedAt: date(reply.updated), events: sorted.map(\.element),
                      problem: nil, unreadable: unreadable)
    }

    private static func date(_ text: String?) -> Date? {
        guard let text else { return nil }
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        return formatter.date(from: text)
    }

    /// Our tint for the service's own severity (Common Alerting Protocol). Minor and Unknown have no colour.
    static func colour(severity: String?) -> String? {
        switch severity {
        case "Extreme": "red"
        case "Severe": "orange"
        case "Moderate": "yellow"
        default: nil
        }
    }

    private nonisolated struct Reply: Decodable {
        let features: [Feature]
        let updated: String?

        enum CodingKeys: String, CodingKey { case features, updated }

        init(from decoder: any Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            features = try c.decode([Feature].self, forKey: .features)
            updated = try? c.decode(String.self, forKey: .updated)
        }
    }

    /// Never throws, so one damaged warning cannot hide the others.
    private nonisolated struct Feature: Decodable {
        let properties: Sent?

        enum CodingKeys: String, CodingKey { case properties }

        init(from decoder: any Decoder) throws {
            let c = try? decoder.container(keyedBy: CodingKeys.self)
            properties = try? c?.decode(Sent.self, forKey: .properties)
        }
    }

    private nonisolated struct Sent: Decodable {
        let status: String?
        let messageType: String?
        let isReadable: Bool
        let event: EcccAlerts.Event

        enum CodingKeys: String, CodingKey {
            case id, status, messageType, event, headline, description, instruction, senderName, areaDesc, severity
            case sent, expires, ends
        }

        init(from decoder: any Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            func text(_ key: CodingKeys) -> String? {
                guard let value = try? c.decode(String.self, forKey: key),
                      !value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
                return value
            }
            status = text(.status)
            messageType = text(.messageType)
            let name = text(.event)
            let issued = UsWarnings.date(text(.sent))
            let ends = UsWarnings.date(text(.ends))
            let messageEnd = UsWarnings.date(text(.expires))
            let hasEnds = c.contains(.ends) && (try? c.decodeNil(forKey: .ends)) != true
            isReadable = name != nil && issued != nil && messageEnd != nil && (ends != nil || !hasEnds)
            // `expires` is when the message runs out, not the weather, so a warning stays until both have passed.
            let last: Date? = messageEnd.map { end in ends.map { max($0, end) } ?? end }
            let severity = text(.severity)
            var read = EcccAlerts.Event(type: messageType ?? "Alert", priority: nil,
                                        colour: UsWarnings.colour(severity: severity), description: name,
                                        issuedAt: issued, expiresAt: last, url: nil,
                                        text: text(.description), area: text(.areaDesc))
            read.us = Detail(headline: text(.headline), instruction: text(.instruction), office: text(.senderName),
                             severity: severity, endsAt: ends)
            read.usID = text(.id)
            event = read
        }
    }
}
