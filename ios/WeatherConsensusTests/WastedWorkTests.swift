import CoreGraphics
import Foundation
import Synchronization
import Testing
@testable import WeatherConsensus

/// Work that used to be done again and again is now done once. Each test holds the kept result to the one worked out afresh,
/// so what is on screen cannot change.
@Suite("Work done once gives the same result")
struct WastedWorkTests {
    // MARK: The hourly strip

    @Test func storedStripEqualsTheComputedOne() throws {
        let f = try BetaFixture.forecast()
        let computed = (f.hourly?.entries ?? []) + (f.blocks?.entries ?? [])
        #expect(!computed.isEmpty)
        #expect(f.hourlyStrip == computed)

        // The other initialiser too, with both parts, one part and none.
        func made(_ hourly: ForecastSeries?, _ blocks: ForecastSeries?) -> PlaceForecast {
            PlaceForecast(schemaVersion: f.schemaVersion, place: f.place, issuedAt: f.issuedAt, issueDate: f.issueDate,
                          newestRunAt: f.newestRunAt, freshDataAt: f.freshDataAt, stale: f.stale,
                          staleAfterHours: f.staleAfterHours, weightsAsOf: f.weightsAsOf, units: f.units, sources: f.sources,
                          days: f.days, credits: f.credits, hourly: hourly, blocks: blocks)
        }
        #expect(made(f.hourly, f.blocks).hourlyStrip == computed)
        #expect(made(f.hourly, nil).hourlyStrip == f.hourly?.entries)
        #expect(made(nil, f.blocks).hourlyStrip == f.blocks?.entries)
        #expect(made(nil, nil).hourlyStrip.isEmpty)
    }

    @Test func storedStripIsNeverWrittenToTheFile() throws {
        let data = try JSONEncoder().encode(try BetaFixture.forecast())
        let object = try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
        #expect(object["hourly"] != nil)
        #expect(object.keys.allSatisfy { !$0.lowercased().contains("strip") })
    }

    @Test(arguments: ["America/Vancouver", "Pacific/Kiritimati", "UTC"])
    func hoursForEveryDayAtOnceMatchOneDayAtATime(_ zone: String) throws {
        let f = try BetaFixture.forecast()
        let timeZone = try #require(TimeZone(identifier: zone))
        let start = try #require(f.hourlyStrip.first).time
        for now in [nil, start.addingTimeInterval(-60), start.addingTimeInterval(5.5 * 3600), start.addingTimeInterval(40 * 86_400)] {
            let byDay = DayRowText.hoursByDay(f.hourlyStrip, timeZone: timeZone, now: now)
            for day in f.days {
                #expect(byDay[day.date] ?? [] == DayRowText.hours(for: day.date, in: f.hourlyStrip, timeZone: timeZone, now: now))
            }
        }
    }

    // MARK: The moon

    @Test @MainActor func movingTheLightEqualsANewBall() throws {
        let map = MoonMap(width: 64, height: 32, tone: (0..<(64 * 32)).map { UInt8(($0 * 37) % 256) })
        func pixels(_ ball: MoonBall, _ turn: Double) throws -> Data {
            try #require(ball.image(turn: turn)?.dataProvider?.data) as Data
        }
        var kept = MoonBall(size: 48, elongation: 10, map: map)
        for elongation in [10.0085, 90, 179.99, 180, 270.5, 359.9, 0] {
            kept.light(elongation)
            let fresh = MoonBall(size: 48, elongation: elongation, map: map)
            #expect(kept.elongation == elongation)
            #expect(try pixels(kept, 0.3) == pixels(fresh, 0.3))
        }
    }

    // MARK: Loading

    @Test @MainActor func readingAFileInTheBackgroundGivesTheSameForecast() async throws {
        let data = try Fixture.data()
        #expect(try await ForecastDecoder.decodeInBackground(data) == ForecastDecoder.decode(data))
        await #expect(throws: LoadProblem.self) { _ = try await ForecastDecoder.decodeInBackground(Data("{}".utf8)) }
    }

    /// Choosing a town reaches the app shell twice. The second time finds the same model and joins its load.
    @Test @MainActor func choosingATownTwiceLoadsItOnce() async throws {
        let town = try #require(ForecastChoice.cell(name: "SAMPLE", latitude: 54.31, longitude: -130.32))
        let calls = Mutex(0)
        let data = try Fixture.data(), forecast = try Fixture.forecast()
        let model = ForecastScreenModel(placeID: PlaceForecast.pointID,
                                        loader: ForecastLoader(store: makeTemporaryStore()) { _ in data },
                                        point: town, pointLoader: { _ in
            calls.withLock { $0 += 1 }
            try await Task.sleep(for: .milliseconds(50))
            return (data, forecast)
        })
        #expect(model.matches(town))
        let first = Task { await model.refreshIfDue() }
        let second = Task { await model.recover() }
        await first.value
        await second.value
        #expect(calls.withLock { $0 } == 1)
        #expect(model.forecast == forecast)
    }

    private final class SessionWatch: NSObject, URLSessionDelegate, Sendable {
        let closed = Mutex(false)
        func urlSession(_ session: URLSession, didBecomeInvalidWithError error: (any Error)?) {
            closed.withLock { $0 = true }
        }
    }

    @Test func lettingGoOfAFetchClosesItsSession() async throws {
        let watch = SessionWatch()
        var owned: OwnedSession? = OwnedSession(URLSession(configuration: .ephemeral, delegate: watch, delegateQueue: nil))
        #expect(owned != nil && !watch.closed.withLock { $0 })
        owned = nil
        for _ in 0..<100 where !watch.closed.withLock({ $0 }) { try await Task.sleep(for: .milliseconds(20)) }
        #expect(watch.closed.withLock { $0 })
    }
}
