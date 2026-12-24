import Foundation
import Testing
@testable import WeatherConsensus

/// Parity checks between Swift `PointNow` and Python `backend/wxc/obs.py` + `nowcast.py`
/// on saved SWOB replies in `tests/fixtures/stations/`, plus 10 km nudge and NowCard text checks.
struct ParityNowTests {
    private static let stationsDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/stations", directoryHint: .isDirectory)

    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private static let fixedNow = ISO8601DateFormatter().date(from: "2026-12-12T00:00:00Z")!

    private struct ParityMeta: Decodable {
        let runs: [String: Int]
    }

    private static func isBool(_ value: Any) -> Bool {
        guard let num = value as? NSNumber else { return false }
        return CFGetTypeID(num) == CFBooleanGetTypeID()
    }

    private static func compareExactJSON(_ actual: Any, _ expected: Any, path: String) {
        if actual is NSNull && expected is NSNull {
            return
        }
        if isBool(actual) || isBool(expected) {
            guard isBool(actual), isBool(expected),
                  let a = actual as? Bool, let e = expected as? Bool
            else {
                Issue.record("\(path): bool type mismatch, actual \(actual) vs expected \(expected)")
                return
            }
            #expect(a == e, "\(path): actual \(a) vs expected \(e)")
            return
        }
        if let a = actual as? String, let e = expected as? String {
            #expect(a == e, "\(path): actual \(a) vs expected \(e)")
            return
        }
        if let a = actual as? NSNumber, let e = expected as? NSNumber {
            #expect(abs(a.doubleValue - e.doubleValue) <= 1e-9, "\(path): actual \(a) vs expected \(e)")
            return
        }
        if let a = actual as? [Any], let e = expected as? [Any] {
            #expect(a.count == e.count, "\(path): array length \(a.count) vs \(e.count)")
            for i in 0..<min(a.count, e.count) {
                compareExactJSON(a[i], e[i], path: "\(path)[\(i)]")
            }
            return
        }
        if let a = actual as? [String: Any], let e = expected as? [String: Any] {
            let aKeys = Set(a.keys)
            let eKeys = Set(e.keys)
            #expect(aKeys == eKeys, "\(path): keys mismatch, missing \(eKeys.subtracting(aKeys).sorted()), extra \(aKeys.subtracting(eKeys).sorted())")
            for key in eKeys.intersection(aKeys).sorted() {
                let childPath = path.isEmpty ? key : "\(path).\(key)"
                compareExactJSON(a[key]!, e[key]!, path: childPath)
            }
            return
        }
        Issue.record("\(path): type mismatch, actual \(type(of: actual)) vs expected \(type(of: expected))")
    }

    @Test func smithersAndKitimatNowBlocksMatchPythonExactly() throws {
        let smithersReplyData = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        let smithersMeta = try JSONDecoder().decode(
            ParityMeta.self,
            from: Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.meta.json"))
        )
        let smithersSources = try PointRequest.split(smithersReplyData)

        let cases: [(tag: String, station: NearestStation.Station, lat: Double, lon: Double,
                     sources: [String: PointRequest.SourceSeries], runs: [String: Int])] = [
            (
                "smithers",
                NearestStation.Station(
                    id: "1077501",
                    name: "SMITHERS AIRPORT AUTO",
                    lat: 54.824275,
                    lon: -127.189264,
                    elevationM: 520.197,
                    network: "CA"
                ),
                54.78,
                -127.17,
                smithersSources,
                smithersMeta.runs
            ),
            (
                "kitimat",
                NearestStation.Station(
                    id: "1064324",
                    name: "KITIMAT FOREST AVE",
                    lat: 54.056434,
                    lon: -128.604077,
                    elevationM: 106.354,
                    network: "CA"
                ),
                54.05,
                -128.63,
                [:],
                [:]
            ),
        ]

        let encoder = JSONEncoder()
        encoder.outputFormatting = [.withoutEscapingSlashes]

        for c in cases {
            let hourlyData = try Data(contentsOf: Self.stationsDirectory.appending(path: "swob-\(c.tag)-hourly.json"))
            let minuteData = try Data(contentsOf: Self.stationsDirectory.appending(path: "swob-\(c.tag)-minute.json"))
            let expectedData = try Data(contentsOf: Self.stationsDirectory.appending(path: "\(c.tag).now.expected.json"))

            let built = try #require(
                PointNow.buildNow(
                    hourlyData: hourlyData,
                    minuteData: minuteData,
                    placeLatitude: c.lat,
                    placeLongitude: c.lon,
                    station: c.station,
                    now: Self.fixedNow,
                    sources: c.sources,
                    runs: c.runs
                ),
                "\(c.tag): buildNow returned nil"
            )

            let actualData = try encoder.encode(built)
            let actualObj = try JSONSerialization.jsonObject(with: actualData)
            let expectedObj = try JSONSerialization.jsonObject(with: expectedData)
            Self.compareExactJSON(actualObj, expectedObj, path: c.tag)
        }
    }

    /// SAMPLE rain: that day was dry, so every hour gets its own amount, as in `parity_fixtures.py now`.
    @Test func todayAddsTheStationsRainToTheHoursAfterItsLastOne() throws {
        let saved = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        var reply = try #require(JSONSerialization.jsonObject(with: saved) as? [String: Any])
        var hourly = try #require(reply["hourly"] as? [String: Any])
        for (key, values) in hourly where key.hasPrefix("precipitation") {
            hourly[key] = (values as? [Any] ?? []).indices.map { Double($0 % 24 + 1) / 5 }
        }
        reply["hourly"] = hourly
        let sources = try PointRequest.split(JSONSerialization.data(withJSONObject: reply))
        let runs = try JSONDecoder().decode(
            ParityMeta.self,
            from: Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.meta.json"))
        ).runs
        let now = try #require(PointNow.buildNow(
            hourlyData: Data(contentsOf: Self.stationsDirectory.appending(path: "swob-smithers-hourly.json")),
            minuteData: Data(contentsOf: Self.stationsDirectory.appending(path: "swob-smithers-minute.json")),
            placeLatitude: 54.78, placeLongitude: -127.17,
            station: NearestStation.Station(id: "1077501", name: "SMITHERS AIRPORT AUTO", lat: 54.824275, lon: -127.189264,
                                            elevationM: 520.197, network: "CA"),
            now: Self.fixedNow, sources: sources, runs: runs))
        let days = PointDays.build(sources: sources, runs: runs, issuedAt: Self.fixedNow)
        let today = PointHourly.build(sources: sources, runs: runs, issuedAt: Self.fixedNow, days: days, nowBlock: now).today
        let expected = try JSONSerialization.jsonObject(
            with: Data(contentsOf: Self.stationsDirectory.appending(path: "smithers.today.expected.json")))
        Self.compareExactJSON(try JSONSerialization.jsonObject(with: JSONEncoder().encode(today)), expected, path: "today")
    }

    @Test func queryURLsAndRequestHeadersFollowECCCPolicy() throws {
        let since = ISO8601DateFormatter().date(from: "2026-12-10T22:00:00Z")!
        let hourly = PointNow.queryURL(climateID: "1077501", since: since)
        let minute = PointNow.minuteQueryURL(climateID: "1077501", since: since)

        let hourlyComps = try #require(URLComponents(url: hourly, resolvingAgainstBaseURL: false))
        let hourlyParams = Dictionary(uniqueKeysWithValues: (hourlyComps.queryItems ?? []).map { ($0.name, $0.value ?? "") })
        #expect(hourlyParams["f"] == "json")
        #expect(hourlyParams["clim_id-value"] == "1077501")
        #expect(hourlyParams["_is-minutely_obs-value"] == "false")
        #expect(hourlyParams["datetime"] == "2026-12-10T22:00:00Z/..")
        #expect(hourlyParams["sortby"] == "date_tm-value")
        #expect(hourlyParams["limit"] == "100")

        let minuteComps = try #require(URLComponents(url: minute, resolvingAgainstBaseURL: false))
        let minuteParams = Dictionary(uniqueKeysWithValues: (minuteComps.queryItems ?? []).map { ($0.name, $0.value ?? "") })
        #expect(minuteParams["_is-minutely_obs-value"] == "true")
        #expect(minuteParams["sortby"] == "-date_tm-value")
        #expect(minuteParams["limit"] == "15")

        let request = PointNow.makeRequest(url: hourly)
        let ua = try #require(request.value(forHTTPHeaderField: "User-Agent"))
        #expect(ua.hasPrefix("WeatherConsensus/"))
        #expect(ua.contains("iOS"))
        #expect(ua.contains("https://github.com/deirdeezy/weather-consensus"))
        #expect(request.value(forHTTPHeaderField: "Cache-Control") == nil)
        #expect(request.value(forHTTPHeaderField: "Pragma") == nil)
    }

    @Test func tendencyAndPhaseRulesMatchPython() {
        #expect(PointNow.tendency(code: nil, changeHPA: 1.0) == nil)
        #expect(PointNow.tendency(code: 2, changeHPA: 1.5) == "rising")
        #expect(PointNow.tendency(code: 4, changeHPA: 0.2) == "steady")
        #expect(PointNow.tendency(code: 2, changeHPA: 0.0) == "steady")
        #expect(PointNow.tendency(code: 7, changeHPA: -1.2) == "falling")
        #expect(PointNow.tendency(code: 9, changeHPA: 1.0) == nil)

        #expect(PointNow.phaseOf(wetBulb: 2.0, airTemp: 3.0, tipped: false) == "rain")
        #expect(PointNow.phaseOf(wetBulb: 0.5, airTemp: 1.0, tipped: false) == "snow")
        #expect(PointNow.phaseOf(wetBulb: 0.5, airTemp: 1.0, tipped: true) == "mixed")
        #expect(PointNow.phaseOf(wetBulb: 1.2, airTemp: 2.0, tipped: false) == "mixed")
        #expect(PointNow.phaseOf(wetBulb: 1.2, airTemp: 2.0, tipped: true) == "rain")
        #expect(PointNow.phaseOf(wetBulb: nil, airTemp: 5.0, tipped: false) == "rain")
        #expect(PointNow.phaseOf(wetBulb: nil, airTemp: 0.0, tipped: false) == "snow")
        #expect(PointNow.phaseOf(wetBulb: nil, airTemp: 2.0, tipped: false) == nil)
    }

    @Test func documentIncludesNowAndECCCCreditAndRespectsTenKMNudgeRule() throws {
        let replyData = try Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.json"))
        let meta = try JSONDecoder().decode(
            ParityMeta.self,
            from: Data(contentsOf: Self.parityDirectory.appending(path: "smithers-2026-12-11.meta.json"))
        )
        let sources = try PointRequest.split(replyData)
        let hourlyData = try Data(contentsOf: Self.stationsDirectory.appending(path: "swob-smithers-hourly.json"))
        let minuteData = try Data(contentsOf: Self.stationsDirectory.appending(path: "swob-smithers-minute.json"))
        let station = NearestStation.Station(
            id: "1077501",
            name: "SMITHERS AIRPORT AUTO",
            lat: 54.824275,
            lon: -127.189264,
            elevationM: 520.197,
            network: "CA"
        )

        // Baseline without now block
        let baseData = try PointDocument.build(
            replyData: replyData,
            name: "Smithers",
            latitude: 54.78,
            longitude: -127.17,
            timezone: "America/Vancouver",
            runs: meta.runs,
            issuedAt: Self.fixedNow,
            fetchedAt: Self.fixedNow,
            nowBlock: nil
        )
        let baseForecast = try ForecastDecoder.decode(baseData)

        // Within 10 km (5.1 km): nudges hourly forecast + includes ECCC credit + now.condition unverified
        let nearNow = try #require(PointNow.buildNow(
            hourlyData: hourlyData,
            minuteData: minuteData,
            placeLatitude: 54.78,
            placeLongitude: -127.17,
            station: station,
            now: Self.fixedNow,
            sources: sources,
            runs: meta.runs
        ))
        #expect(nearNow.shouldNudgeHourly)

        let nearData = try PointDocument.build(
            replyData: replyData,
            name: "Smithers",
            latitude: 54.78,
            longitude: -127.17,
            timezone: "America/Vancouver",
            runs: meta.runs,
            issuedAt: Self.fixedNow,
            fetchedAt: Self.fixedNow,
            nowBlock: nearNow
        )
        let nearForecast = try ForecastDecoder.decode(nearData)
        #expect(nearForecast.now != nil)
        #expect(nearForecast.credits.contains { $0.text == PointDocument.ecccCredit.text })
        #expect(nearForecast.hourly?.temp.first != baseForecast.hourly?.temp.first)

        // Over 10 km (point 34 km south): still shows now + ECCC credit, does NOT nudge hourly forecast
        let farNow = try #require(PointNow.buildNow(
            hourlyData: hourlyData,
            minuteData: minuteData,
            placeLatitude: 54.52,
            placeLongitude: -127.17,
            station: station,
            now: Self.fixedNow,
            sources: sources,
            runs: meta.runs
        ))
        #expect(!farNow.shouldNudgeHourly)

        let farData = try PointDocument.build(
            replyData: replyData,
            name: "Houston",
            latitude: 54.52,
            longitude: -127.17,
            timezone: "America/Vancouver",
            runs: meta.runs,
            issuedAt: Self.fixedNow,
            fetchedAt: Self.fixedNow,
            nowBlock: farNow
        )
        let farForecast = try ForecastDecoder.decode(farData)
        #expect(farForecast.now != nil)
        #expect(farForecast.credits.contains { $0.text == PointDocument.ecccCredit.text })
        #expect(farForecast.hourly?.temp == baseForecast.hourly?.temp)
    }

    @Test func nowCardPointStationLinesShowNameDistanceAndOverTenKMLine() {
        let nearObs = StationObservation(
            observedAt: Self.fixedNow,
            station: .init(network: "ECCC", id: "1077501", name: "SMITHERS AIRPORT AUTO", distanceKM: 5.1)
        )
        let nearLines = NowText.pointStationLines(nearObs)
        #expect(nearLines == ["Observed at SMITHERS AIRPORT AUTO, 5.1 km (3.2 mi) away"])

        let farObs = StationObservation(
            observedAt: Self.fixedNow,
            station: .init(network: "ECCC", id: "1064324", name: "KITIMAT FOREST AVE", distanceKM: 34.0)
        )
        let farLines = NowText.pointStationLines(farObs)
        #expect(farLines == [
            "Observed at KITIMAT FOREST AVE",
            "Nearest station, 34 km (21 mi) away",
        ])
    }
}
