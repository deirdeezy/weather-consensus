import Foundation

nonisolated struct CoastalArea: Equatable, Sendable {
    let rawValue, name: String
    let placeIDs: [String]
    let station, buoy, site: String
    let zone: TimeZone
    let forecastURL: URL

    static let douglasChannel = Self(rawValue: "douglas-channel", name: String(localized: "Douglas Channel"),
                                     placeIDs: ["kitimat", "mk-bay-marina"], station: "09140", buoy: "46181",
                                     site: "m0000152", zone: TimeZone(identifier: "America/Vancouver")!,
                                     forecastURL: URL(string: "https://weather.gc.ca/marine/forecast_e.html?mapID=01&siteID=03700")!)

    static func forPlace(_ id: String) -> Self? {
        [douglasChannel].first { $0.placeIDs.contains(id) }
    }

    var tideURL: URL { URL(string: "https://tides.gc.ca/en/stations/" + station)! }
    var warningsURL: URL { forecastURL }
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

        func warningsVerified(at now: Date, cached: Bool) -> Bool {
            !cached && complete && checked.isRecent(at: now, hours: 1.5) && updated.isRecent(at: now, hours: 12)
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
    struct Model: Decodable, Sendable {
        let grids: [Grid]
        let hours: [Hour]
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

    init(directory: URL, fetch: @escaping ForecastLoader.Fetch = ForecastLoader.liveFetch()) {
        self.directory = directory
        self.fetch = fetch
    }

    func saved(_ area: CoastalArea) -> MarineForecast? {
        guard let data = try? Data(contentsOf: directory.appending(path: area.rawValue + ".json")) else { return nil }
        return try? MarineForecast.decode(data, for: area)
    }

    func load(_ area: CoastalArea) async -> (MarineForecast?, cached: Bool) {
        let filename = area.rawValue + ".json"
        do {
            let bytes = try await fetch(ForecastEndpoint.base.appending(path: "marine/" + filename))
            let fresh = try MarineForecast.decode(bytes, for: area)
            if let old = saved(area), old.published > fresh.published { return (old, true) }
            do {
                try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
                try bytes.write(to: directory.appending(path: filename), options: .atomic)
            } catch {
                // The valid network result is usable for this visit even when storage is full.
                return (fresh, false)
            }
            return (fresh, false)
        } catch {
            return (saved(area), true)
        }
    }
}
