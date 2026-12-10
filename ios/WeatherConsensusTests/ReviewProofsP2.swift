import Foundation
import Testing
@testable import WeatherConsensus

/// Proof tests for unconfirmed high and medium safety review findings (R1, R2, R4).
/// Each test fails if the finding is real and passes if it is not.
@MainActor
struct ReviewProofsP2 {
    private let now = ISO8601DateFormatter().date(from: "2026-11-30T18:20:00Z")!

    private func alertsBlock(events: [Any] = [], checkedAt: String = "2026-11-30T18:15:00Z",
                             fileSentAt: String = "2026-11-30T18:00:00Z", staleAfterMinutes: Int = 90,
                             stale: Bool = false, verified: Bool = true,
                             problem: Any = NSNull()) -> [String: Any] {
        [
            "source": EcccAlerts.eccc,
            "credit": EcccAlerts.ecccCredit,
            "licence_url": "https://eccc-msc.github.io/open-data/licence/readme_en/",
            "product": "public city page alerts",
            "site": "s0000756",
            "site_name": "Kitimat",
            "page_url": "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
            "checked_at": checkedAt,
            "file_sent_at": fileSentAt,
            "stale_after_minutes": staleAfterMinutes,
            "stale": stale,
            "check_verified": verified,
            "check_problem": problem,
            "note": "SAMPLE",
            "events": events,
            "ended": [] as [Any]
        ]
    }

    private func decodeForecast(alerts: Any) throws -> PlaceForecast {
        var object = try Fixture.jsonObject()
        object["alerts"] = alerts
        return try ForecastDecoder.decode(Fixture.encode(object))
    }

    // MARK: R1: Weather warnings and alerts

    /// R1.1 (high): A recent checked_at with a 4-hour-old file_sent_at must be treated as stale,
    /// not as a fresh all-clear.
    @Test func test_R1_1_stale_file_sent_at_not_all_clear() throws {
        let block = alertsBlock(checkedAt: "2026-11-30T18:15:00Z", fileSentAt: "2026-11-30T14:00:00Z")
        let alerts = try #require(try decodeForecast(alerts: block).alerts)
        #expect(alerts.isStale(now: now))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    /// R1.3 (high): An explicit `"alerts": null` in a published place file must not decode to nil
    /// and render the same blank state as a verified all-clear.
    @Test func test_R1_3_explicit_null_alerts_not_silent_all_clear() throws {
        let forecast = try decodeForecast(alerts: NSNull())
        let alerts = try #require(forecast.alerts)
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    /// R1.4 (medium): Future checked_at, non-positive stale_after_minutes, non-nil check_problem,
    /// and whitespace-only event descriptions must not be treated as a good check.
    @Test func test_R1_4_future_checked_at_bad_threshold_and_blank_event_rejected() {
        let future = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: now.addingTimeInterval(3600), staleAfterMinutes: 90, events: []
        )
        #expect(future.isStale(now: now))
        #expect(!future.isCheckGood(now: now))

        let zeroThreshold = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: now, staleAfterMinutes: 0, events: []
        )
        #expect(!zeroThreshold.isCheckGood(now: now))

        let withProblem = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: now, staleAfterMinutes: 90, events: [],
            fileStale: false, checkVerified: true, checkProblem: "clock_skew"
        )
        #expect(!withProblem.isCheckGood(now: now))

        let blankEvent = EcccAlerts.Event(
            type: "warning", priority: "high", colour: "orange", description: "   ",
            issuedAt: now.addingTimeInterval(-600), expiresAt: now.addingTimeInterval(3600), url: nil
        )
        let withBlank = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: now, staleAfterMinutes: 90, events: [blankEvent]
        )
        #expect(withBlank.active(now: now).isEmpty)
        #expect(!withBlank.isCheckGood(now: now))
    }

    /// R1.5 (medium): One malformed field in an active alert object must not drop the warning's
    /// readable description while still marking the check incomplete.
    @Test func test_R1_5_malformed_event_field_preserves_warning() throws {
        let event: [String: Any] = [
            "type": "warning",
            "priority": "high",
            "colour": "red",
            "description": "SAMPLE - RED WARNING - WIND",
            "issued_at": "30 Nov 2026 3:15 PM",   // lead 10 Dec: unreadable time (fractional seconds decode fine)
            "expires_at": "2026-12-01T06:00:00Z",
            "url": "https://weather.gc.ca/warnings/report_e.html?bcrm30"
        ]
        let alerts = try #require(try decodeForecast(alerts: alertsBlock(events: [event])).alerts)
        let descriptions = alerts.active(now: now).compactMap(\.description)
        #expect(descriptions.contains("SAMPLE - RED WARNING - WIND"))
        #expect(AlertsSection.showsNotChecked(alerts, now: now))
    }

    /// R1.6 (medium): WidgetForecast.warning must not hide an active warning on slight clock skew
    /// (issuedAt slightly ahead of date) and must rank non-warning alerts by colour level.
    @Test func test_R1_6_widget_warning_clock_skew_and_colour_priority() {
        let checkTime = now
        let widgetDate = checkTime.addingTimeInterval(2)
        let skewedWarning = EcccAlerts.Event(
            type: "warning", priority: "high", colour: "orange", description: "SAMPLE - ORANGE WARNING - SNOWFALL",
            issuedAt: checkTime.addingTimeInterval(5), expiresAt: checkTime.addingTimeInterval(3600), url: nil
        )
        let skewedAlerts = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: checkTime, staleAfterMinutes: 90, events: [skewedWarning]
        )
        #expect(WidgetForecast.warning(skewedAlerts, at: widgetDate)?.description == skewedWarning.description)

        let yellowStatement = EcccAlerts.Event(
            type: "statement", priority: "low", colour: "yellow", description: "SAMPLE - YELLOW STATEMENT - WEATHER",
            issuedAt: checkTime.addingTimeInterval(-600), expiresAt: checkTime.addingTimeInterval(3600), url: nil
        )
        let redWatch = EcccAlerts.Event(
            type: "watch", priority: "high", colour: "red", description: "SAMPLE - RED WATCH - STORM",
            issuedAt: checkTime.addingTimeInterval(-600), expiresAt: checkTime.addingTimeInterval(3600), url: nil
        )
        let nonWarningAlerts = EcccAlerts(
            source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil, siteName: "Kitimat",
            pageURL: nil, checkedAt: checkTime, staleAfterMinutes: 90, events: [yellowStatement, redWatch]
        )
        #expect(WidgetForecast.warning(nonWarningAlerts, at: widgetDate)?.colour == "red")
    }

    // MARK: R2: Marine safety

    /// R2.1 (high): When checked is recent and complete is true, but ECCC's feature updated time is
    /// over 12 hours old, notCheckedLine must not claim warnings were not checked since that recent time.
    @Test func test_R2_1_stale_feature_update_mislabelled_not_checked() throws {
        let data = try MarineFixture.changed { root in
            var official = root["official"] as! [String: Any]
            let checked = official["checked"] as! Double
            official["complete"] = true
            official["updated"] = checked - 13 * 3600
            official["events"] = [["location": "Douglas Channel", "name": "SAMPLE gale warning", "status": "IN EFFECT"]]
            root["official"] = official
        }
        let bulletin = try #require(MarineForecast.decode(data, for: .douglasChannel).official)
        let line = MarineWarning.notCheckedLine(bulletin, now: bulletin.checked.addingTimeInterval(300),
                                                zone: CoastalArea.douglasChannel.zone)
        #expect(!line.hasPrefix("Marine warnings not checked since"))
    }

    /// R2.4 (medium): MarineWind.peakKnots must not parse wave heights in metres as wind speed in knots.
    @Test func test_R2_4_peak_knots_ignores_wave_heights_in_metres() {
        #expect(MarineWind.peakKnots(in: ["Wind waves 2 to 3 metres."]) == nil)
    }

    /// R2.5 (high): MarineWind.peakKnots must read higher wind speeds stated in follow-up sentences
    /// that do not repeat the word "wind".
    @Test func test_R2_5_peak_knots_reads_later_wind_sentences() {
        let gale = ["Wind southwesterly 10 to 15 knots. Increasing to gale force 35 to 45 knots tonight."]
        #expect(MarineWind.peakKnots(in: gale) == 45)
        let lightThenStrong = ["Wind light. Becoming southeast 25 to 35 knots overnight."]
        #expect(MarineWind.peakKnots(in: lightThenStrong) == 35)
    }

    // MARK: R4: Privacy

    /// R4.2 (medium): Privacy policy text must disclose widget sharing/fetches and Marine downloads,
    /// and Settings must not claim places stay on the phone when network requests send them.
    @Test func test_R4_2_privacy_text_discloses_widgets_and_marine() {
        let body = PrivacyText.sections.flatMap(\.paragraphs).joined(separator: " ").lowercased()
        #expect(body.contains("widget"))
        #expect(body.contains("marine"))
        #expect(SettingsText.placesStay != "Your places stay on your phone")
    }

    /// R4.4 (medium): MarineStore must exclude its cached forecast files or folder from backups.
    @Test func test_R4_4_marine_store_excludes_cache_from_backup() async throws {
        let dir = URL.temporaryDirectory.appending(path: "MarineBackupTest-\(UUID().uuidString)",
                                                   directoryHint: .isDirectory)
        defer { try? FileManager.default.removeItem(at: dir) }
        let bytes = try MarineFixture.data()
        let store = MarineStore(directory: dir, retryPause: .zero) { _ in bytes }
        let result = await store.load(.douglasChannel)
        #expect(result.0 != nil && !result.cached)
        let dirExcluded = try dir.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true
        let fileURL = dir.appending(path: "douglas-channel.json", directoryHint: .notDirectory)
        let fileExcluded = try fileURL.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true
        #expect(dirExcluded || fileExcluded)
    }

    /// R4.5 (medium): Widget PrivacyInfo.xcprivacy must declare diagnostic data for its GitHub Pages
    /// fetches, and macOS app PrivacyInfo.xcprivacy must declare CoarseLocation now that point forecasts are enabled.
    @Test func test_R4_5_privacy_manifests_match_target_collection() throws {
        func collectedTypes(in bundle: Bundle) throws -> Set<String> {
            let url = try #require(bundle.url(forResource: "PrivacyInfo", withExtension: "xcprivacy"))
            let data = try Data(contentsOf: url)
            let plist = try #require(PropertyListSerialization.propertyList(from: data, options: [], format: nil) as? [String: Any])
            let items = plist["NSPrivacyCollectedDataTypes"] as? [[String: Any]] ?? []
            return Set(items.compactMap { $0["NSPrivacyCollectedDataType"] as? String })
        }

        let pluginsURL = try #require(Bundle.main.builtInPlugInsURL)
        #if os(macOS)
        let widgetURL = pluginsURL.appending(path: "MacWeatherWidget.appex")
        #else
        let widgetURL = pluginsURL.appending(path: "WeatherWidget.appex")
        #endif
        let widgetBundle = try #require(Bundle(url: widgetURL))
        let widgetTypes = try collectedTypes(in: widgetBundle)
        #expect(widgetTypes.contains("NSPrivacyCollectedDataTypeOtherDiagnosticData"))

        #if os(macOS)
        let macTypes = try collectedTypes(in: .main)
        #expect(macTypes.contains("NSPrivacyCollectedDataTypeCoarseLocation"))
        #endif
    }
}
