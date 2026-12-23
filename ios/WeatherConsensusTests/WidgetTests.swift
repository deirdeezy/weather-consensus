import Foundation
import SwiftUI
import Testing
@testable import WeatherConsensus

@MainActor
struct WidgetTests {
    private func entry(_ layout: ForecastLayout, _ file: PlaceForecast, at date: Date? = nil,
                       units: WidgetPreferences = .init()) -> WidgetForecast {
        WidgetForecast(layout: layout, forecast: file, place: WidgetPlace(id: file.place.id, name: file.place.name),
                       preferences: units, date: date ?? file.issuedAt)
    }

    // Sample issues either side of 06 UTC, on the night of December 4 in Vancouver.
    @Test(arguments: ["05:59", "06:00", "06:30", "06:59", "07:00", "07:30"])
    func localMidnightRollsDailyRows(utc: String) throws {
        let now = try Date("2026-12-05T" + utc + ":00Z", strategy: .iso8601)
        let rolled = utc >= "06:00"
        let afterMidnight = utc >= "07:00"
        let issue = rolled ? 5 : 4
        var object = try Fixture.jsonObject()
        object["issue_date"] = String(format: "2026-12-%02d", issue)
        object["issued_at"] = rolled ? "2026-12-05T06:00:00Z" : "2026-12-05T05:00:00Z"
        object["today"] = ["date": object["issue_date"]!, "high": 30, "low": 20]
        var days = try #require(object["days"] as? [[String: Any]])
        for index in days.indices {
            days[index]["date"] = String(format: "2026-12-%02d", issue + index + 1)
        }
        object["days"] = days
        let f = try ForecastDecoder.decode(Fixture.encode(object))
        let e = entry(.portrait, f, at: now)
        let first = afterMidnight ? 6 : 5
        #expect(e.days.map(\.id.day) == Array(first..<(first + 14)))
        let rows = f.upcomingDays(at: now)
        #expect(rows == e.days.map(\.day))
        try #require(rows.count == 14)
        let headings = rows.prefix(3).map { ValueText.dayHeading($0.date, at: now, in: f.place.timeZone) }
        #expect(headings == [String(localized: "Tomorrow"), ValueText.weekday(rows[1].date), ValueText.weekday(rows[2].date)])
        let localDate = try #require(LocalDate(afterMidnight ? "2026-12-05" : "2026-12-04"))
        #expect(ValueText.dayHeading(localDate, at: now, in: f.place.timeZone) == String(localized: "Today"))
        #expect(f.localToday(at: now)?.date == (rolled && !afterMidnight ? nil : localDate))
        #expect(e.high == (rolled && !afterMidnight ? nil : 30))
        if !rolled {
            // The widget can hold this same pre-rollover file until after local midnight.
            for time in ["06:30", "07:00"] {
                let later = try Date("2026-12-05T" + time + ":00Z", strategy: .iso8601)
                let cached = entry(.portrait, f, at: later)
                let pastMidnight = time == "07:00"
                #expect(cached.days.first?.day == f.days[pastMidnight ? 1 : 0])
                #expect(cached.high == (pastMidnight ? f.days.first?.high : 30))
            }
        }
        if rolled && !afterMidnight {
            #expect(e.days.first?.day.high == 30)
            #expect(e.days.first?.certainty == nil)
            #expect(e.days.first?.issueValuesBeta == true)
            #expect(rows.first?.precipChance == nil)
            for block in [nil, ["date": "2026-12-04", "high": 99] as [String: Any]?] {
                object["today"] = block
                let missing = try ForecastDecoder.decode(Fixture.encode(object))
                let row = try #require(missing.upcomingDays(at: now).first)
                #expect(row.date == rows.first?.date)
                #expect(!row.hasDailyValues)
                let label = DayRowText.issueDateLabel(row, heading: headings[0], units: .metric, beta: false)
                #expect(label == "Tomorrow, \(ValueText.dayMonth(row.date)). Not available yet")
                #expect(row.certainty == nil && row.weights.isEmpty)
            }
            #expect(e.days.dropFirst().first?.day == f.days.first)
            let midnight = try Date("2026-12-05T07:00:00Z", strategy: .iso8601)
            #expect(WidgetSchedule.dates(f, from: now).contains(midnight))
        }
    }

    @Test func eachFamilyUsesItsOwnHorizonAndHonestyRules() throws {
        let f = try BlendFixture.forecast()
        var cases: [(ForecastLayout, Int, Int)] = [(.small, 0, 0), (.medium, 0, 0), (.large, 3, 0), (.portrait, 14, 0)]
        #if os(macOS)
        cases.append((.extraLarge, 14, 0))
        #else
        cases += [(.inline, 0, 0), (.circular, 0, 0), (.rectangular, 0, 0)]
        #endif
        #expect(Set(cases.map { $0.0 }) == Set(ForecastLayout.allCases))
        for (layout, days, hours) in cases {
            let e = entry(layout, f)
            #expect(e.days.count == days)
            #expect(e.hours.count == hours)
            #expect(!e.hourlyBeta)
            #expect(e.weights.isEmpty)
            #expect(e.skyAndPhaseBeta == (days > 0))
            #expect(e.dayParts.count == (layout.showsDayParts ? 4 : 0))
            #expect(e.days.allSatisfy { $0.id > f.issueDate })
            #expect(e.age.contains("ago"))
            #expect(layout.linkedCredit == (!layout.accessory && layout != .small))
            #expect(e.currentBeta == !layout.accessory)
            #expect((e.condition == nil) == layout.accessory)
            #expect(e.current == (layout.accessory ? f.now?.stationValues?.temp : f.now?.temp))
            #expect(e.high == (layout.accessory ? f.now?.highSoFar : f.today?.high))
            #expect(e.extremaSoFar == layout.accessory)
            #expect(e.wetCall == nil)
            // the file's days start after today, so the hero ring (today's Certainty only) is hidden
            #expect(e.todayCertainty == nil)
            #expect(e.todayCertaintyTier == nil)
            #expect(e.modelCount == FooterText.modelCount(f))
        }
    }

    @Test func everyFamilyShowsActiveAlertsAndRoutesOnlyToPlace() throws {
        var f = try BlendFixture.forecast()
        let t = f.issuedAt
        let end = t.addingTimeInterval(15 * 60)
        let event = EcccAlerts.Event(type: "warning", priority: "high", colour: "orange",
                                     description: "SAMPLE - ORANGE WARNING - SNOWFALL", issuedAt: t, expiresAt: end, url: nil)
        let advisory = EcccAlerts.Event(type: "advisory", priority: "medium", colour: "yellow",
                                        description: "SAMPLE - YELLOW ADVISORY - FOG", issuedAt: t, expiresAt: end, url: nil)
        func alerts(_ events: [EcccAlerts.Event], verified: Bool = true, stale: Bool = false, bad: Int = 0) -> EcccAlerts {
            EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
                       pageURL: nil, checkedAt: t, staleAfterMinutes: 10, events: events, fileStale: stale,
                       checkVerified: verified, unreadableEvents: bad)
        }
        for layout in ForecastLayout.allCases {
            f.alerts = alerts([advisory, event])
            let e = entry(layout, f)
            #expect(e.alert == event)
            #expect(e.alerts == [event, advisory])
            #expect(e.alert?.level == .orange)
            #expect((e.condition == nil) == layout.accessory)
            let url = try #require(e.route?.url)
            #expect(url.query == nil)
            #expect(WidgetRoute(url) == WidgetRoute(placeID: "kitimat"))
            #expect(entry(layout, f, at: end).alert == nil)
            #expect(entry(layout, f, at: t.addingTimeInterval(-EcccAlerts.futureSkewSeconds)).alert == event)
            #expect(entry(layout, f, at: t.addingTimeInterval(-(EcccAlerts.futureSkewSeconds + 1))).alert == nil)
            #expect(entry(layout, f, at: end).alerts.isEmpty)
            // An unverified or stale check keeps an active warning with a marker since 3 Dec 2026
            // (WidgetAlertCheckTests); with nothing readable in effect no alert is shown.
            for block in [nil, alerts([]), alerts([], verified: false), EcccAlerts.unreadable] {
                f.alerts = block
                let hidden = entry(layout, f)
                #expect(hidden.alert == nil)
                #expect(hidden.alerts.isEmpty)
                #expect(hidden.route == WidgetRoute(placeID: "kitimat"))
                #expect(hidden.route?.url?.query == nil)
            }
        }
        f.alerts = alerts([event])
        let dates = WidgetSchedule.dates(f, from: t)
        #expect(dates.contains(end))
        #expect(dates.contains(t.addingTimeInterval(601)))
        #expect(WidgetRoute(URL(string: "weatherconsensus://forecast/a/b")!) == nil)
        let legacy = try #require(URL(string: "weatherconsensus://forecast/kitimat?alert=SAMPLE-WARNING"))
        #expect(WidgetRoute(legacy) == WidgetRoute(placeID: "kitimat"))
        #expect(AlertsSection.isShown(try #require(f.alerts), now: t))
    }

    @Test func noStationPlacesSuppressEvenAccidentalCertainty() throws {
        var object = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        var place = try #require(object["place"] as? [String: Any])
        for id in ["lakelse-lake"] {  // Terrace has stations since to-do #71, MK Bay Marina since 23 Dec 2026
            place["id"] = id
            object["place"] = place
            let f = try ForecastDecoder.decode(Fixture.encode(object))
            // Since to-do #58 the decoder refuses the file's Certainty at these places; the widget rule stays as a guard.
            #expect(f.days.allSatisfy { $0.certainty == nil })
            #expect(f.days.contains { !$0.weights.isEmpty })
            for layout in ForecastLayout.allCases {
                let e = entry(layout, f)
                #expect(e.todayCertainty == nil)
                #expect(e.days.allSatisfy { $0.certainty == nil })
                #expect(e.weights.isEmpty) // No "High blend" bar either (audit of #61).
            }
        }
    }

    /// Terrace today (no station reading, today block or hourly data until to-do #75): no dashes anywhere. The small,
    /// medium and Lock Screen widgets lead with the next day.
    @Test func placeWithNothingNowShowsNoDashes() throws {
        var object = try Fixture.townBlendObject()
        for key in ["now", "today", "hourly", "blocks"] { object.removeValue(forKey: key) }
        let f = try ForecastDecoder.decode(Fixture.encode(object))
        var cases: [(ForecastLayout, Int)] = [(.small, 1), (.medium, 1), (.large, 3), (.portrait, 14)]
        #if os(macOS)
        cases.append((.extraLarge, 14))
        #else
        cases += [(.inline, 1), (.circular, 1), (.rectangular, 1)]
        #endif
        #expect(Set(cases.map { $0.0 }) == Set(ForecastLayout.allCases))
        for (layout, days) in cases {
            let e = entry(layout, f)
            #expect(!e.hasNow)
            #expect(e.hours.isEmpty)
            #expect(e.dayParts.isEmpty)
            #expect(e.days.count == days)
            #expect(e.leadDay?.id == e.days.first?.id)
            #expect(!e.inlineText.contains(e.temp(nil)))
        }
        // A place with right-now values keeps its usual layout.
        let full = try BlendFixture.forecast()
        #expect(entry(.large, full).days.count == 3)
        #expect(entry(.small, full).days.isEmpty)
        #expect(entry(.small, full).leadDay == nil)
    }

    @Test func largeStatsHeroDetailsDayPartsAndWaterScale() throws {
        let f = try BlendFixture.forecast()
        let e = entry(.large, f)
        let hero = try #require(e.heroDetailLine)
        #expect(hero.contains("Feels "))
        #expect(hero.contains("H "))
        #expect(hero.contains("L "))
        let wind = try #require(e.windText)
        #expect(wind.contains("gusts"))
        #expect(e.rain24hText != nil)
        let sun = try #require(e.sunText)
        #expect(sun.hasPrefix("Sunset ") || sun.hasPrefix("Sunrise "))
        #expect(e.dayParts.count == 4)
        #expect(WidgetForecast.extraAlertsText(2) == "+2 more")

        // Tile water fill uses DayPartLook.fillFraction (square-root scale, full at 40 mm).
        #expect(WidgetFace.tileWaterHeight(amount: 0, tileHeight: 70) == 0)
        #expect(WidgetFace.tileWaterHeight(amount: 0.2, tileHeight: 70) == 3)
        let h10 = WidgetFace.tileWaterHeight(amount: 10, tileHeight: 100)
        let h40 = WidgetFace.tileWaterHeight(amount: 40, tileHeight: 100)
        #expect(abs(h10 - 24) < 0.01)
        #expect(abs(h40 - 48) < 0.01)
        #expect(WidgetFace.tileWaterHeight(amount: 80, tileHeight: 100) == h40)

        for text in [hero, wind, e.rain24hText ?? "", sun] {
            #expect(UnitSpacingTests.offenders(in: text).isEmpty, "\(text)")
        }
    }

    /// No reading now but today's high and low known (a station gap): the Lock Screen names the place without a dash
    /// in the temperature's place (Mac redesign review, 4 Dec 2026).
    @Test func noReadingNowButTodayKnownShowsNoDash() throws {
        var object = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        for key in ["now", "hourly", "blocks"] { object.removeValue(forKey: key) }
        let f = try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
        for layout in ForecastLayout.allCases {
            let e = entry(layout, f)
            #expect(e.current == nil && e.hasNow, "\(layout)")
            #expect(e.nameAndNow == e.name)
            // The placeholder is the range's own en dash, so look for it where the temperature would be.
            #expect(!e.inlineText.contains(e.name + " " + e.temp(nil)), "\(layout): \(e.inlineText)")
            #expect(e.inlineText.hasSuffix("\(e.name) · \(e.temp(e.low))–\(e.temp(e.high))\(e.extremaSoFar ? " obs." : "")"))
        }
        let full = entry(.small, try BlendFixture.forecast())
        #expect(full.nameAndNow == "\(full.name) \(full.temp(full.current))")
    }

    /// Terrace (to-do #71): Certainty on the widgets only on the days the file scores.
    @Test func townBlendShowsCertaintyOnlyOnScoredDays() throws {
        let f = try ForecastDecoder.decode(Fixture.encode(Fixture.townBlendObject()))
        #expect(f.place.hasStation && f.place.isTownBlend)
        #expect(f.days.filter { $0.day <= 7 }.allSatisfy { $0.certainty != nil })
        #expect(f.days.filter { $0.day > 7 }.allSatisfy { $0.certainty == nil && !$0.highScored })
        for layout in ForecastLayout.allCases {
            let e = entry(layout, f)
            for (shown, day) in zip(e.days, f.days.filter({ $0.date >= e.days.first?.day.date ?? $0.date })) {
                #expect(shown.certainty == day.certainty)
            }
        }
    }

    @Test func ageUnitsAndPublishBoundary() throws {
        let f = try BlendFixture.forecast()
        var prefs = WidgetPreferences()
        prefs.temperature = "fahrenheit"
        for layout in ForecastLayout.allCases {
            let e = entry(layout, f, units: prefs)
            #expect(e.temp(e.current) == ValueText.shortTemperature(e.current, in: .fahrenheit))
            #expect(entry(layout, f, at: f.issuedAt.addingTimeInterval(6 * 3600 + 1)).age.contains("Stale"))
        }
        var obj = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        obj["stale"] = true
        let flagged = try ForecastDecoder.decode(Fixture.encode(obj))
        for layout in ForecastLayout.allCases {
            #expect(entry(layout, flagged).age.contains("Stale"))
        }
        let dates = WidgetSchedule.dates(f, from: f.issuedAt)
        let staleAt = min(f.freshDataAt ?? f.issuedAt, f.issuedAt).addingTimeInterval(6 * 3600 + 1)
        #expect(dates.contains(staleAt))
        let publish = WidgetSchedule.reload(after: f.issuedAt)
        #expect(publish > f.issuedAt && publish <= f.issuedAt.addingTimeInterval(3600))
        #expect(WidgetSchedule.reload(after: publish) == publish.addingTimeInterval(3600))
    }

    @Test func activeWarningSchedulesWidgetReloadWithin15MinutesAndFetches() throws {
        var f = try BlendFixture.forecast()
        // Pick a time 20 minutes past the hour so the regular publish slot (minute 15 of next hour) is 55 minutes away.
        let now = try Date("2026-12-14T05:20:00Z", strategy: .iso8601)
        let regular = WidgetSchedule.reload(after: now)
        #expect(regular.timeIntervalSince(now) == 55 * 60)

        // Without an active warning, uses the regular hourly reload boundary.
        f.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
                              pageURL: nil, checkedAt: now, staleAfterMinutes: 90, events: [])
        #expect(WidgetSchedule.reload(for: f, after: now) == regular)
        #expect(!WidgetSchedule.hasActiveWarning(f, at: now))

        // With an active warning, asks WidgetKit to reload within 15 minutes and fetches even between scheduled slots.
        let warning = EcccAlerts.Event(type: "warning", priority: "urgent", colour: "yellow",
                                       description: "SAMPLE - YELLOW WARNING - SNOWFALL",
                                       issuedAt: now.addingTimeInterval(-60),
                                       expiresAt: now.addingTimeInterval(3600), url: nil)
        f.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
                              pageURL: nil, checkedAt: now, staleAfterMinutes: 90, events: [warning])
        let fast = WidgetSchedule.reload(for: f, after: now)
        #expect(fast == now.addingTimeInterval(15 * 60))
        #expect(fast.timeIntervalSince(now) <= 15 * 60)
        #expect(WidgetSchedule.hasActiveWarning(f, at: now))
        #expect(WidgetSchedule.shouldFetch(f, at: now))

        // If the regular publish slot is sooner than 15 minutes away (e.g., minute 10 -> minute 15), keep the sooner slot.
        let nearSlot = try Date("2026-12-14T05:10:00Z", strategy: .iso8601)
        #expect(WidgetSchedule.reload(for: f, after: nearSlot) == nearSlot.addingTimeInterval(5 * 60))
    }


    #if os(iOS)
    @Test func lockScreenWetCallAndExtremaNeedEvidenceForThisDate() throws {
        var obj = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        var today = try #require(obj["today"] as? [String: Any])
        let f = try BlendFixture.forecast()
        for (mm, call) in [(0.0, "Dry"), (1.2, "Wet")] {
            // SAMPLE verification states on a real fixture.
            today["precip_mm"] = mm
            today["verified"] = true
            obj["today"] = today
            let verified = try ForecastDecoder.decode(Fixture.encode(obj))
            #expect(entry(.rectangular, verified).wetCall == call)
            #expect(entry(.rectangular, verified).high == verified.today?.high)
            #expect(entry(.rectangular, verified, at: f.issuedAt.addingTimeInterval(86400)).wetCall == nil)
            today["verified"] = false
            today["low_from"] = "forecast"
            today["high_from"] = "forecast"
            obj["today"] = today
            obj["now"] = NSNull()
            let unverified = try ForecastDecoder.decode(Fixture.encode(obj))
            let lock = entry(.rectangular, unverified)
            #expect(lock.wetCall == nil && lock.high == nil && lock.low == nil && lock.current == nil)
            #expect(entry(.small, unverified).currentBeta)
        }
    }

    #endif

    @Test func betaSnowSplitAndMissingCertainty() throws {
        var obj = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        var days = try #require(obj["days"] as? [[String: Any]])
        // SAMPLE mixed-phase row with no Certainty.
        days[0]["condition"] = "mixed"
        days[0]["snow_share"] = 0.5
        days[0]["precip_mm"] = 4
        days[0]["certainty"] = NSNull()
        obj["days"] = days
        let f = try ForecastDecoder.decode(Fixture.encode(obj))
        for layout in ForecastLayout.allCases where layout.days > 0 {
            let e = entry(layout, f)
            let d = try #require(e.days.first)
            let amount = DayRowText.amount(d.day, unit: .millimetres)
            #expect(amount.snowText == "≈2\u{00a0}cm")
            #expect(amount.text == "2\u{00a0}mm")
            #expect(e.skyAndPhaseBeta && d.certainty == nil)
            #expect(!amount.text.contains(" "))
        }
    }

    @Test func sunnyBreaksWidgetDayRowSpoken() throws {
        var obj = try #require(JSONSerialization.jsonObject(with: BlendFixture.data()) as? [String: Any])
        var days = try #require(obj["days"] as? [[String: Any]])
        days[0]["condition"] = "cloudy"
        days[0]["sky_breaks"] = true
        obj["days"] = days
        let f = try ForecastDecoder.decode(Fixture.encode(obj))
        let e = entry(.portrait, f)
        let d = try #require(e.days.first)
        #expect(e.dayRowSpoken(d).contains("Cloudy with sunny breaks"))
    }

    @Test func competingAppAndWidgetWritesConvergeOnNewestIssue() async throws {
        let store = makeTemporaryStore()
        let pairs = try (0..<12).map { i in
            let data = try Fixture.data(issuedHoursLater: i)
            return (data, try ForecastDecoder.decode(data))
        }
        try await withThrowingTaskGroup(of: Void.self) { group in
            for (data, f) in pairs.reversed() {
                group.addTask {
                    _ = try ForecastStore(directory: store.directory).accept(data, forecast: f)
                }
            }
            try await group.waitForAll()
        }
        let latest = try #require(pairs.last)
        #expect(store.savedData(placeID: "kitimat") == latest.0)
        let loader = ForecastLoader(store: store, didSave: { Issue.record("Unexpected reload for an older issue") }) { _ in
            pairs[0].0
        }
        let kept = await loader.load(placeID: "kitimat")
        #expect(kept.origin == .savedCopy && kept.forecast == latest.1)
    }

    @Test func infoGlyphStateStaleFlagAndVoiceOverLabels() throws {
        let kitimat = try BlendFixture.forecast()
        let terrace = try ForecastDecoder.decode(Fixture.encode(Fixture.townBlendObject()))
        let lake = try ForecastDecoder.decode(AlertSafetyFixture.data())

        // Station places (Kitimat, Terrace) get the white info glyph; no-station places get the soft red glyph.
        for layout in ForecastLayout.allCases {
            let k = entry(layout, kitimat)
            #expect(!k.consensusOnly)
            #expect(k.placeSpoken == "Kitimat")
            #expect(!k.isStale)
            #expect(entry(layout, kitimat, at: kitimat.issuedAt.addingTimeInterval(6 * 3600 + 1)).isStale)

            let t = entry(layout, terrace)
            #expect(!t.consensusOnly)
            #expect(t.placeSpoken == "Terrace")

            let l = entry(layout, lake)
            #expect(l.consensusOnly)
            #expect(l.placeSpoken == "Lakelse Lake, No local weather station")
        }

        // Unavailable face has no freshness and never claims stale or consensusOnly.
        let unavailable = WidgetForecast(layout: .small, forecast: nil, place: .kitimat, preferences: .init(), date: kitimat.issuedAt)
        #expect(unavailable.freshness == nil && !unavailable.isStale && !unavailable.consensusOnly)
        #expect(unavailable.age == "Age unavailable")
    }

    @Test func dayPartSpokenNightFlagTempCurveAndWidgetPrecipMarks() throws {
        let f = try BlendFixture.forecast()
        let e = entry(.large, f)
        #expect(e.dayParts.count == 4)
        for part in e.dayParts {
            #expect(e.nightDayParts.contains(part.id) == part.isNight(at: f.place))
        }

        let start = try Date("2026-12-01T12:00:00Z", strategy: .iso8601)
        let wetHours = (0..<6).map { i in
            ForecastHour(time: start.addingTimeInterval(Double(i) * 3600), hours: 1,
                         condition: .rain, temp: 5, feelsLike: nil, precipChance: 75, precipMM: 1.0, windKMH: nil, cloudPct: 90)
        }
        let wetPart = DayPart(id: "wet", slot: 2, hours: wetHours)
        let wetSpoken = e.dayPartSpoken(wetPart)
        #expect(wetSpoken.contains("Afternoon"))
        #expect(wetSpoken.contains("Light rain"))
        #expect(wetSpoken.contains("chance 75%"))

        // Missing chance is omitted from the tile's VoiceOver label.
        let noChanceHours = (0..<6).map { i in
            ForecastHour(time: start.addingTimeInterval(Double(i) * 3600), hours: 1,
                         condition: .cloudy, temp: 2, feelsLike: nil, precipChance: nil, precipMM: 0, windKMH: nil, cloudPct: 85)
        }
        let noChancePart = DayPart(id: "dry", slot: 0, hours: noChanceHours)
        let noChanceSpoken = e.dayPartSpoken(noChancePart)
        #expect(noChanceSpoken.contains("Cloudy"))
        #expect(!noChanceSpoken.contains("chance"))

        // Shared temperature curve maths: warmer part sits higher (smaller y).
        let parts = [noChancePart, wetPart]
        let pts = DayPartLook.tempPoints(for: parts, rowWidth: 312, gap: 5, top: 55, bottom: 75)
        #expect(pts.count == 2)
        #expect(pts[1].y < pts[0].y)
        #expect(abs(pts[0].x - 76.75) < 0.01)
        #expect(!DayPartLook.tempCurvePath(through: pts).isEmpty)
        #expect(DayPartLook.tempCurvePath(through: Array(pts.prefix(1))).isEmpty)
        #expect(DayPartLook.tempPoints(for: [], rowWidth: 312, gap: 5, top: 55, bottom: 75).isEmpty)

        // Scaled PrecipLook marks produce falling streaks inside a compact 110 pt widget tile.
        let tileHeight = 110.0
        let water = Double(WidgetFace.tileWaterHeight(amount: 6.0, tileHeight: tileHeight))
        let surface = tileHeight - water
        let marks = PrecipLook.marks(slot: 2, total: 6.0, snow: false, width: 74, surface: surface,
                                     top: 44, sizeScale: 0.65)
        #expect(!marks.isEmpty)
        #expect(marks.allSatisfy { $0.y >= 44 && $0.y + $0.size <= surface })
    }

    @Test func newWidgetStringsAreInStringCatalog() throws {
        let url = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appending(path: "WeatherConsensus/Localizable.xcstrings")
        let catalog = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let keys = Set(try #require(catalog["strings"] as? [String: Any]).keys)
        for key in ["Stale", "No local weather station", "chance %@"] {
            #expect(keys.contains(key), "Missing catalog string: \(key)")
        }
    }

    // MARK: Look H (WIDGETH)

    @Test func lookHPaintingNamePerSizeAndTime() {
        for layout in ForecastLayout.allCases {
            for time in SkyTime.allCases {
                let period = (time == .night || time == .dusk) ? "night" : "day"
                for weather in SkyWeather.allCases {
                    let style = SkyStyle(time: time, weather: weather)
                    let name = WidgetSkyLook.paintingName(for: style, layout: layout)
                    if layout.accessory {
                        #expect(name == nil, "Lock Screen \(layout) must stay system-tinted with no painting")
                    } else {
                        let shape = layout.usesWidePainting ? "wide" : "tall"
                        let expected = "blue-\(period)-\(weather.rawValue)-\(shape)"
                        #expect(name == expected, "\(layout) \(time) \(weather)")
                        #expect(WidgetSkyLook.hasBundledPainting(named: expected), "Missing asset \(expected)")
                    }
                }
            }
        }
        // Explicitly verify size-to-shape mapping.
        let sample = SkyStyle(time: .day, weather: .partly)
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .small) == "blue-day-partly-cloudy-tall")
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .medium) == "blue-day-partly-cloudy-wide")
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .large) == "blue-day-partly-cloudy-wide")
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .portrait) == "blue-day-partly-cloudy-tall")
        #if os(macOS)
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .extraLarge) == "blue-day-partly-cloudy-wide")
        #else
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .inline) == nil)
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .circular) == nil)
        #expect(WidgetSkyLook.paintingName(for: sample, layout: .rectangular) == nil)
        #endif
    }

    @Test func lookHFallbackGradientWhenNoPainting() {
        let dayNoWeather = SkyStyle(time: .day, weather: nil)
        let nightNoWeather = SkyStyle(time: .night, weather: nil)
        let brightDay = SkyStyle(time: .day, weather: .clear)

        for layout in ForecastLayout.allCases {
            #expect(WidgetSkyLook.drawsBackground(for: layout) == !layout.accessory)
            if layout.accessory {
                #expect(!WidgetSkyLook.usesFallback(for: dayNoWeather, layout: layout))
                #expect(!WidgetSkyLook.usesFallback(for: brightDay, layout: layout, imageExists: { _ in false }))
            } else {
                #expect(WidgetSkyLook.paintingName(for: dayNoWeather, layout: layout) == nil)
                #expect(WidgetSkyLook.paintingName(for: nightNoWeather, layout: layout) == nil)
                #expect(WidgetSkyLook.usesFallback(for: dayNoWeather, layout: layout))
                #expect(WidgetSkyLook.usesFallback(for: nightNoWeather, layout: layout))
                // Missing asset name falls back to the Look H gradient.
                #expect(WidgetSkyLook.usesFallback(for: brightDay, layout: layout, imageExists: { _ in false }))
                // Present asset uses the painting, not the fallback.
                #expect(!WidgetSkyLook.usesFallback(for: brightDay, layout: layout, imageExists: { _ in true }))
            }
        }

        // Exact Look H fallback gradient stops (day and night).
        let dayStops = WidgetSkyLook.fallbackStops(night: false)
        #expect(dayStops.map(\.color) == [RGB(0x3B7BD6), RGB(0x1C4E9F), CedarSkyTheme.navy])
        #expect(dayStops.map(\.location) == [0, 0.55, 1])

        let nightStops = WidgetSkyLook.fallbackStops(night: true)
        #expect(nightStops.map(\.color) == [RGB(0x14295A), RGB(0x0A1736), CedarSkyTheme.navyDeep])
        #expect(nightStops.map(\.location) == [0, 0.55, 1])
    }

    @Test func lookHColoursScrimContrastAndRings() {
        #expect(WidgetSkyLook.cardNavy == RGB(0x081A3A))
        #expect(WidgetSkyLook.accent == RGB(0x3D8BFF))

        let dayTheme = CedarSkyTheme(night: false)
        #expect(dayTheme.ring(.high) == RGB(0x2BD3E0))
        #expect(dayTheme.ring(.medium) == RGB(0xF5C242))
        #expect(dayTheme.ring(.low) == RGB(0xF26B5B))

        // On the brightest painting pixel (pure white sun/cloud peak), the navy scrim keeps white text >= 4.5:1.
        let brightPeak = WidgetSkyLook.scrimSeen(over: Palette.white, night: false, inBrightHighlight: true)
        #expect(Palette.white.contrast(with: brightPeak) >= 4.5, "Day peak contrast: \(Palette.white.contrast(with: brightPeak))")

        // Secondary ink (white 72%) and accent (#3D8BFF) keep >= 4.5:1 on navy #081A3A cards.
        let secondaryOnNavy = Palette.white.over(WidgetSkyLook.cardNavy, alpha: 0.72)
        #expect(secondaryOnNavy.contrast(with: WidgetSkyLook.cardNavy) >= 4.5)
        #expect(WidgetSkyLook.accent.contrast(with: WidgetSkyLook.cardNavy) >= 4.5)
    }

    @Test func noCedarGreenOrForbiddenTokensInWidgetCode() throws {
        let iosRoot = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
        let widgetFolders = ["WidgetShared", "WeatherWidget"]
        let files = try widgetFolders.flatMap { folder in
            try #require(FileManager.default.enumerator(at: iosRoot.appending(path: folder), includingPropertiesForKeys: nil))
                .compactMap { $0 as? URL }
                .filter { $0.pathExtension == "swift" }
        }
        #expect(files.count >= 4)

        let forbiddenHex = ["0x0e3132", "0x06383c", "0x072021", "0x12393a", "0x0b2b2c", "0x1a5253", "0x3dd68c"]
        let forbiddenTokens = [
            "DayPartLook.pill",
            "WidgetGlass",
            "CardFill",
            "Palette.tierHigh",
            "Palette.tierMedium",
            "Palette.tierLow",
            "Palette.tierText",
            "SkyView(",
            "\"mappin",
            "\u{2014}",
        ]
        let stringLiteral = try Regex(#""(?:[^"\\]|\\.)*""#)
        let blendWord = try Regex(#"\bblend(s|ed|ing)?\b"#).ignoresCase()

        for file in files {
            let source = try String(contentsOf: file, encoding: .utf8)
            let lower = source.lowercased()
            for hex in forbiddenHex {
                #expect(!lower.contains(hex), "\(file.lastPathComponent) contains cedar green hex \(hex)")
            }
            for token in forbiddenTokens {
                #expect(!source.contains(token), "\(file.lastPathComponent) contains forbidden token \(token)")
            }
            for (index, line) in source.split(separator: "\n", omittingEmptySubsequences: false).enumerated() {
                if line.trimmingCharacters(in: .whitespaces).hasPrefix("//") { continue }
                for match in line.matches(of: stringLiteral) {
                    let literal = String(line[match.range])
                    #expect(literal.firstMatch(of: blendWord) == nil,
                            "\(file.lastPathComponent):\(index + 1) uses 'blend' in string literal: \(literal)")
                }
            }
        }
    }
}
