import Foundation
import Testing
@testable import WeatherConsensus

/// To-do #58, outside review 2 (30 Nov 2026, findings 6 and 9 to 11): what the screen says matches the data.
/// Run on any device time zone: every time below is checked against the place's zone, and the places use two zones
/// (Vancouver and Tokyo), so a label made on the device's clock cannot pass both.
@MainActor
struct DisplayTruthTests {
    static let vancouver = TimeZone(identifier: "America/Vancouver")!
    static let tokyo = TimeZone(identifier: "Asia/Tokyo")!
    /// 8 Mar 2026 08:00 UTC, midnight PST. Vancouver's clocks went forward at 10:00 UTC (2 AM PST became 3 AM PDT), its
    /// last change: the system's time zone data has British Columbia on UTC-7 all year from November 2026.
    static let dstMidnight = Date(timeIntervalSince1970: 1_772_956_800)
    static let fixedPST = TimeZone(secondsFromGMT: -8 * 3600)!

    private func hour(_ i: Int, mm: Double?, chance: Int? = 0, from start: Date = Date(timeIntervalSince1970: 1_796_306_400),
                      condition: WeatherCondition? = .cloudy) -> ForecastHour {
        ForecastHour(time: start.addingTimeInterval(Double(i) * 3600), hours: 1, condition: condition, temp: 2,
                     feelsLike: nil, precipChance: chance, precipMM: mm, windKMH: 5, cloudPct: 80)
    }

    private func place(_ zone: String) -> PlaceForecast.Place {
        .init(id: "test", name: "Test", lat: 54, lon: -128.6, elevationM: nil, timezone: zone, truthStation: nil, consensusOnly: true)
    }

    private func day(precip: Double?) -> PlaceForecast.Day {
        .init(day: 1, date: LocalDate("2026-12-04")!, high: 3, low: -1, precipMM: precip, precipChance: nil,
              certainty: nil, tier: nil, weights: [])
    }

    private func entry(_ layout: ForecastLayout, _ file: PlaceForecast) -> WidgetForecast {
        WidgetForecast(layout: layout, forecast: file, place: WidgetPlace(id: file.place.id, name: file.place.name),
                       preferences: .init(), date: file.issuedAt)
    }

    // MARK: 1. Missing rain never reads as "Dry"

    @Test func oneHourOrAMissingAmountNeverSaysDryForTwelveHours() throws {
        // One hour of data: no claim about the next 12.
        #expect(DaySummary.sentence([hour(0, mm: 0)], unit: .millimetres, timeZone: .gmt) == nil)
        // Twelve hours with one amount or one chance missing: unknown, so no sentence.
        var gap = (0..<12).map { hour($0, mm: 0) }
        gap[5] = hour(5, mm: nil)
        #expect(DaySummary.sentence(gap, unit: .millimetres, timeZone: .gmt) == nil)
        gap[5] = hour(5, mm: 0, chance: nil)
        #expect(DaySummary.sentence(gap, unit: .millimetres, timeZone: .gmt) == nil)
        // Twelve known dry hours still say so.
        let dry = try #require(DaySummary.sentence((0..<12).map { hour($0, mm: 0) }, unit: .millimetres, timeZone: .gmt))
        #expect(dry.hasPrefix("Dry for the next 12 hours"))
        // After a wet spell, "Then dry" only when the hours after it are known.
        let wetThenUnknown = (0..<12).map { $0 < 2 ? hour($0, mm: 1.2, chance: 80, condition: .rain) : hour($0, mm: nil, chance: nil) }
        let spell = try #require(DaySummary.sentence(wetThenUnknown, unit: .millimetres, timeZone: .gmt))
        #expect(!spell.localizedLowercase.contains("dry"))
    }

    @Test func missingAmountsAreUnknownInPartsRibbonDayRowsAndWidgets() throws {
        // Next 24 hours: a part with a missing amount has no total, so it cannot read "Dry".
        let parts = DayPart.split([hour(0, mm: nil), hour(1, mm: 0)], timeZone: .gmt)
        #expect(parts.first?.total == nil)
        #expect(DayPart.split([hour(0, mm: 0), hour(1, mm: 0)], timeZone: .gmt).first?.total == 0)
        // Rain ribbon: hours with no amount are not a dry stretch and get no "Dry" mark.
        #expect(RibbonText.band(hour(0, mm: nil)) == .unknown)
        #expect(RibbonText.dryMarks([.unknown, .unknown, .unknown]).isEmpty)
        #expect(RibbonText.dryMarks([.none, .unknown, .none]).isEmpty)
        // Day rows, the plain model average, widgets and the Mac app share DayRowText: a null amount is a dash
        // with no drop and no "Dry".
        let missing = DayRowText.amount(day(precip: nil), unit: .millimetres)
        #expect(missing.kind == .unknown && missing.text == ValueText.missing)
        #expect(DayRowText.amount(day(precip: 0), unit: .millimetres).kind == .dry)
        #expect(ValueText.rowPrecipitation(nil) == ValueText.missing)
        // Rectangular widget: no wet or dry call from a missing total.
        var object = try JSONSerialization.jsonObject(with: BlendFixture.data()) as! [String: Any]
        var today = try #require(object["today"] as? [String: Any])
        today["verified"] = true
        today["precip_mm"] = NSNull()
        object["today"] = today
        let f = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(entry(.large, f).days.allSatisfy { DayRowText.amount($0.day, unit: .millimetres).text != "" })
        #if os(iOS)
        #expect(entry(.rectangular, f).wetCall == nil)
        #endif
    }

    // MARK: 2. Times on the place's clock

    @Test func hourLabelsUseThePlaceZoneAcrossTheDSTChange() {
        // Midnight, 1 AM PST, then 3 AM and 4 AM PDT at Vancouver: no 2 AM that night.
        let hours = (0..<4).map { hour($0, mm: 0, from: Self.dstMidnight) }
        let labels = hours.map { HourlyText.time($0, timeZone: Self.vancouver) }
        let expected = hours.map { $0.time.formatted(Date.FormatStyle(timeZone: Self.vancouver).hour()) }
        #expect(labels == expected)
        #expect(labels[1] == HourlyText.time(hours[1], timeZone: Self.fixedPST))
        #expect(labels[2] != HourlyText.time(hours[2], timeZone: Self.fixedPST))   // 3 AM, not 2 AM: the clock went forward
        #expect(labels[0] != HourlyText.time(hours[0], timeZone: Self.tokyo))
        // Spoken labels and the ribbon summary follow the same clock.
        #expect(HourlyText.spoken(hours[0], night: true, unit: .celsius, timeZone: Self.vancouver).hasPrefix(labels[0]))
        let wet = (0..<4).map { hour($0, mm: 1, chance: 80, from: Self.dstMidnight, condition: .rain) }
        #expect(RibbonText.spell(wet, unit: .millimetres, timeZone: Self.vancouver).hasPrefix(labels[0] + " to " + labels[3]))
        // The summary's end time is the place's too.
        let sentence = DaySummary.sentence((0..<12).map { hour($0, mm: $0 == 0 ? 1 : 0, chance: $0 == 0 ? 80 : 0,
                                                                 from: Self.dstMidnight, condition: $0 == 0 ? .rain : .cloudy) },
                                           unit: .millimetres, timeZone: Self.vancouver)
        #expect(sentence?.contains(" to \(labels[1]),") == true)
    }

    @Test func hourlyDaysSplitAtThePlacesMidnight() {
        // 23:00 and 00:00 at the place: two day groups, whatever the device's zone.
        for zone in ["America/Vancouver", "Asia/Tokyo"] {
            let tz = TimeZone(identifier: zone)!
            var calendar = Calendar(identifier: .gregorian)
            calendar.timeZone = tz
            let midnight = calendar.startOfDay(for: Self.dstMidnight.addingTimeInterval(86_400))
            let pair = [hour(-1, mm: 0, from: midnight), hour(0, mm: 0, from: midnight)]
            let groups = HourlyText.groups(pair, place: place(zone), now: midnight.addingTimeInterval(-3600))
            #expect(groups.count == 2)
            #expect(HourlyText.shortTitle(groups[0], place: place(zone), now: midnight.addingTimeInterval(-3600)) == "Today")
            #expect(HourlyText.shortTitle(groups[1], place: place(zone), now: midnight.addingTimeInterval(-3600)) == "Tomorrow")
        }
    }

    @Test func widgetHoursAndAlertTimesUseThePlaceZone() throws {
        var object = try JSONSerialization.jsonObject(with: BlendFixture.data()) as! [String: Any]
        var p = try #require(object["place"] as? [String: Any])
        p["timezone"] = "Asia/Tokyo"
        object["place"] = p
        let f = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(entry(.large, f).zone == Self.tokyo)
        #expect(f.place.timeZone == Self.tokyo)
    }

    // MARK: 3. Footer count

    @Test func footerCountsEachModelInTheFileOnce() throws {
        let kitimat = try Fixture.forecast()
        #expect(FooterText.modelCount(kitimat) == 9)          // nine models plus the normal
        let lakelse = try ForecastDecoder.decode(AlertSafetyFixture.data())
        #expect(FooterText.modelCount(lakelse) == 9)
        for id in ["terrace", "mk-bay-marina"] {
            var object = try JSONSerialization.jsonObject(with: AlertSafetyFixture.data()) as! [String: Any]
            var p = try #require(object["place"] as? [String: Any])
            p["id"] = id
            object["place"] = p
            let f = try ForecastDecoder.decode(Fixture.encode(object))
            #expect(FooterText.modelCount(f) == 9)
            #expect(entry(.medium, f).modelCount == 9)
        }
        // A source listed twice counts once.
        var twice = try Fixture.jsonObject()
        var sources = try #require(twice["sources"] as? [[String: Any]])
        sources.append(sources[0])
        twice["sources"] = sources
        let doubled = try ForecastDecoder.decode(Fixture.encode(twice))
        #expect(FooterText.modelCount(doubled) == 9)
        #expect(entry(.medium, doubled).modelCount == 9)
        // A model with weight that the list left out still counts.
        var short = try Fixture.jsonObject()
        short["sources"] = (try #require(short["sources"] as? [[String: Any]])).filter { $0["id"] as? String != "jma_seamless" }
        let missing = try ForecastDecoder.decode(Fixture.encode(short))
        #expect(FooterText.modelCount(missing) == 9)
        #expect(entry(.medium, missing).modelCount == 9)
    }

    // MARK: 4. Beta on every unverified value

    @Test func nowCardMarksBlendFeelsLikeAndTodayBeta() throws {
        let f = try BlendFixture.forecast()
        let obs = try #require(f.now)
        let marks = NowText.betaMarks(obs, today: f.today)
        #expect(marks.blend == obs.isBlended)
        #expect(obs.isBlended)
        #expect(marks.feelsLike == (FeelsLike.from(temp: obs.temp, windKMH: obs.windKMH, dewPoint: obs.dewPoint) != nil))
        #expect(marks.today == (f.today != nil && f.today?.verified != true))
        let single = try NowFixture.observation()
        #expect(!NowText.betaMarks(single, today: nil).blend)
    }

    @Test func modelAveragesAreBetaOnEveryHomeAndDesktopWidget() throws {
        let lakelse = try ForecastDecoder.decode(AlertSafetyFixture.data())
        for layout in ForecastLayout.allCases where !layout.accessory {
            let e = entry(layout, lakelse)
            #expect(e.modelAverageBeta)
            if e.current != nil || e.high != nil || e.low != nil { #expect(e.currentBeta) }
        }
        let kitimat = try BlendFixture.forecast()
        #expect(!entry(.large, kitimat).modelAverageBeta)
    }

    @Test func dayConditionsCarryBeta() throws {
        let f = try BlendFixture.forecast()
        #expect(DayRowText.conditionsAreBeta(f.days) == f.days.contains { $0.condition != nil })
        #expect(!DayRowText.conditionsAreBeta([day(precip: 1)]))
    }

    // MARK: 5. No Certainty without a station

    @Test func noStationPlacesRefuseCertaintyFromTheFile() throws {
        let kitimat = try Fixture.forecast()
        #expect(kitimat.days.contains { $0.certainty != nil })
        #expect(!kitimat.place.consensusOnly)
        var cases: [[String: Any]] = []
        for id in ["lakelse-lake"] {  // Terrace has stations since to-do #71, MK Bay Marina since 23 Dec 2026
            var object = try Fixture.jsonObject()
            var p = object["place"] as! [String: Any]
            p["id"] = id
            object["place"] = p
            cases.append(object)
        }
        var noStation = try Fixture.jsonObject()
        var p = noStation["place"] as! [String: Any]
        p["truth_station"] = NSNull()
        noStation["place"] = p
        cases.append(noStation)
        var flagged = try Fixture.jsonObject()
        p = flagged["place"] as! [String: Any]
        p["consensus_only"] = true
        flagged["place"] = p
        cases.append(flagged)
        for object in cases {
            let f = try ForecastDecoder.decode(Fixture.encode(object))
            #expect(f.days.allSatisfy { $0.certainty == nil && $0.tier == nil && $0.certaintyTier == nil })
            #expect(f.place.consensusOnly)
            #expect(!f.place.hasStation)
        }
    }

    /// Terrace (to-do #71): a station place, Certainty only where the file marks the high as scored; a file that
    /// gives Certainty on an unscored day anyway is refused; the empty rings get their own words, never "no station".
    @Test func townBlendShowsCertaintyOnlyOnScoredDays() throws {
        var object = try Fixture.townBlendObject()
        var days = object["days"] as! [[String: Any]]
        days[9]["certainty"] = 80; days[9]["tier"] = "High"  // a stray number on day 10
        object["days"] = days
        let f = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(!f.place.consensusOnly && f.place.isTownBlend)
        #expect(f.place.truthStation?.townCorrection?.id == "E300350")
        #expect(f.days.filter { $0.day <= 7 }.allSatisfy { $0.certainty != nil && $0.highScored })
        #expect(f.days.filter { $0.day > 7 }.allSatisfy { $0.certainty == nil && $0.tier == nil })
        #expect(DayRowText.lastScoredDay(f) == 7)
        #expect(CertaintyText.ringLabel(f.days[9], noStation: false) == CertaintyText.notScoredSpoken)
        #expect(!PlaceForecast.Place.noStationIDs.contains("terrace"))
        #expect(!PlaceForecast.Place.noStationIDs.contains("mk-bay-marina") && PlaceForecast.Place.noStationIDs.contains("lakelse-lake"))
        #expect(f.place.nearestStationPlace() == nil)
        // Kitimat's file has no scored field: every day as before.
        let kitimat = try Fixture.forecast()
        #expect(DayRowText.lastScoredDay(kitimat) == nil && kitimat.days.allSatisfy(\.highScored))
    }
}
