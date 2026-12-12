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
}
