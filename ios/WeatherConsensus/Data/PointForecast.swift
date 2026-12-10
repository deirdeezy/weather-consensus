import Foundation

/// Published places use their static file. Other selections keep only the rounded cell.
nonisolated struct ForecastChoice: Codable, Equatable, Sendable {
    let name: String
    let placeID: String?
    let latitude: Double
    let longitude: Double

    static let kitimat = Self(name: "Kitimat", placeID: "kitimat", latitude: 54.0536, longitude: -128.6336)

    /// Stable identifier for SwiftUI lists that mix named places and rounded-area point choices.
    var listID: String { placeID ?? "\(name)@\(latitude),\(longitude)" }

    func isInLocality(of point: Self) -> Bool {
        abs(latitude - point.latitude) < 0.1 && abs(longitude - point.longitude) < 0.1
    }

    static func cell(name: String, latitude: Double, longitude: Double) -> Self? {
        guard (-90...90).contains(latitude), (-180...180).contains(longitude) else { return nil }
        let lat = (latitude * 100).rounded() / 100
        // Whole hundredths of a degree. Increase the longitude step at high latitudes.
        let columns = max(1, (36_000 * cos(lat * .pi / 180)).rounded())
        let step = max(1, (36_000 / columns).rounded()) / 100
        let lon = min(180, max(-180, ((longitude / step).rounded() * step * 100).rounded() / 100))
        return Self(name: name, placeID: nil, latitude: lat, longitude: lon)
    }
}

nonisolated enum PointForecast {
    static let models = ["ecmwf_ifs", "ecmwf_aifs025_single", "ncep_gfs_seamless", "cmc_gem_seamless",
                         "dwd_icon_seamless", "ukmo_seamless", "jma_seamless", "cma_grapes_global", "meteofrance_seamless"]
    static let fields = ["temperature_2m_max", "temperature_2m_min", "precipitation_sum"]

    static func url(for point: ForecastChoice) throws -> URL {
        guard point.placeID == nil, let cell = ForecastChoice.cell(name: point.name, latitude: point.latitude,
                                                                   longitude: point.longitude) else {
            throw LoadProblem.network("Invalid forecast point")
        }
        let locale = Locale(identifier: "en_US_POSIX")
        var url = URLComponents()
        url.scheme = "https"
        url.host = "api.open-meteo.com"
        url.path = "/v1/forecast"
        url.queryItems = [
            URLQueryItem(name: "latitude", value: String(format: "%.2f", locale: locale, cell.latitude)),
            URLQueryItem(name: "longitude", value: String(format: "%.2f", locale: locale, cell.longitude)),
            URLQueryItem(name: "daily", value: fields.joined(separator: ",")),
            URLQueryItem(name: "models", value: models.joined(separator: ",")),
            URLQueryItem(name: "timezone", value: "auto"), URLQueryItem(name: "forecast_days", value: "15")
        ]
        guard let endpoint = url.url else { throw LoadProblem.network("Invalid forecast URL") }
        return endpoint
    }

    private struct Reply: Decodable {
        let timezone: String
        let daily_units: [String: String]
        let daily: Columns
    }

    private struct Column: CodingKey {
        var stringValue: String
        init?(stringValue: String) { self.stringValue = stringValue }
        var intValue: Int? { nil }
        init?(intValue: Int) { return nil }
    }

    private struct Columns: Decodable {
        let dates: [LocalDate]
        let values: [String: [Double?]]
        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Column.self)
            dates = try c.decode([LocalDate].self, forKey: Column(stringValue: "time")!)
            var columns: [String: [Double?]] = [:]
            for k in c.allKeys where k.stringValue != "time" {
                columns[k.stringValue] = try c.decode([Double?].self, forKey: k)
            }
            values = columns
        }
    }

    static func decode(_ data: Data, point: ForecastChoice, now: Date = .now) throws -> PlaceForecast {
        let reply = try JSONDecoder().decode(Reply.self, from: data)
        let dates = reply.daily.dates
        guard dates.count >= 2, dates.count <= 15, let first = dates.first,
              zip(dates, dates.dropFirst()).allSatisfy({ $0 < $1 }) else {
            throw LoadProblem.unreadable("Invalid forecast dates")
        }
        var used = Set<String>()
        func values(_ variable: String, day: Int) -> [Double] {
            models.compactMap { model in
                let key = variable + "_" + model
                guard reply.daily_units[key] == (variable == "precipitation_sum" ? "mm" : "°C"),
                      let series = reply.daily.values[key], series.count == dates.count,
                      let value = series[day], value.isFinite else { return nil }
                used.insert(model)
                return value
            }
        }
        func mean(_ samples: [Double]) -> Double? {
            samples.isEmpty ? nil : samples.reduce(0, +) / Double(samples.count)
        }
        let days = dates.indices.dropFirst().map { i in
            let high = mean(values(fields[0], day: i))
            let low = mean(values(fields[1], day: i))
            let rain = values(fields[2], day: i)
            return PlaceForecast.Day(day: i, date: dates[i], high: high, low: low, precipMM: mean(rain),
                                     precipChance: rain.isEmpty ? nil : Int((100 * Double(rain.filter { $0 >= 1 }.count) / Double(rain.count)).rounded()),
                                     certainty: nil, tier: nil, weights: [])
        }
        guard !used.isEmpty else { throw LoadProblem.unreadable("No model values available") }
        return PlaceForecast(schemaVersion: 1,
                             place: .init(id: PlaceForecast.pointID, name: point.name, lat: point.latitude, lon: point.longitude,
                                          elevationM: nil, timezone: reply.timezone, truthStation: nil, consensusOnly: true),
                             // No run time in the reply: the data time is unknown, so it is never set to the download time (to-do #58).
                             issuedAt: now, issueDate: first, newestRunAt: nil, freshDataAt: nil, stale: false,
                             staleAfterHours: 6, weightsAsOf: nil, units: .init(temperature: "degC", precipitation: "mm", chance: "percent"),
                             sources: models.filter(used.contains).map { .init(id: $0, label: $0) }, days: days,
                             credits: credits(for: used))
    }

    static func credits(for usedModels: Set<String>) -> [PlaceForecast.Credit] {
        let openMeteo = PlaceForecast.Credit(
            text: "Weather data by Open-Meteo.com",
            licence: "CC BY 4.0",
            url: "https://open-meteo.com/",
            licenceURL: "https://creativecommons.org/licenses/by/4.0/"
        )
        let summary = "Point forecasts average Open-Meteo model data in this app."
        let derived: PlaceForecast.Credit
        if usedModels.contains("ukmo_seamless") {
            derived = PlaceForecast.Credit(
                text: "\(summary) Forecast data including UK Met Office inputs are shared under CC BY-SA 4.0.",
                licence: "CC BY-SA 4.0",
                url: "https://open-meteo.com/en/docs/ukmo-api",
                licenceURL: "https://creativecommons.org/licenses/by-sa/4.0/"
            )
        } else {
            derived = PlaceForecast.Credit(
                text: summary,
                licence: "CC BY 4.0",
                url: "https://open-meteo.com/",
                licenceURL: "https://creativecommons.org/licenses/by/4.0/"
            )
        }
        return [openMeteo, derived]
    }

    static func load(_ point: ForecastChoice) async throws -> PlaceForecast {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.httpShouldSetCookies = false
        configuration.urlCredentialStorage = nil
        configuration.timeoutIntervalForRequest = 25
        let session = URLSession(configuration: configuration)
        defer { session.finishTasksAndInvalidate() }
        let (data, response) = try await session.data(from: url(for: point))
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            throw LoadProblem.httpStatus((response as? HTTPURLResponse)?.statusCode ?? 0)
        }
        return try decode(data, point: point)
    }
}
