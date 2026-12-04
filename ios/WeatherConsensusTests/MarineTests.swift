import Foundation
import Testing
@testable import WeatherConsensus

enum MarineFixture {
    private final class Token {}
    static func data() throws -> Data {
        let bundle = Bundle(for: Token.self)
        let name = "fixture-marine-douglas-channel"
        let url = bundle.url(forResource: name, withExtension: "json")
            ?? bundle.url(forResource: name, withExtension: "json", subdirectory: "Fixtures")
        return try Data(contentsOf: #require(url))
    }
    static func changed(_ edit: (inout [String: Any]) -> Void) throws -> Data {
        var obj = try #require(JSONSerialization.jsonObject(with: data()) as? [String: Any])
        edit(&obj)
        return try JSONSerialization.data(withJSONObject: obj)
    }
}

@MainActor
struct MarineTests {
    let area = CoastalArea.douglasChannel

    @Test func coastalEntryMatchesOnlyPublishedCoastalPlaces() {
        #expect(CoastalArea.forPlace("mk-bay-marina") == area)
        #expect(CoastalArea.forPlace("kitimat") == area)
        #expect(CoastalArea.forPlace("terrace") == nil)
        #expect(CoastalArea.forPlace("lakelse-lake") == nil)
        #expect(CoastalArea.forPlace("point-kitimat") == nil)
    }

    @Test func identityAndVersionRequired() throws {
        for (key, value): (String, Any) in [("area", "another"), ("version", 2),
            ("tides", ["station":"other", "mode":"linkOnly", "datum":"Chart Datum"])] {
            let bytes = try MarineFixture.changed { $0[key] = value }
            #expect(throws: (any Error).self) { try MarineForecast.decode(bytes, for: area) }
        }
        for key in ["buoy", "official"] {
            let bytes = try MarineFixture.changed {
                var section = $0[key] as! [String: Any]
                section[key == "buoy" ? "station" : "site"] = "wrong"
                $0[key] = section
            }
            #expect(throws: (any Error).self) { try MarineForecast.decode(bytes, for: area) }
        }
    }

    @Test func noCarryForwardOrFallbackToZero() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let now = d.published
        let first = try #require(d.hours(at: now).first)
        #expect(first.visibility == nil)
        #expect(d.hour(for: first.time.addingTimeInterval(3599), now: now)?.time == first.time)
        #expect(d.hour(for: first.time.addingTimeInterval(-1), now: now) == nil)
        #expect(d.hours(at: now.addingTimeInterval(7 * 3600)).isEmpty)
        let missing = try MarineForecast.decode(MarineFixture.changed {
            $0["official"] = NSNull(); $0["buoy"] = NSNull(); $0["model"] = ["grids": [], "hours": []]
        }, for: area)
        #expect(missing.official == nil && missing.buoy == nil && missing.hours(at: now).isEmpty)
    }

    @Test func warningsExpireWithCheckOrSourceAndStayUnverifiedOffline() throws {
        func bulletin(_ complete: Bool, age: Double) throws -> MarineForecast.Bulletin {
            let data = try MarineFixture.changed { root in
                var o = root["official"] as! [String: Any]
                o["complete"] = complete
                o["updated"] = (o["checked"] as! Double) - age * 3600
                o["events"] = [["location": "Douglas Channel", "name": "SAMPLE warning", "status": "IN EFFECT"]]
                root["official"] = o
            }
            return try #require(MarineForecast.decode(data, for: area).official)
        }
        let b = try bulletin(true, age: 1)
        #expect(b.warningsVerified(at: b.checked, cached: false))
        #expect(!b.warningsVerified(at: b.checked, cached: true))
        #expect(!b.warningsVerified(at: b.checked.addingTimeInterval(5401), cached: false))
        #expect(!b.warningsVerified(at: b.checked.addingTimeInterval(-1), cached: false))
        #expect(try !bulletin(false, age: 1).warningsVerified(at: b.checked, cached: false))
        #expect(try !bulletin(true, age: 13).warningsVerified(at: b.checked, cached: false))
    }

    @Test func cachedFileSurvivesFailedWrongAndOlderDownloads() async throws {
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let bytes = try MarineFixture.data()
        let store = MarineStore(directory: dir) { url in
            #expect(url == ForecastEndpoint.base.appending(path: "marine/douglas-channel.json"))
            return bytes
        }
        let live = await store.load(area)
        #expect(live.0 != nil && !live.cached)
        let older = try MarineFixture.changed { $0["published"] = 1 }
        let wrong = try MarineFixture.changed { $0["area"] = "another" }
        for response in [older, wrong, Data()] {
            let cached = await MarineStore(directory: dir) { _ in response }.load(area)
            #expect(cached.cached && cached.0?.published == live.0?.published)
        }
        let offline = await MarineStore(directory: dir) { _ in throw URLError(.notConnectedToInternet) }.load(area)
        #expect(offline.cached && offline.0?.published == live.0?.published)
    }

    #if os(iOS)
    @Test func overnightAndClockChangesUseAbsoluteInstants() throws {
        let iso = ISO8601DateFormatter()
        let cases = [
            ("2025-02-01T23:30:00-08:00", "2025-02-02T01:30:00-08:00", 2.0),
            ("2025-03-09T01:30:00-08:00", "2025-03-09T03:30:00-07:00", 1.0),
            ("2025-11-02T01:30:00-07:00", "2025-11-02T01:30:00-08:00", 1.0)
        ]
        for (from, to, hours) in cases {
            let start = try #require(iso.date(from: from))
            let end = try #require(iso.date(from: to))
            let trip = TripWindow(launch: start, back: end)
            #expect(trip.valid && trip.elapsed == hours * 3600)
            #expect(!TripWindow(launch: end, back: start).valid)
            #expect(!TripWindow(launch: end, back: end).valid)
            #expect(area.zone.secondsFromGMT(for: start) == (from.hasSuffix("-08:00") ? -28800 : -25200))
        }
    }

    @Test func sampleCurveHasFixedHeightsAndTurningPoints() {
        let start = Date(timeIntervalSince1970: 0)
        #expect(SampleTide.height(at: start) == 1)
        #expect(SampleTide.height(at: start.addingTimeInterval(6 * 3600)) == 3)
        #expect(SampleTide.trend(at: start) == String(localized: "Turning"))
        #expect(SampleTide.trend(at: start.addingTimeInterval(3 * 3600)) == String(localized: "Rising"))
        #expect(SampleTide.trend(at: start.addingTimeInterval(9 * 3600)) == String(localized: "Falling"))
    }

    @Test func unitsAndLinkBoundaries() throws {
        #expect(MarineFormat.wind(18.52, direction: 0).contains("10 kt"))
        #expect(MarineFormat.wind(nil) == MarineFormat.missing)
        #expect(MarineFormat.height(0.3048, feet: true).contains("1.0"))
        #expect(!MarineLinks.allowed(URL(string: "https://example.com/")!))
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        #expect(d.credits.allSatisfy { MarineLinks.allowed($0.url) && ($0.licence.map(MarineLinks.allowed) ?? true) })
    }

    /// As on Weather (#68): a verified check with nothing listed shows no warning card;
    /// a listed warning or a stale, cached, incomplete or missing check always shows it.
    @Test func emptyVerifiedWarningCheckIsHidden() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let b = try #require(d.official)
        #expect(b.events.isEmpty && b.complete)
        #expect(!MarineWarning.isShown(b, now: b.checked, cached: false))
        #expect(MarineWarning.isShown(b, now: b.checked, cached: true))
        #expect(MarineWarning.isShown(b, now: b.checked.addingTimeInterval(5401), cached: false))
        #expect(MarineWarning.isShown(nil, now: b.checked, cached: false))
        let incomplete = try MarineForecast.decode(MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]; o["complete"] = false; root["official"] = o
        }, for: area)
        #expect(MarineWarning.isShown(incomplete.official, now: b.checked, cached: false))
        let warned = try MarineForecast.decode(MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]
            o["events"] = [["location": "Douglas Channel", "name": "SAMPLE gale warning", "status": "IN EFFECT"]]
            root["official"] = o
        }, for: area)
        #expect(MarineWarning.isShown(warned.official, now: b.checked, cached: false))
    }

    /// Only public sources: no business links in the app or the published credits.
    @Test func linksArePublicSourcesOnly() throws {
        #expect(!MarineLinks.allowed(URL(string: "https://kitimatlodge.com/index.php/tours")!))
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        #expect(!d.credits.contains { $0.url.host?.contains("kitimatlodge") == true })
    }

    /// Model visibility is metres from Open-Meteo: shown as km or mi, never as a height in m or ft.
    @Test func visibilityReadsAsDistance() {
        #expect(MarineFormat.visibility(24_140, miles: false) == String(localized: "\(24.1.formatted(.number.precision(.fractionLength(0...1)))) km"))
        #expect(MarineFormat.visibility(1609.344, miles: true) == String(localized: "\(1.formatted(.number.precision(.fractionLength(0...1)))) mi"))
        #expect(MarineFormat.visibility(nil, miles: false) == MarineFormat.missing)
        #expect(MarineFormat.visibility(-5, miles: false) == MarineFormat.missing)
    }
    #endif
}
