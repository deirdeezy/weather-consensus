#if os(iOS)
import Foundation

nonisolated enum RadarWMS {
    enum Layer: String {
        case rain = "RADAR_1KM_RRAI"
        case gaps = "RADAR_COVERAGE_RRAI.INV"

        var style: String {
            self == .rain ? "Radar-Rain_Dis-8colors" : "Radar-Coverage_Inv-CrosshatchFill"
        }
    }

    private static func url(_ operation: String, _ parameters: [(String, String)]) -> URL {
        let base = URL(string: "https://geo.weather.gc.ca/geomet")!
        return base.appending(queryItems: ([("SERVICE", "WMS"), ("VERSION", "1.3.0"), ("REQUEST", operation)] + parameters)
            .map { URLQueryItem(name: $0.0, value: $0.1) })
    }

    static let capabilities = url("GetCapabilities", [("LAYER", Layer.rain.rawValue)])

    static func tile(_ layer: Layer, x: Int, y: Int, z: Int, frame: Date) -> URL {
        let half = 20_037_508.342789244
        let span = 2 * half / exp2(Double(z))
        let bounds = [Double(x) * span - half, half - Double(y + 1) * span,
                      Double(x + 1) * span - half, half - Double(y) * span]
        return url("GetMap", [("LAYERS", layer.rawValue), ("STYLES", layer.style), ("CRS", "EPSG:3857"),
                              ("BBOX", bounds.map { String($0) }.joined(separator: ",")),
                              ("TIME", frame.ISO8601Format()), ("FORMAT", "image/png"),
                              ("TRANSPARENT", "TRUE"), ("WIDTH", "256"), ("HEIGHT", "256")])
    }

    static func stale(_ scan: Date, now: Date) -> Bool { now.timeIntervalSince(scan) > 1800 }

    static func frames(_ bytes: Data) throws -> [Date] {
        let reader = RadarTimeDimension()
        let parser = XMLParser(data: bytes)
        parser.shouldProcessNamespaces = true
        parser.delegate = reader
        guard parser.parse(), let dimension = reader.dimension else { throw URLError(.cannotParseResponse) }
        return try lastHour(dimension)
    }

    static func lastHour(_ text: String) throws -> [Date] {
        var dates = Set<Date>()
        for item in text.components(separatedBy: ",") {
            let parts = item.trimmingCharacters(in: .whitespacesAndNewlines).components(separatedBy: "/")
            let start = try Date(parts[0], strategy: .iso8601)
            if parts.count == 1 {
                dates.insert(start)
                continue
            }
            guard parts.count == 3, let duration = parts[2].wholeMatch(of: #/PT([0-9]+)([MS])/#),
                  let value = Int(duration.1), value > 0 else { throw URLError(.cannotParseResponse) }
            let step = Double(value) * (duration.2 == "M" ? 60 : 1)
            let end = try Date(parts[1], strategy: .iso8601)
            guard end >= start else { throw URLError(.cannotParseResponse) }
            // Work backwards from the last aligned step, even for a very large advertised extent.
            var date = start.addingTimeInterval(floor(end.timeIntervalSince(start) / step) * step)
            let cutoff = max(start, date.addingTimeInterval(-3600))
            while date >= cutoff {
                dates.insert(date)
                date = date.addingTimeInterval(-step)
            }
        }
        guard let newest = dates.max() else { throw URLError(.cannotParseResponse) }
        return dates.filter { newest.timeIntervalSince($0) <= 3600 }.sorted()
    }

    static let session: URLSession = {
        let config = URLSessionConfiguration.ephemeral
        config.httpShouldSetCookies = false
        config.urlCache = URLCache(memoryCapacity: 32 * 1024 * 1024, diskCapacity: 0)
        config.requestCachePolicy = .useProtocolCachePolicy
        config.httpAdditionalHeaders = ["User-Agent": "WeatherConsensus-iPhone/Radar"]
        config.httpMaximumConnectionsPerHost = 3
        config.timeoutIntervalForRequest = 15
        return URLSession(configuration: config)
    }()

    static func fetch(_ url: URL) async throws -> Data {
        let (bytes, response) = try await session.data(from: url)
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else { throw URLError(.badServerResponse) }
        return bytes
    }
}

/// Layer-scoped so a parent, sibling or style name cannot supply the radar dimension.
private nonisolated final class RadarTimeDimension: NSObject, XMLParserDelegate {
    private var layers: [String] = []
    private var field: String?
    private var text = ""
    var dimension: String?

    func parser(_ parser: XMLParser, didStartElement name: String, namespaceURI: String?,
                qualifiedName: String?, attributes: [String: String]) {
        if name == "Layer" { layers.append("") }
        if name == "Name" || (name == "Dimension" && attributes["name"] == "time") {
            field = name
            text = ""
        }
    }

    func parser(_ parser: XMLParser, foundCharacters string: String) {
        if field != nil { text += string }
    }

    func parser(_ parser: XMLParser, didEndElement name: String, namespaceURI: String?, qualifiedName: String?) {
        if name == field {
            if name == "Name", layers.last == "" { layers[layers.count - 1] = text.trimmingCharacters(in: .whitespacesAndNewlines) }
            if name == "Dimension", layers.last == RadarWMS.Layer.rain.rawValue { dimension = text }
            field = nil
        }
        if name == "Layer" { _ = layers.popLast() }
    }
}

nonisolated enum RadarLegend {
    static let colours: [UInt32] = [0x98FE98, 0x33FE33, 0x009800, 0x006600, 0xFE66CB, 0x9833CB, 0x660098, 0x330066]
    static func unit(_ unit: RainUnit) -> String {
        unit == .inches ? String(localized: "in/h") : String(localized: "mm/h")
    }
    static func labels(_ unit: RainUnit, locale: Locale = .current) -> [String] {
        [0.1, 1, 2, 8, 16, 32, 64, 125].map { mm in
            let rate = unit == .inches ? mm / 25.4 : mm
            return rate.formatted(.number.precision(.fractionLength(0...(rate < 0.1 ? 3 : 2))).locale(locale))
        }
    }
}
#endif
