import Foundation

/// One multi-model Open-Meteo request for any point, and the split of its reply into per-source hourly series.
///
/// Mirrors `point_models()`, `point_url()` and `split_point_reply()` in `backend/wxc/openmeteo.py`.
nonisolated enum PointRequest {
    static let endpoint = "https://api.open-meteo.com/v1/forecast"

    /// The 7 hourly variables from `openmeteo.MAIN_VARIABLES`, in request order.
    static let variables: [String] = [
        "temperature_2m",
        "precipitation",
        "cloud_cover",
        "snowfall",
        "relative_humidity_2m",
        "wind_speed_10m",
        "wind_direction_10m",
    ]

    /// Deterministic pool from `config/sources.json`: pilot source id paired with its Open-Meteo `docs_ids` model id.
    static let sources: [(id: String, model: String)] = [
        ("ecmwf_ifs", "ecmwf_ifs"),
        ("ecmwf_aifs025_single", "ecmwf_aifs025_single"),
        ("gfs_seamless", "ncep_gfs_seamless"),
        ("gem_seamless", "cmc_gem_seamless"),
        ("icon_seamless", "dwd_icon_seamless"),
        ("ukmo_seamless", "ukmo_seamless"),
        ("jma_seamless", "jma_seamless"),
        ("cma_grapes_global", "cma_grapes_global"),
        ("meteofrance_seamless", "meteofrance_seamless"),
    ]

    /// Per-source hourly series extracted from a multi-model Open-Meteo reply.
    struct SourceSeries: Equatable, Sendable {
        let time: [String]
        let values: [String: [Double?]]
    }

    private static let queryValueAllowed = CharacterSet(
        charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"
    )

    private static func encodeQueryValue(_ value: String) -> String {
        value.addingPercentEncoding(withAllowedCharacters: queryValueAllowed) ?? value
    }

    private static func addingDays(_ days: Int, to date: LocalDate) -> LocalDate {
        guard let start = date.utcMidnight else { return date }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        guard let shifted = calendar.date(byAdding: .day, value: days, to: start) else { return date }
        return LocalDate.of(shifted, in: .gmt)
    }

    /// Build the single multi-model live forecast URL for already-rounded 2-decimal coordinate strings.
    static func url(latitude: String, longitude: String, issueDate: LocalDate) -> URL {
        let endDate = addingDays(15, to: issueDate)
        let pairs: [(String, String)] = [
            ("latitude", latitude),
            ("longitude", longitude),
            ("hourly", variables.joined(separator: ",")),
            ("models", sources.map(\.model).joined(separator: ",")),
            ("start_hour", "\(issueDate.description)T06:00"),
            ("end_hour", "\(endDate.description)T06:00"),
            ("timezone", "GMT"),
        ]
        let query = pairs
            .map { "\($0.0)=\(encodeQueryValue($0.1))" }
            .joined(separator: "&")
        return URL(string: "\(endpoint)?\(query)")!
    }

    /// Split a multi-model Open-Meteo JSON reply into per-source hourly series.
    /// A model whose `temperature_2m_<model>` key is missing or entirely null is omitted.
    static func split(_ data: Data) throws -> [String: SourceSeries] {
        let reply = try JSONDecoder().decode(RawReply.self, from: data)
        let times = reply.hourly.time
        var out: [String: SourceSeries] = [:]

        for source in sources {
            guard let temps = reply.hourly.series["temperature_2m_\(source.model)"],
                  temps.contains(where: { $0 != nil })
            else {
                continue
            }
            var values: [String: [Double?]] = [:]
            for variable in variables {
                if let list = reply.hourly.series["\(variable)_\(source.model)"] {
                    values[variable] = list
                } else {
                    values[variable] = Array(repeating: nil, count: times.count)
                }
            }
            out[source.id] = SourceSeries(time: times, values: values)
        }
        return out
    }

    private struct RawReply: Decodable {
        let hourly: RawHourly
    }

    private struct RawHourly: Decodable {
        let time: [String]
        let series: [String: [Double?]]

        private struct DynamicKey: CodingKey {
            let stringValue: String
            let intValue: Int? = nil

            init?(stringValue: String) {
                self.stringValue = stringValue
            }

            init?(intValue: Int) {
                nil
            }
        }

        init(from decoder: any Decoder) throws {
            let container = try decoder.container(keyedBy: DynamicKey.self)
            let timeKey = DynamicKey(stringValue: "time")!
            self.time = try container.decode([String].self, forKey: timeKey)

            var series: [String: [Double?]] = [:]
            for source in PointRequest.sources {
                for variable in PointRequest.variables {
                    let name = "\(variable)_\(source.model)"
                    if let key = DynamicKey(stringValue: name),
                       let list = try container.decodeIfPresent([Double?].self, forKey: key) {
                        series[name] = list
                    }
                }
            }
            self.series = series
        }
    }
}
