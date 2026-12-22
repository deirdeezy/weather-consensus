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

    /// A saved copy counts the same as a fresh download while its check is recent (to-do #84): the check's own time
    /// decides, so opening the tab or a brief network drop no longer flags at once.
    @Test func warningsExpireWithCheckOrSourceSavedOrNot() throws {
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
        #expect(b.warningsVerified(at: b.checked))
        #expect(b.warningsVerified(at: b.checked.addingTimeInterval(5400)))
        #expect(!b.warningsVerified(at: b.checked.addingTimeInterval(5401)))
        #expect(!b.warningsVerified(at: b.checked.addingTimeInterval(-1)))
        #expect(try !bulletin(false, age: 1).warningsVerified(at: b.checked))
        #expect(try !bulletin(true, age: 13).warningsVerified(at: b.checked))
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
            let cached = await MarineStore(directory: dir, retryPause: .zero) { _ in response }.load(area)
            #expect(cached.cached && cached.0?.published == live.0?.published)
        }
        let offline = await MarineStore(directory: dir, retryPause: .zero) { _ in
            throw URLError(.notConnectedToInternet)
        }.load(area)
        #expect(offline.cached && offline.0?.published == live.0?.published)
    }

    /// To-do #84: one failed download or unreadable answer is tried again before the saved copy is used.
    @Test func failedDownloadIsRetriedOnce() async throws {
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let bytes = try MarineFixture.data()
        actor Calls { var count = 0; func next() -> Int { count += 1; return count } }
        for first in [Data(), nil] {
            let calls = Calls()
            let result = await MarineStore(directory: dir, retryPause: .zero) { _ in
                if await calls.next() == 1 {
                    if let first { return first }
                    throw URLError(.timedOut)
                }
                return bytes
            }.load(area)
            #expect(result.0 != nil && !result.cached)
            #expect(await calls.count == 2)
        }
    }

    /// R2.4 & R2.5: peakKnots reads every wind sentence and ignores wave heights and waveForecast products.
    @Test func peakKnotsReadsAllWindSentencesAndIgnoresWaves() throws {
        // Two sentences where the second has the higher wind (with or without repeating "wind" or "knots").
        #expect(MarineWind.peakKnots(in: ["Wind southwest 10 to 15 knots. Increasing to 25 to 35 overnight."]) == 35)
        #expect(MarineWind.peakKnots(in: ["Wind southeast 15 knots increasing to gales 35 to 45 this evening"]) == 45)
        #expect(MarineWind.peakKnots(in: ["gales 35 to 45"]) == 45)
        #expect(MarineWind.peakKnots(in: ["waves 2 to 3 metres"]) == nil)
        #expect(MarineWind.peakKnots(in: ["Waves 1 metre building to 2 to 3 m tonight."]) == nil)
        #expect(MarineWind.peakKnots(in: ["wind northwest 10 knots"]) == 10)

        let waveProduct = MarineForecast.Product(
            kind: "waveForecast", location: "Douglas Channel", issued: Date(timeIntervalSince1970: 0),
            lines: ["Wind waves 2 to 3 metres.", "Wind 20 knots."]
        )
        #expect(MarineWind.peakKnots(for: waveProduct) == nil)
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let regular = try #require(d.official?.products.first)
        #expect(MarineWind.peakKnots(for: regular) == 25)
    }

    /// R2.1: Active warnings are never hidden when a check is stale, incomplete, or its source update is old,
    /// and a stale feature update is not mislabelled as "not checked since" a recent check time.
    @Test func activeWarningsRemainShownAndStaleUpdateIsLabelledClearly() throws {
        let staleUpdateData = try MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]
            let checked = o["checked"] as! Double
            o["complete"] = true
            o["updated"] = checked - 13 * 3600
            o["events"] = [["location": "Douglas Channel", "name": "SAMPLE gale warning", "status": "IN EFFECT"]]
            root["official"] = o
        }
        let staleUpdate = try #require(MarineForecast.decode(staleUpdateData, for: area).official)
        let recentNow = staleUpdate.checked.addingTimeInterval(300)
        #expect(MarineWarning.shownEvents(staleUpdate).count == 1)
        #expect(MarineWarning.showsNotChecked(staleUpdate, now: recentNow))
        let updateLine = MarineWarning.notCheckedLine(staleUpdate, now: recentNow, zone: area.zone)
        #expect(!updateLine.hasPrefix("Marine warnings not checked since"))
        #expect(updateLine == String(localized: "ECCC marine warnings not updated since \(MarineFormat.clock(staleUpdate.updated, now: recentNow, area.zone))"))

        // Stale check (> 90 min) still keeps the active warning visible alongside the not-checked banner.
        let staleNow = staleUpdate.checked.addingTimeInterval(5401)
        #expect(MarineWarning.shownEvents(staleUpdate).count == 1)
        #expect(MarineWarning.showsNotChecked(staleUpdate, now: staleNow))
        #expect(MarineWarning.notCheckedLine(staleUpdate, now: staleNow, zone: area.zone).hasPrefix("Marine warnings not checked since"))

        // Incomplete check still keeps the active warning visible alongside the incomplete banner.
        let incompleteData = try MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]
            o["complete"] = false
            o["events"] = [["location": "Douglas Channel", "name": "SAMPLE gale warning", "status": "IN EFFECT"]]
            root["official"] = o
        }
        let incomplete = try #require(MarineForecast.decode(incompleteData, for: area).official)
        #expect(MarineWarning.shownEvents(incomplete).count == 1)
        #expect(MarineWarning.showsNotChecked(incomplete, now: incomplete.checked))
        #expect(MarineWarning.notCheckedLine(incomplete, now: incomplete.checked, zone: area.zone).hasPrefix("Marine warning check incomplete at"))
    }

    @Test func savedMarineCacheIsExcludedFromBackup() async throws {
        let dir = URL.temporaryDirectory.appending(path: "MarineBackup-\(UUID().uuidString)", directoryHint: .isDirectory)
        defer { try? FileManager.default.removeItem(at: dir) }
        let bytes = try MarineFixture.data()
        let result = await MarineStore(directory: dir, retryPause: .zero) { _ in bytes }.load(area)
        #expect(result.0 != nil && !result.cached)
        let values = try dir.resourceValues(forKeys: [.isExcludedFromBackupKey])
        #expect(values.isExcludedFromBackup == true)
    }

    @Test func windFixDecodesWhenPresentAndIsNilWhenAbsent() throws {
        let withoutBlock = try MarineForecast.decode(MarineFixture.changed { root in
            var model = root["model"] as! [String: Any]
            model.removeValue(forKey: "wind_fix")
            root["model"] = model
        }, for: area)
        #expect(withoutBlock.model.wind_fix == nil)

        let adjusted = try MarineForecast.decode(MarineFixture.changed { root in
            var model = root["model"] as! [String: Any]
            model["wind_fix"] = [
                "adjusted": true,
                "buoy": "46181",
                "fit_end": "2026-12-06T07:05:00Z"
            ]
            root["model"] = model
        }, for: area)
        let fix = try #require(adjusted.model.wind_fix)
        #expect(fix.adjusted)
        #expect(fix.buoy == "46181")
        #expect(fix.fit_end == "2026-12-06T07:05:00Z")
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


    // MARK: To-do #74: Marine tab and redesign

    /// ECCC's levels (Guide to marine weather forecasts, modified 27 Oct 2026): strong 20 to 33 kt, gale 34 to 47,
    /// storm 48 to 63, hurricane force 64 or more, all inclusive. Under 20 kt is one band, since ECCC sets no
    /// knot boundary between light and moderate.
    @Test func strengthLevelsFollowEccc() {
        let cases: [(Int, MarineStrength)] = [(0, .lightToModerate), (19, .lightToModerate), (20, .strong), (33, .strong),
                                             (34, .gale), (47, .gale), (48, .storm), (63, .storm), (64, .hurricane), (120, .hurricane)]
        for (knots, level) in cases { #expect(MarineStrength(knots: knots) == level, "\(knots) kt") }
        // From km/h, rounded to whole knots first: 19.5 kt rounds to 20.
        #expect(MarineStrength(kmh: 19.4 * 1.852) == .lightToModerate)
        #expect(MarineStrength(kmh: 19.5 * 1.852) == .strong)
        #expect(MarineStrength(kmh: nil) == nil)
        #expect(MarineStrength(kmh: -3) == nil)
        #expect(MarineStrength.allCases.map(\.lowerKnots) == [0, 20, 34, 48, 64])
        #expect(MarineStrength.guide.host == "www.canada.ca" && MarineLinks.allowed(MarineStrength.guide))
    }

    /// Words only, never advice: no level says safe, go, calm or OK.
    @Test func strengthWordsNeverSaySafe() {
        for level in MarineStrength.allCases {
            let words = (level.name + " " + level.range).lowercased()
            for banned in ["safe", "go", "calm", "ok", "good"] {
                #expect(!words.split(separator: " ").contains(Substring(banned)), "\(level.name)")
            }
        }
        #expect(MarineStrength.lightToModerate.name == String(localized: "Light to moderate"))
        #expect(MarineStrength.gale.range == String(localized: "34 to 47\u{00A0}kt"))
    }

    /// Pill text 4.5:1 on its colour; each colour 3:1 on the cedar green card (a graphic); light to moderate is not green.
    @Test func strengthColoursAreReadable() {
        for level in MarineStrength.allCases {
            #expect(MarineStrength.ink.contrast(with: level.fill) >= 4.5, "\(level.name)")
            #expect(level.fill.contrast(with: Palette.card) >= 3, "\(level.name)")
        }
        let light = MarineStrength.lightToModerate.fill
        #expect(!(light.green > light.red && light.green > light.blue))
    }

    @Test func eccForecastPeakComesFromWindSentences() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let products = try #require(d.official?.products)
        #expect(MarineWind.peakKnots(in: products[0].lines) == 25)
        #expect(MarineWind.peakKnots(in: products[1].lines) == 25)
        #expect(MarineWind.peakKnots(in: ["Wind light.", "Visibility 1 mile or less in rain."]) == nil)
        #expect(MarineWind.peakKnots(in: ["Seas 2 to 3 metres. Wind southeast gales 35 to 45 knots."]) == 45)
    }

    @Test func knotsAndArrows() {
        #expect(MarineWind.knots(18.52) == 10)
        #expect(MarineWind.knots(nil) == nil && MarineWind.knots(-1) == nil)
        #expect(MarineWind.knotsText(18.52) == String(localized: "\(10)\u{00A0}kt"))
        #expect(MarineWind.appUnitText(18.52, .kilometresPerHour) == ValueText.wind(18.52, in: .kilometresPerHour))
        // The arrow points downwind; calm or unknown draws none.
        #expect(MarineWind.arrow(from: 45, kmh: 20) == 225)
        #expect(MarineWind.arrow(from: 300, kmh: 20) == 120)
        #expect(MarineWind.arrow(from: 45, kmh: 0.5) == nil)
        #expect(MarineWind.arrow(from: nil, kmh: 20) == nil)
    }

    /// Days follow the area's calendar, partial at the ends, with their range, gust, rain and level.
    @Test func daysGroupByLocalCalendar() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let hours = d.hours(at: d.published)
        let days = MarineDay.group(hours, zone: area.zone)
        #expect(days.count == 4)
        #expect(days.map(\.hours.count).reduce(0, +) == hours.count)
        #expect(MarineDayRow.partial(days[0], zone: area.zone) == String(localized: "From \(MarineFormat.hour(days[0].first, area.zone))"))
        #expect(MarineDayRow.partial(days[1], zone: area.zone) == nil)
        #expect(MarineDayRow.partial(days[3], zone: area.zone) != nil)
        let saturday = days[2]
        #expect(MarineWind.knots(saturday.highGust) == 34)
        #expect(saturday.strength == .lightToModerate)
        #expect(saturday.rain.map { $0 > 0 } == true)
    }

    @Test func chartScaleAlwaysShowsStrongLine() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let hours = d.hours(at: d.published)
        #expect(MarineWindChart.scaleTop(Array(hours.prefix(12))) == 25)
        #expect(MarineWindChart.scaleTop(hours) == 40)
        #expect(MarineWindChart.gridStep(25) == 5 && MarineWindChart.gridStep(40) == 10)
        #expect(MarineWindChart.labelEvery(column: 27, labelWidth: 44) == 2)
        #expect(MarineWindChart.labelEvery(column: 5, labelWidth: 44) == 12)
        #expect(MarineWindChart.step(column: 27, minimum: 22) == 1)
        #expect(MarineWindChart.step(column: 10, minimum: 22) == 3)
        #expect(MarineWindChart.runs([1, nil, 2, 3, nil]) == [[0], [2, 3]])
    }

    @Test func gustCautionFollowsTheGusts() {
        let kmh = { (kt: Double) in kt * MarineWind.kmhPerKnot }
        #expect(MarineStrength.gustCaution(gustKmh: kmh(19), windKmh: kmh(5)) == nil)
        #expect(MarineStrength.gustCaution(gustKmh: kmh(20), windKmh: kmh(5)) == .strong)
        #expect(MarineStrength.gustCaution(gustKmh: kmh(34), windKmh: kmh(9)) == .gale)
        #expect(MarineStrength.gustCaution(gustKmh: kmh(50), windKmh: kmh(25)) == .storm)
        // Gusts at the wind's own level add nothing; missing gusts give no caution.
        #expect(MarineStrength.gustCaution(gustKmh: kmh(30), windKmh: kmh(22)) == nil)
        #expect(MarineStrength.gustCaution(gustKmh: nil, windKmh: kmh(5)) == nil)
        #expect(MarineStrength.gustCaution(gustKmh: kmh(40), windKmh: nil) == .gale)
        for s in MarineStrength.allCases {
            #expect(!s.gustName.localizedCaseInsensitiveContains("safe"))
        }
        #expect(MarineStrength.gale.gustName == "Gale-force gusts")
    }

    /// The lead's audit case: the windy Saturday trip, a calm mean wind with gusts to 34 kt.
    @Test func calmLevelNeverStandsAloneBesideStrongGusts() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let launch = try #require(ISO8601DateFormatter().date(from: "2026-12-05T18:00:00Z"))
        let trip = d.hours(at: d.published).filter { $0.time >= launch && $0.time <= launch.addingTimeInterval(8 * 3600) }
        let wind = trip.compactMap(\.wind).max()
        let gust = trip.compactMap(\.gust).max()
        #expect(MarineStrength(kmh: wind) == .lightToModerate)
        #expect(MarineStrength.gustCaution(gustKmh: gust, windKmh: wind) == .gale)
        // Every hour and day in the file: strong or worse gusts above the wind level always carry a caution.
        let days = MarineDay.group(d.hours(at: d.published), zone: area.zone)
        let pairs = d.hours(at: d.published).map { ($0.wind, $0.gust) } + days.map { ($0.highWind, $0.highGust) }
        for (w, g) in pairs {
            guard let gl = MarineStrength(kmh: g), gl >= .strong, gl > (MarineStrength(kmh: w) ?? .lightToModerate) else { continue }
            #expect(MarineStrength.gustCaution(gustKmh: g, windKmh: w) == gl)
        }
    }

    @Test func chartMarkersSitOnTheirHours() {
        let start = Date(timeIntervalSince1970: 0)
        // Column 20 wide after a 30 gutter: hour 0 is centred at 40, hour 4 at 120, 2:30 in at 90.
        #expect(MarineWindChart.markerX(start, start: start, column: 20, gutter: 30, right: 200) == 40)
        #expect(MarineWindChart.markerX(start.addingTimeInterval(4 * 3600), start: start, column: 20, gutter: 30, right: 200) == 120)
        #expect(MarineWindChart.markerX(start.addingTimeInterval(2.5 * 3600), start: start, column: 20, gutter: 30, right: 200) == 90)
        // Kept inside the plot.
        #expect(MarineWindChart.markerX(start.addingTimeInterval(-3 * 3600), start: start, column: 20, gutter: 30, right: 200) == 30)
        #expect(MarineWindChart.markerX(start.addingTimeInterval(20 * 3600), start: start, column: 20, gutter: 30, right: 200) == 200)
    }

    /// One area today; the title turns into a picker once a second verified area is added.
    @Test func areaPickerIsReadyForMoreAreas() {
        #expect(CoastalArea.all == [.douglasChannel])
        #expect(CoastalArea.withID("douglas-channel") == .douglasChannel)
        #expect(CoastalArea.withID("unknown") == nil)
        #expect(!MarineScreen.offersPicker(CoastalArea.all))
        #expect(MarineScreen.offersPicker([.douglasChannel, .douglasChannel]))
        #expect(Set(CoastalArea.all.map(\.id)).count == CoastalArea.all.count)
    }

    @Test func tripStartsOnTheNextWholeHour() throws {
        let iso = ISO8601DateFormatter()
        #expect(MarineTripDefaults.launch(now: try #require(iso.date(from: "2026-12-03T21:22:47Z"))) == iso.date(from: "2026-12-03T22:00:00Z"))
        #expect(MarineTripDefaults.launch(now: try #require(iso.date(from: "2026-12-03T22:00:00Z"))) == iso.date(from: "2026-12-03T22:00:00Z"))
    }

    /// The grey banner never reads as an all-clear.
    @Test func notCheckedLineNamesTheProblem() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let b = try #require(d.official)
        let line = MarineWarning.notCheckedLine(b, now: b.checked.addingTimeInterval(5401), zone: area.zone)
        #expect(line.contains(String(localized: "not checked")) || line.hasPrefix("Marine warnings not checked"))
        #expect(MarineWarning.notCheckedLine(nil, now: b.checked, zone: area.zone) == String(localized: "Marine warnings not checked"))
        for text in [line, MarineWarning.notCheckedLine(nil, now: b.checked, zone: area.zone)] {
            #expect(!text.lowercased().contains("no warning") && !text.lowercased().contains("safe"))
        }
    }

    /// As on Weather (#68): a verified check with nothing listed shows no warning card;
    /// a listed warning or a stale, incomplete or missing check always shows it.
    @Test func emptyVerifiedWarningCheckIsHidden() throws {
        let d = try MarineForecast.decode(MarineFixture.data(), for: area)
        let b = try #require(d.official)
        #expect(b.events.isEmpty && b.complete)
        #expect(!MarineWarning.isShown(b, now: b.checked))
        #expect(MarineWarning.isShown(b, now: b.checked.addingTimeInterval(5401)))
        #expect(MarineWarning.isShown(nil, now: b.checked))
        let incomplete = try MarineForecast.decode(MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]; o["complete"] = false; root["official"] = o
        }, for: area)
        #expect(MarineWarning.isShown(incomplete.official, now: b.checked))
        let warned = try MarineForecast.decode(MarineFixture.changed { root in
            var o = root["official"] as! [String: Any]
            o["events"] = [["location": "Douglas Channel", "name": "SAMPLE gale warning", "status": "IN EFFECT"]]
            root["official"] = o
        }, for: area)
        #expect(MarineWarning.isShown(warned.official, now: b.checked))
    }

    /// Only public sources: no business links in the app or the published credits.
    @Test func linksArePublicSourcesOnly() throws {
        #expect(!MarineLinks.allowed(URL(string: "https://kitimatlodge.com/index.php/tours")!))
        #expect(MarineModelCredit.linkTitle == "Open-Meteo.com")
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

#if os(iOS)
/// The fifth tab (owner, 3 Dec 2026): Weather, Radar, Consensus, Marine, Places.
@MainActor
struct MarineTabTests {
    @Test func marineIsTheFourthOfFiveTabs() {
        #expect(ContentView.TabID.allCases == [.weather, .radar, .consensus, .marine, .places])
        #expect(ContentView.TabID(rawValue: "marine") == .marine)
    }
}
#endif

extension MarineTests {
    @Test func exhaustMarineRetries() async {
        actor Counter {
            var count = 0
            func fail() throws -> Data { count += 1; throw URLError(.timedOut) }
        }
        let counter = Counter()
        let store = MarineStore(directory: .temporaryDirectory, retryPause: .zero) { _ in try await counter.fail() }
        _ = await store.load(.douglasChannel)
        #expect(await counter.count == 4)
    }
}
