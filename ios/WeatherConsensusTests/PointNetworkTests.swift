import Foundation
import Testing
@testable import WeatherConsensus

/// Unit tests for point-forecast network rules (retry, concurrency cap, malformed replies)
/// and per-cell saved copy persistence in `ForecastStore`. No live network calls.
struct PointNetworkTests {
    private static let parityDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/parity", directoryHint: .isDirectory)

    private static let fixedNow = ISO8601DateFormatter().date(from: "2026-12-11T15:00:00Z")!

    private static func smithersReply() throws -> Data {
        try Data(contentsOf: parityDirectory.appending(path: "smithers-2026-12-11.json"))
    }

    private static func validMetaData(runUnix: Int = 1_796_990_400) -> Data {
        Data(#"{"last_run_initialisation_time":\#(runUnix),"last_run_availability_time":\#(runUnix + 3600)}"#.utf8)
    }

    private static func httpResponse(url: URL, statusCode: Int, headers: [String: String]? = nil) -> HTTPURLResponse {
        HTTPURLResponse(url: url, statusCode: statusCode, httpVersion: "HTTP/1.1", headerFields: headers)!
    }

    private actor StubServer {
        struct ForecastReply: Sendable {
            let statusCode: Int
            let headers: [String: String]?
            let data: Data
        }

        private var forecastQueue: [ForecastReply]
        private let metaData: Data
        private let metaDelay: Duration?

        private(set) var forecastCalls = 0
        private(set) var metaCalls = 0
        private(set) var inFlightMeta = 0
        private(set) var maxInFlightMeta = 0
        private(set) var sleepDurations: [Duration] = []

        init(forecastReplies: [ForecastReply], metaData: Data = PointNetworkTests.validMetaData(),
             metaDelay: Duration? = nil) {
            self.forecastQueue = forecastReplies
            self.metaData = metaData
            self.metaDelay = metaDelay
        }

        func recordSleep(_ duration: Duration) {
            sleepDurations.append(duration)
        }

        func handle(_ url: URL) async throws -> (Data, URLResponse) {
            if url.path(percentEncoded: false).hasSuffix("/static/meta.json") {
                metaCalls += 1
                inFlightMeta += 1
                if inFlightMeta > maxInFlightMeta {
                    maxInFlightMeta = inFlightMeta
                }
                defer { inFlightMeta -= 1 }
                if let metaDelay {
                    try? await Task.sleep(for: metaDelay)
                }
                return (metaData, PointNetworkTests.httpResponse(url: url, statusCode: 200))
            }

            forecastCalls += 1
            let next: ForecastReply
            if forecastQueue.count > 1 {
                next = forecastQueue.removeFirst()
            } else if let last = forecastQueue.first {
                next = last
            } else {
                next = ForecastReply(statusCode: 500, headers: nil, data: Data())
            }
            return (next.data, PointNetworkTests.httpResponse(url: url, statusCode: next.statusCode, headers: next.headers))
        }
    }

    @Test func http429WithRetryAfterTwoRetriesOnceAndSucceeds() async throws {
        let reply = try Self.smithersReply()
        let stub = StubServer(forecastReplies: [
            .init(statusCode: 429, headers: ["Retry-After": "2"], data: Data()),
            .init(statusCode: 200, headers: nil, data: reply),
        ])
        let point = try #require(ForecastChoice.cell(
            name: "Dawson Creek",
            latitude: 55.76,
            longitude: -120.24,
            timeZoneID: "America/Edmonton"
        ))

        let forecast = try await PointForecast.load(
            point,
            now: Self.fixedNow,
            transport: { url in try await stub.handle(url) },
            sleep: { duration in await stub.recordSleep(duration) }
        )

        #expect(await stub.forecastCalls == 2)
        #expect(await stub.sleepDurations == [.seconds(2)])
        #expect(forecast.days.count == 14)
        #expect(forecast.place.timezone == "America/Edmonton")
        #expect(forecast.place.timeZone == TimeZone(identifier: "America/Edmonton"))
        #expect(forecast.isPointForecast)
    }

    @Test func http5xxWithoutRetryAfterRetriesOnceAfterFiveSeconds() async throws {
        let reply = try Self.smithersReply()
        let stub = StubServer(forecastReplies: [
            .init(statusCode: 503, headers: nil, data: Data()),
            .init(statusCode: 200, headers: nil, data: reply),
        ])
        let point = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))

        let forecast = try await PointForecast.load(
            point,
            now: Self.fixedNow,
            transport: { url in try await stub.handle(url) },
            sleep: { duration in await stub.recordSleep(duration) }
        )

        #expect(await stub.forecastCalls == 2)
        #expect(await stub.sleepDurations == [.seconds(5)])
        #expect(forecast.days.count == 14)
    }

    @Test func retryAfterOverSixtySecondsGivesUpWithoutRetrying() async throws {
        let stub = StubServer(forecastReplies: [
            .init(statusCode: 429, headers: ["Retry-After": "120"], data: Data()),
        ])
        let point = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))

        await #expect(throws: LoadProblem.httpStatus(429)) {
            _ = try await PointForecast.load(
                point,
                now: Self.fixedNow,
                transport: { url in try await stub.handle(url) },
                sleep: { duration in await stub.recordSleep(duration) }
            )
        }
        #expect(await stub.forecastCalls == 1)
        #expect(await stub.sleepDurations.isEmpty)
    }

    @MainActor @Test func http429TwiceGivesErrorAndKeepsLastGoodDocument() async throws {
        let reply = try Self.smithersReply()
        let store = makeTemporaryStore()
        let point = try #require(ForecastChoice.cell(
            name: "Smithers",
            latitude: 54.78,
            longitude: -127.17,
            timeZoneID: "America/Vancouver"
        ))
        let loader = ForecastLoader(store: store) { _ in Data() }

        let goodStub = StubServer(forecastReplies: [
            .init(statusCode: 200, headers: nil, data: reply),
        ])
        let firstModel = ForecastScreenModel(
            placeID: PlaceForecast.pointID,
            loader: loader,
            point: point,
            clock: { Self.fixedNow },
            pointLoader: { choice in
                try await PointForecast.loadDocument(
                    choice,
                    now: Self.fixedNow,
                    transport: { url in try await goodStub.handle(url) },
                    sleep: { duration in await goodStub.recordSleep(duration) }
                )
            }
        )
        await firstModel.load()
        let goodForecast = try #require(firstModel.forecast)
        #expect(firstModel.origin == .network)
        #expect(firstModel.problem == nil)

        // New screen model for the same rounded cell loads the saved copy first, then fails on 429 twice.
        let failingStub = StubServer(forecastReplies: [
            .init(statusCode: 429, headers: nil, data: Data()),
            .init(statusCode: 429, headers: nil, data: Data()),
        ])
        let secondModel = ForecastScreenModel(
            placeID: PlaceForecast.pointID,
            loader: loader,
            point: point,
            clock: { Self.fixedNow.addingTimeInterval(7200) },
            pointLoader: { choice in
                try await PointForecast.loadDocument(
                    choice,
                    now: Self.fixedNow.addingTimeInterval(7200),
                    transport: { url in try await failingStub.handle(url) },
                    sleep: { duration in await failingStub.recordSleep(duration) }
                )
            }
        )
        secondModel.showSavedCopy()
        #expect(secondModel.forecast == goodForecast)
        #expect(secondModel.origin == .savedCopy)

        await secondModel.load()
        #expect(await failingStub.forecastCalls == 2)
        #expect(await failingStub.sleepDurations == [.seconds(5)])
        #expect(secondModel.problem == .httpStatus(429))
        #expect(secondModel.forecast == goodForecast)
        #expect(secondModel.origin == .savedCopy)

        // A different rounded cell must not show Smithers's saved document.
        let otherCell = try #require(ForecastChoice.cell(name: "Dawson Creek", latitude: 55.76, longitude: -120.24))
        let otherModel = ForecastScreenModel(placeID: PlaceForecast.pointID, loader: loader, point: otherCell)
        otherModel.showSavedCopy()
        #expect(otherModel.forecast == nil)
    }

    @MainActor @Test func malformedJSONGivesErrorAndKeepsLastGoodDocument() async throws {
        let reply = try Self.smithersReply()
        let store = makeTemporaryStore()
        let point = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))
        let loader = ForecastLoader(store: store) { _ in Data() }

        let goodStub = StubServer(forecastReplies: [
            .init(statusCode: 200, headers: nil, data: reply),
        ])
        let badStub = StubServer(forecastReplies: [
            .init(statusCode: 200, headers: nil, data: Data("{not valid json".utf8)),
        ])

        let model = ForecastScreenModel(
            placeID: PlaceForecast.pointID,
            loader: loader,
            point: point,
            clock: { Self.fixedNow },
            pointLoader: { choice in
                try await PointForecast.loadDocument(
                    choice,
                    now: Self.fixedNow,
                    transport: { url in try await goodStub.handle(url) },
                    sleep: { _ in }
                )
            }
        )
        await model.load()
        let goodForecast = try #require(model.forecast)
        #expect(model.origin == .network)

        let failingModel = ForecastScreenModel(
            placeID: PlaceForecast.pointID,
            loader: loader,
            point: point,
            clock: { Self.fixedNow.addingTimeInterval(3600) },
            pointLoader: { choice in
                try await PointForecast.loadDocument(
                    choice,
                    now: Self.fixedNow.addingTimeInterval(3600),
                    transport: { url in try await badStub.handle(url) },
                    sleep: { _ in }
                )
            }
        )
        await failingModel.load()

        if case .unreadable = failingModel.problem {
            // expected
        } else {
            Issue.record("Expected LoadProblem.unreadable, got \(String(describing: failingModel.problem))")
        }
        #expect(failingModel.forecast == goodForecast)
        #expect(failingModel.origin == .savedCopy)
    }

    @Test func metaConcurrencyNeverExceedsFour() async throws {
        let reply = try Self.smithersReply()
        let stub = StubServer(
            forecastReplies: [.init(statusCode: 200, headers: nil, data: reply)],
            metaDelay: .milliseconds(15)
        )
        let point = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))

        let forecast = try await PointForecast.load(
            point,
            now: Self.fixedNow,
            transport: { url in try await stub.handle(url) },
            sleep: { _ in }
        )

        #expect(forecast.days.count == 14)
        #expect(await stub.forecastCalls == 1)
        let expectedMetaCount = PointRequest.sources.reduce(0) { $0 + (PointForecast.metaPaths[$1.id]?.count ?? 0) }
        #expect(await stub.metaCalls == expectedMetaCount)
        let peak = await stub.maxInFlightMeta
        #expect(peak >= 1 && peak <= PointForecast.maxMetaConcurrency)
    }

    private static let stationsDirectory: URL = URL(filePath: #filePath)
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .deletingLastPathComponent()
        .appending(path: "tests/fixtures/stations", directoryHint: .isDirectory)

    private actor SWOBStub {
        private let hourlyStatus: Int
        private let hourlyData: Data
        private let minuteStatus: Int
        private let minuteData: Data
        private(set) var requests: [URLRequest] = []

        init(hourlyStatus: Int = 200, hourlyData: Data, minuteStatus: Int = 200, minuteData: Data) {
            self.hourlyStatus = hourlyStatus
            self.hourlyData = hourlyData
            self.minuteStatus = minuteStatus
            self.minuteData = minuteData
        }

        func handle(_ request: URLRequest) async throws -> (Data, URLResponse) {
            requests.append(request)
            let url = request.url!
            let isMinute = url.query()?.contains("_is-minutely_obs-value=true") == true
            if isMinute {
                return (minuteData, PointNetworkTests.httpResponse(url: url, statusCode: minuteStatus))
            }
            return (hourlyData, PointNetworkTests.httpResponse(url: url, statusCode: hourlyStatus))
        }
    }

    private static func smithersStationLoader(store: ForecastStore) throws -> NearestStation.Loader {
        let list = NearestStation.StationList(
            version: 1,
            source: "GeoMet swob-stations",
            fetchedAt: "2026-12-12T00:00:00Z",
            stations: [
                NearestStation.Station(
                    id: "1077501",
                    name: "SMITHERS AIRPORT AUTO",
                    lat: 54.824275,
                    lon: -127.189264,
                    elevationM: 520.197,
                    network: "CA"
                ),
            ]
        )
        let data = try JSONEncoder().encode(list)
        return NearestStation.Loader(store: store) { _ in data }
    }

    @Test func stationQueryIsNotRepeatedWithinTenMinutes() async throws {
        let reply = try Self.smithersReply()
        let hourlyData = try Data(contentsOf: Self.stationsDirectory.appending(path: "swob-smithers-hourly.json"))
        let minuteData = try Data(contentsOf: Self.stationsDirectory.appending(path: "swob-smithers-minute.json"))
        let swob = SWOBStub(hourlyData: hourlyData, minuteData: minuteData)
        let omStub = StubServer(forecastReplies: [.init(statusCode: 200, headers: nil, data: reply)])
        let store = makeTemporaryStore()
        let stationLoader = try Self.smithersStationLoader(store: store)
        let cache = PointNow.Cache()
        let point = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))
        let t0 = ISO8601DateFormatter().date(from: "2026-12-12T00:00:00Z")!

        // First load queries hourly + minute (2 SWOB requests).
        let first = try await PointForecast.load(
            point,
            now: t0,
            transport: { url in try await omStub.handle(url) },
            sleep: { _ in },
            stationLoader: stationLoader,
            swobTransport: { req in try await swob.handle(req) },
            nowCache: cache
        )
        #expect(first.now?.station?.id == "1077501")
        #expect(await swob.requests.count == 2)

        // Second load 5 minutes later reuses the cached SWOB reply (no new SWOB requests).
        let second = try await PointForecast.load(
            point,
            now: t0.addingTimeInterval(5 * 60),
            transport: { url in try await omStub.handle(url) },
            sleep: { _ in },
            stationLoader: stationLoader,
            swobTransport: { req in try await swob.handle(req) },
            nowCache: cache
        )
        #expect(second.now?.station?.id == "1077501")
        #expect(await swob.requests.count == 2)

        // Third load 11 minutes later queries again (2 more SWOB requests).
        let third = try await PointForecast.load(
            point,
            now: t0.addingTimeInterval(11 * 60),
            transport: { url in try await omStub.handle(url) },
            sleep: { _ in },
            stationLoader: stationLoader,
            swobTransport: { req in try await swob.handle(req) },
            nowCache: cache
        )
        #expect(third.now?.station?.id == "1077501")
        #expect(await swob.requests.count == 4)
    }

    @Test func failedStationQueryStillShowsForecastWithoutNowBlock() async throws {
        let reply = try Self.smithersReply()
        let swob = SWOBStub(hourlyStatus: 503, hourlyData: Data(), minuteStatus: 503, minuteData: Data())
        let omStub = StubServer(forecastReplies: [.init(statusCode: 200, headers: nil, data: reply)])
        let store = makeTemporaryStore()
        let stationLoader = try Self.smithersStationLoader(store: store)
        let cache = PointNow.Cache()
        let point = try #require(ForecastChoice.cell(name: "Smithers", latitude: 54.78, longitude: -127.17))
        let t0 = ISO8601DateFormatter().date(from: "2026-12-12T00:00:00Z")!

        let forecast = try await PointForecast.load(
            point,
            now: t0,
            transport: { url in try await omStub.handle(url) },
            sleep: { _ in },
            stationLoader: stationLoader,
            swobTransport: { req in try await swob.handle(req) },
            nowCache: cache
        )

        #expect(forecast.days.count == 14)
        #expect(forecast.now == nil)
        #expect(await swob.requests.count == 2)  // 1 initial attempt + 1 retry on 503
    }
}
