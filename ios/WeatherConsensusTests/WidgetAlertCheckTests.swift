import Foundation
import Testing
@testable import WeatherConsensus

/// Owner decision (3 Dec 2026): when the ECCC alerts check is not complete, recent and verified, the widgets match the
/// app. A warning still in effect in the last saved place file stays, with a marker that the check is incomplete; with
/// nothing in effect the widget says "not checked" where there is room and never anything that reads as an all-clear.
/// Inline and Circular have no room for that and say nothing about alerts. Expired events are never shown. A complete,
/// recent, verified check behaves as before. SAMPLE events on a real fixture.
@MainActor
struct WidgetAlertCheckTests {
    /// Home Screen sizes (desktop sizes on Mac, which has no Lock Screen families).
    private var home: [ForecastLayout] {
        #if os(macOS)
        [.small, .medium, .large, .portrait, .extraLarge]
        #else
        [.small, .medium, .large, .portrait]
        #endif
    }

    private func entry(_ layout: ForecastLayout, _ file: PlaceForecast, at date: Date? = nil) -> WidgetForecast {
        WidgetForecast(layout: layout, forecast: file, place: WidgetPlace(id: file.place.id, name: file.place.name),
                       preferences: .init(), date: date ?? file.issuedAt)
    }

    private func event(_ t: Date, type: String = "warning", minutes: Double = 240) -> EcccAlerts.Event {
        EcccAlerts.Event(type: type, priority: "high", colour: "orange", description: "SAMPLE - ORANGE WARNING - SNOWFALL",
                         issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(minutes * 60), url: nil)
    }

    private func alerts(_ events: [EcccAlerts.Event], checked: Date?, verified: Bool = true, stale: Bool = false,
                        problem: String? = nil, bad: Int = 0) -> EcccAlerts {
        EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
                   pageURL: nil, checkedAt: checked, staleAfterMinutes: 90, events: events, fileStale: stale,
                   checkVerified: verified, checkProblem: problem, unreadableEvents: bad)
    }

    /// Every alert word a family can show: the note and the Inline line (the other families show the event verbatim).
    private func words(_ e: WidgetForecast) -> [String] { (e.checkNote?.all ?? []) + [e.inlineText] }

    /// The wording a size leads with: the app's title on the Home Screen, the short form on the Lock Screen.
    private func shown(_ e: WidgetForecast) -> String? { home.contains(e.layout) ? e.checkNote?.full : e.checkNote?.short }

    private func expectNoAllClear(_ e: WidgetForecast) {
        for text in words(e) {
            for phrase in ["No Environment Canada alerts", "No alerts", "no alerts", "All clear", "all clear", "Checked:"] {
                #expect(!text.contains(phrase), "\(e.layout): \(text)")
            }
        }
    }

    // MARK: a warning with an unverified or stale check

    @Test func unverifiedCheckShowsTheWarningWithTheMarker() throws {
        var f = try BlendFixture.forecast()
        let t = f.issuedAt
        let warning = event(t)
        for block in [alerts([warning], checked: t, verified: false, problem: "receipt_mismatch"),
                      alerts([warning], checked: t, bad: 1),
                      alerts([warning], checked: t, verified: false, stale: true, problem: "older_file")] {
            f.alerts = block
            for layout in ForecastLayout.allCases {
                let e = entry(layout, f)
                #expect(e.alert == warning, "\(layout)")
                #expect(e.route == WidgetRoute(placeID: f.place.id))
                #expect(e.route?.url?.query == nil)
                #expect(e.condition == nil)
                #expect(shown(e) == (home.contains(layout) ? "Alerts check incomplete" : "Check incomplete"), "\(layout)")
                #expect(e.checkNote?.compact == "Alerts check incomplete")
                expectNoAllClear(e)
            }
            #if os(iOS)
            let line = entry(.inline, f).inlineText
            let warningAt = try #require(line.range(of: "SAMPLE - ORANGE WARNING - SNOWFALL"))
            let markerAt = try #require(line.range(of: "Check incomplete"))
            #expect(warningAt.upperBound <= markerAt.lowerBound)   // the warning first
            #endif
        }
    }

    @Test func staleCheckShowsTheWarningWithTheMarker() throws {
        var f = try BlendFixture.forecast()
        let t = f.issuedAt
        let later = t.addingTimeInterval(91 * 60)   // past the 90-minute threshold on the phone's clock
        let warning = event(t)
        f.alerts = alerts([warning], checked: t)
        let zone = try #require(TimeZone(identifier: "America/Vancouver"))
        let since = "Alerts not checked since " + AlertText.time(t, now: later, timeZone: zone)
        for layout in ForecastLayout.allCases {
            let e = entry(layout, f, at: later)
            #expect(e.alert == warning, "\(layout)")
            #expect(e.route == WidgetRoute(placeID: f.place.id))
            #expect(e.route?.url?.query == nil)
            #expect(shown(e) == (home.contains(layout) ? since : "Not checked"), "\(layout)")
            #expect(e.checkNote?.compact == "Alerts not checked")
            expectNoAllClear(e)
        }
        #if os(iOS)
        #expect(entry(.inline, f, at: later).inlineText.hasSuffix("SAMPLE - ORANGE WARNING - SNOWFALL · Not checked"))
        #endif
        f.alerts = alerts([warning], checked: nil, verified: false)   // never checked
        #expect(entry(.small, f).alert == warning)
        #expect(entry(.small, f).checkNote?.full == "Alerts not checked yet")
        #if os(iOS)
        #expect(entry(.circular, f).checkNote?.short == "Not checked")
        #endif
    }

    // MARK: nothing in effect with an unverified or stale check

    @Test func unverifiedCheckWithNoEventsNeverReadsAsAllClear() throws {
        var f = try BlendFixture.forecast()
        let t = f.issuedAt
        for (block, at) in [(alerts([], checked: t, verified: false, problem: "receipt_mismatch"), t),
                            (alerts([], checked: t, verified: false, stale: true), t),
                            (alerts([], checked: t), t.addingTimeInterval(91 * 60)),
                            (alerts([], checked: nil, verified: false), t),
                            (EcccAlerts.unreadable, t)] {
            f.alerts = block
            var g = f
            g.alerts = nil
            for layout in ForecastLayout.allCases {
                let e = entry(layout, f, at: at)
                #expect(e.alert == nil)
                #expect(e.route == WidgetRoute(placeID: f.place.id))
                #expect(e.route?.url?.query == nil)
                expectNoAllClear(e)
                if layout.noRoomForCheckNote {
                    #expect(e.checkNote == nil, "\(layout)")   // no room: nothing about alerts
                    #expect(e.inlineText == entry(layout, g, at: at).inlineText)
                } else {
                    let note = try #require(shown(e), "\(layout)")
                    #expect(note.hasPrefix(home.contains(layout) ? "Alerts not checked" : "Not checked")
                            || note.hasSuffix("incomplete"), "\(layout): \(note)")
                }
                if home.contains(layout) { #expect(e.condition == nil) }   // the note takes the alert's place
            }
        }
    }

    // MARK: expired events

    @Test func expiredEventsAreNeverShown() throws {
        var f = try BlendFixture.forecast()
        let t = f.issuedAt
        let expired = event(t, minutes: -1)
        let ended = event(t, type: "ended")
        for (block, at) in [(alerts([expired, ended], checked: t), t),
                            (alerts([expired, ended], checked: t, verified: false, problem: "receipt_mismatch"), t),
                            (alerts([expired, ended], checked: t, bad: 1), t),
                            (alerts([event(t, minutes: 60)], checked: t), t.addingTimeInterval(91 * 60))] {
            f.alerts = block
            for layout in ForecastLayout.allCases {
                let e = entry(layout, f, at: at)
                #expect(e.alert == nil, "\(layout)")
                #expect(e.route == WidgetRoute(placeID: f.place.id))
                #expect(e.route?.url?.query == nil)
                #expect(!e.inlineText.contains("SAMPLE"))
                expectNoAllClear(e)
            }
        }
    }

    // MARK: the verified case is unchanged

    @Test func verifiedRecentCheckIsUnchanged() throws {
        var f = try BlendFixture.forecast()
        let t = f.issuedAt
        let warning = event(t)
        f.alerts = alerts([warning], checked: t)
        for layout in ForecastLayout.allCases {
            let e = entry(layout, f)
            #expect(e.alert == warning)
            #expect(e.checkNote == nil)
            #expect(e.route == WidgetRoute(placeID: f.place.id))
            #expect(e.route?.url?.query == nil)
        }
        #if os(iOS)
        let inline = entry(.inline, f)
        #expect(inline.inlineText == inline.age + " · SAMPLE - ORANGE WARNING - SNOWFALL")
        #endif
        // Nothing in effect after a good check: no alert words at all (widgets never show an all-clear).
        f.alerts = alerts([], checked: t)
        var g = f
        g.alerts = nil
        for layout in ForecastLayout.allCases {
            let e = entry(layout, f)
            #expect(e.alert == nil && e.checkNote == nil)
            #expect(e.inlineText == entry(layout, g).inlineText)
            #expect(e.condition == entry(layout, g).condition)
            expectNoAllClear(e)
        }
    }

    // MARK: to-do #99 widget skew, file freshness and colour priority (R1.1, R1.4, R1.6)

    @Test func widgetAllowsClockSkewUpToLimitAndRejectsBeyond() throws {
        let f = try BlendFixture.forecast()
        let date = f.issuedAt
        let withinSkew = alerts([], checked: date.addingTimeInterval(EcccAlerts.futureSkewSeconds))
        #expect(WidgetForecast.isCheckGood(withinSkew, at: date))
        let pastSkew = alerts([], checked: date.addingTimeInterval(EcccAlerts.futureSkewSeconds + 1))
        #expect(!WidgetForecast.isCheckGood(pastSkew, at: date))

        let skewedEvent = EcccAlerts.Event(
            type: "warning", priority: "high", colour: "orange", description: "SAMPLE - ORANGE WARNING - SNOWFALL",
            issuedAt: date.addingTimeInterval(EcccAlerts.futureSkewSeconds),
            expiresAt: date.addingTimeInterval(3600), url: nil
        )
        let skewedBlock = alerts([skewedEvent], checked: date)
        #expect(WidgetForecast.warning(skewedBlock, at: date) == skewedEvent)

        let tooFutureEvent = EcccAlerts.Event(
            type: "warning", priority: "high", colour: "orange", description: "SAMPLE - ORANGE WARNING - SNOWFALL",
            issuedAt: date.addingTimeInterval(EcccAlerts.futureSkewSeconds + 1),
            expiresAt: date.addingTimeInterval(3600), url: nil
        )
        #expect(WidgetForecast.warning(alerts([tooFutureEvent], checked: date), at: date) == nil)

        // Missing or stale file_sent_at makes the widget check not good.
        let missingFileSent = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: date, fileSentAt: nil, staleAfterMinutes: 90, events: []
        )
        #expect(!WidgetForecast.isCheckGood(missingFileSent, at: date))
        let oldFileSent = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: date,
            fileSentAt: date.addingTimeInterval(-TimeInterval(EcccAlerts.fileMaxAgeMinutes * 60 + 1)),
            staleAfterMinutes: 90, events: []
        )
        #expect(!WidgetForecast.isCheckGood(oldFileSent, at: date))
    }

    @Test func widgetRanksNonWarningAlertsByColourSeverity() throws {
        let f = try BlendFixture.forecast()
        let t = f.issuedAt
        func make(_ type: String, _ colour: String?, _ desc: String) -> EcccAlerts.Event {
            EcccAlerts.Event(type: type, priority: "medium", colour: colour, description: desc,
                             issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(3600), url: nil)
        }
        let otherStatement = make("statement", nil, "SAMPLE - SPECIAL WEATHER STATEMENT")
        let yellowStatement = make("statement", "yellow", "SAMPLE - YELLOW STATEMENT - WEATHER")
        let orangeAdvisory = make("advisory", "orange", "SAMPLE - ORANGE ADVISORY - FOG")
        let redWatch = make("watch", "red", "SAMPLE - RED WATCH - STORM")
        let yellowWarning = make("warning", "yellow", "SAMPLE - YELLOW WARNING - WIND")
        let redWarning = make("warning", "red", "SAMPLE - RED WARNING - WIND")

        #expect(WidgetForecast.warning(alerts([otherStatement, yellowStatement, orangeAdvisory, redWatch], checked: t), at: t) == redWatch)
        #expect(WidgetForecast.warning(alerts([otherStatement, yellowStatement, orangeAdvisory], checked: t), at: t) == orangeAdvisory)
        #expect(WidgetForecast.warning(alerts([otherStatement, yellowStatement], checked: t), at: t) == yellowStatement)
        #expect(WidgetForecast.warning(alerts([redWatch, yellowWarning], checked: t), at: t) == yellowWarning)
        #expect(WidgetForecast.warning(alerts([yellowWarning, redWarning], checked: t), at: t) == redWarning)
    }
}
