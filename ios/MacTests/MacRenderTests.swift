import AppKit
import SwiftUI
import XCTest
@testable import WeatherConsensus

@MainActor
final class MacRenderTests: XCTestCase {
    func testWindowContent() throws {
        let kitimat = ForecastScreenModel.previewFile("preview-blend-kitimat-2026-11-28T2010Z")
        let terrace = ForecastScreenModel.previewPlain()
        for model in [kitimat, terrace] {
            let f = try XCTUnwrap(model.forecast)
            let p = f.place
            let choice = ForecastChoice(name: p.name, placeID: p.id, latitude: p.lat, longitude: p.lon)
            let defaults = UserDefaults.preview
            let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults),
                                             model: model, defaults: defaults)
            for scheme in [ColorScheme.light, .dark] {
                let content = MacWindowContent(session: session, page: .constant(.weather))
                    .frame(width: 1120, height: 740)
                    .environment(\.nowOverride, f.issuedAt)
                    .environment(\.colorScheme, scheme)
                try attachWindow(content, scheme: scheme, name: "window-\(p.id)-\(scheme == .dark ? "dark" : "light")")
            }
            if model === kitimat {
                let content = MacWindowContent(session: session, page: .constant(.consensus))
                    .frame(width: 1120, height: 740)
                    .environment(\.nowOverride, f.issuedAt).environment(\.colorScheme, .dark)
                try attachWindow(content, scheme: .dark, name: "window-kitimat-consensus")
            }
        }
    }

    /// The Marine page in the window, light and dark, from the recorded Douglas Channel file (to-do #74).
    func testMarinePage() async throws {
        let bytes = try MarineFixture.data()
        let d = try MarineForecast.decode(bytes, for: .douglasChannel)
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let model = ForecastScreenModel.previewFile("preview-blend-kitimat-2026-11-28T2010Z")
        let f = try XCTUnwrap(model.forecast)
        let choice = ForecastChoice(name: f.place.name, placeID: f.place.id, latitude: f.place.lat, longitude: f.place.lon)
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults), model: model,
                                         defaults: defaults, marineStore: MarineStore(directory: dir) { _ in bytes })
        for scheme in [ColorScheme.light, .dark] {
            let content = MacWindowContent(session: session, page: .constant(.marine))
                .frame(width: 1120, height: 740)
                .environment(\.nowOverride, d.published)
                .environment(\.colorScheme, scheme)
            try await attachLoadedWindow(content, scheme: scheme, name: "window-marine-\(scheme == .dark ? "dark" : "light")")
        }
    }

    /// As `attachWindow`, after the page's own task has read its file.
    private func attachLoadedWindow(_ content: some View, scheme: ColorScheme, name: String, wait: Int = 700) async throws {
        let host = NSHostingView(rootView: content)
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1120, height: 740),
                              styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                              backing: .buffered, defer: false)
        window.title = "Cedar Sky"
        // As `.windowStyle(.hiddenTitleBar)` sets up the app's window: the sky under a clear title bar.
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.appearance = NSAppearance(named: scheme == .dark ? .darkAqua : .aqua)
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        try await Task.sleep(for: .milliseconds(wait))
        let frame = try XCTUnwrap(host.superview)
        frame.layoutSubtreeIfNeeded()
        frame.displayIfNeeded()
        let bitmap = try XCTUnwrap(frame.bitmapImageRepForCachingDisplay(in: frame.bounds))
        frame.cacheDisplay(in: frame.bounds, to: bitmap)
        let png = try XCTUnwrap(bitmap.representation(using: .png, properties: [:]))
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    // Native text fields, segmented controls and scroll views require an AppKit host. Capture the
    // actual window into a bitmap, then use ImageRenderer for the PNG at its original pixel size.
    private func attachWindow(_ content: some View, scheme: ColorScheme, name: String, height: CGFloat = 740) throws {
        let host = NSHostingView(rootView: content)
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1120, height: height),
                              styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
                              backing: .buffered, defer: false)
        window.title = "Cedar Sky"
        // As `.windowStyle(.hiddenTitleBar)` sets up the app's window: the sky under a clear title bar.
        window.titlebarAppearsTransparent = true
        window.titleVisibility = .hidden
        window.appearance = NSAppearance(named: scheme == .dark ? .darkAqua : .aqua)
        window.contentView = host
        let frame = try XCTUnwrap(host.superview)
        frame.layoutSubtreeIfNeeded()
        frame.displayIfNeeded()
        let bitmap = try XCTUnwrap(frame.bitmapImageRepForCachingDisplay(in: frame.bounds))
        frame.cacheDisplay(in: frame.bounds, to: bitmap)
        let cg = try XCTUnwrap(bitmap.cgImage)
        try attach(Image(decorative: cg, scale: 1), name: name, scale: 1)
    }

    /// To-do #93: the Agreement badges on the Next 24 hours and Hour by hour cards and the popup, from the SAMPLE file
    /// (real Kitimat file with made-up model values). Tall window so both cards show without scrolling.
    func testAgreementBadgesAndPopup() throws {
        let data = try AgreementFixture.data()
        let f = try ForecastDecoder.decode(data)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        let model = ForecastScreenModel(placeID: f.place.id, forecast: f,
                                        loader: ForecastLoader(store: store) { _ in data }, backtest: nil)
        let p = f.place
        let choice = ForecastChoice(name: p.name, placeID: p.id, latitude: p.lat, longitude: p.lon)
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults),
                                         model: model, defaults: defaults)
        let content = MacWindowContent(session: session, page: .constant(.weather))
            .frame(width: 1120, height: 1900)
            .environment(\.nowOverride, f.issuedAt)
            .environment(\.colorScheme, .dark)
        try attachWindow(content, scheme: .dark, name: "agreement-window-sample", height: 1900)

        let entry = try XCTUnwrap(f.hourlyStrip.first { $0.agreement != nil })
        let detail = try XCTUnwrap(Agreement.detail(entry, title: "Sat 1 AM", sources: f.sources))
        let popup = AgreementPopup(detail: detail, units: .metric)
            .environment(\.colorScheme, .dark)
        try attach(popup.background(Color(Palette.card)), name: "agreement-popup-sample", scale: 2)
    }

    /// SAMPLE rain, warning and source values: the consensus lines and logo beside Certainty, and the warning at its text's width.
    func testWarningAndConsensusLines() async throws {
        let sample = ForecastSample(night: true, rain: true, wide: true)
        let model = sample.model()
        let place = try XCTUnwrap(model.forecast).place
        let choice = ForecastChoice(name: place.name, placeID: place.id, latitude: place.lat, longitude: place.lon)
        let defaults = UserDefaults.preview
        let session = MacForecastSession(places: .preview(choice: choice), settings: .init(defaults: defaults),
                                         model: model, defaults: defaults)
        let content = MacWindowContent(session: session, page: .constant(.weather))
            .frame(width: 1120, height: 740)
            .environment(\.nowOverride, sample.clock)
            .environment(\.colorScheme, .dark)
        try await attachLoadedWindow(content, scheme: .dark, name: "warning-and-lines-sample", wait: 3500)
    }

    /// READBAR: Mac width 1120 window renders for (a) wind missing at night, (b) daytime with gusts,
    /// (c) inHg, inches, mph and Fahrenheit, and (d) first quarter moon.
    func testReadingsPanelMacScenarios() throws {
        let iso = ISO8601DateFormatter()
        let baseURL = try XCTUnwrap(Bundle.main.url(forResource: "preview-beta-kitimat-2026-11-28T0557Z", withExtension: "json"))
        let baseData = try Data(contentsOf: baseURL)

        func makeSession(nowISO: String, nowOverrides: [String: Any], hourWindKMH: Double?, hourWindDir: Double?,
                         units: UnitChoice) throws -> (MacForecastSession, Date) {
            var obj = try XCTUnwrap(JSONSerialization.jsonObject(with: baseData) as? [String: Any])
            let nowDate = try XCTUnwrap(iso.date(from: nowISO))
            obj["issued_at"] = nowISO
            obj["fresh_data_at"] = nowISO
            var nowBlock = (obj["now"] as? [String: Any]) ?? [:]
            nowBlock["observed_at"] = iso.string(from: nowDate.addingTimeInterval(-10 * 60))
            nowBlock["values_from"] = NSNull()
            for (k, v) in nowOverrides { nowBlock[k] = v }
            obj["now"] = nowBlock

            // Provide a forecast hour covering `nowDate`.
            let hourStart = Date(timeIntervalSince1970: floor(nowDate.timeIntervalSince1970 / 3600) * 3600)
            var times: [String] = []
            for i in 0..<24 { times.append(iso.string(from: hourStart.addingTimeInterval(Double(i) * 3600))) }
            let winds: [Any] = Array(repeating: hourWindKMH.map { $0 as Any } ?? NSNull(), count: 24)
            let windDirs: [Any] = Array(repeating: hourWindDir.map { $0 as Any } ?? NSNull(), count: 24)
            let hourly: [String: Any] = [
                "step_h": 1,
                "time": times,
                "condition": Array(repeating: "cloudy", count: 24),
                "temp": Array(repeating: 2.0, count: 24),
                "feels_like": Array(repeating: 2.0, count: 24),
                "precip_chance": Array(repeating: 30, count: 24),
                "precip_mm": Array(repeating: 0.2, count: 24),
                "cloud_pct": Array(repeating: 80, count: 24),
                "wind_kmh": winds,
                "wind_dir_deg": windDirs,
            ]
            obj["hourly"] = hourly
            let data = try JSONSerialization.data(withJSONObject: obj)
            let f = try ForecastDecoder.decode(data)
            let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "ReadingsMacPreview"))
            let model = ForecastScreenModel(placeID: f.place.id, forecast: f,
                                            loader: ForecastLoader(store: store) { _ in data }, backtest: nil)
            let choice = ForecastChoice(name: f.place.name, placeID: f.place.id,
                                        latitude: f.place.lat, longitude: f.place.lon)
            let defaults = UserDefaults.preview
            let settings = AppSettings(defaults: defaults)
            settings.temperatureUnit = units.temperature
            settings.rainUnit = units.rain
            settings.windUnit = units.wind
            settings.pressureUnit = units.pressure
            let session = MacForecastSession(places: .preview(choice: choice), settings: settings,
                                             model: model, defaults: defaults)
            return (session, nowDate)
        }

        // (a) Wind missing at night -> Forecast, NE
        let (sessionA, dateA) = try makeSession(
            nowISO: "2026-12-22T04:00:00Z",
            nowOverrides: [
                "temp": 1.2, "dew_point": -4.0, "humidity": 96,
                "wind_kmh": NSNull(), "wind_dir_deg": NSNull(), "gust_kmh": NSNull(),
                "pressure_kpa": 101.3, "pressure_tendency": "falling",
                "precip_1h_mm": 0.8, "precip_so_far_mm": 4.8,
                "so_far_since": "2026-12-21T06:00:00Z",
                "condition": ["class": "rain"],
            ],
            hourWindKMH: 3.0, hourWindDir: 45,
            units: .metric
        )
        try attachWindow(
            MacWindowContent(session: sessionA, page: .constant(.weather))
                .frame(width: 1120, height: 740)
                .environment(\.nowOverride, dateA)
                .environment(\.locale, Locale(identifier: "en_US"))
                .environment(\.colorScheme, .dark),
            scheme: .dark, name: "readings-mac-a-wind-missing-night"
        )

        // (b) Daytime with gusts
        let (sessionB, dateB) = try makeSession(
            nowISO: "2026-12-21T21:00:00Z",
            nowOverrides: [
                "temp": 4.5, "dew_point": 1.5, "humidity": 82,
                "wind_kmh": 22.0, "wind_dir_deg": 290, "gust_kmh": 38.0,
                "pressure_kpa": 102.4, "pressure_tendency": "rising",
                "precip_1h_mm": 2.4, "precip_so_far_mm": 11.2,
                "so_far_since": "2026-12-21T06:00:00Z",
                "condition": ["class": "partly"],
            ],
            hourWindKMH: 18.0, hourWindDir: 290,
            units: .metric
        )
        try attachWindow(
            MacWindowContent(session: sessionB, page: .constant(.weather))
                .frame(width: 1120, height: 740)
                .environment(\.nowOverride, dateB)
                .environment(\.locale, Locale(identifier: "en_US"))
                .environment(\.colorScheme, .dark),
            scheme: .dark, name: "readings-mac-b-daytime-gusts"
        )

        // (c) inHg, inches, mph and Fahrenheit (before sunrise)
        let imperial = UnitChoice(temperature: .fahrenheit, rain: .inches,
                                  wind: .milesPerHour, pressure: .inchesOfMercury)
        let (sessionC, dateC) = try makeSession(
            nowISO: "2026-12-21T14:30:00Z",
            nowOverrides: [
                "temp": -1.0, "dew_point": -4.0, "humidity": 74,
                "wind_kmh": 24.0, "wind_dir_deg": 135, "gust_kmh": 40.0,
                "pressure_kpa": 101.325, "pressure_tendency": "steady",
                "precip_1h_mm": 0.8, "precip_so_far_mm": 4.8,
                "so_far_since": "2026-12-21T06:00:00Z",
                "condition": ["class": "cloudy"],
            ],
            hourWindKMH: 20.0, hourWindDir: 135,
            units: imperial
        )
        try attachWindow(
            MacWindowContent(session: sessionC, page: .constant(.weather))
                .frame(width: 1120, height: 740)
                .environment(\.nowOverride, dateC)
                .environment(\.locale, Locale(identifier: "en_US"))
                .environment(\.colorScheme, .dark),
            scheme: .dark, name: "readings-mac-c-imperial"
        )

        // (d) First quarter moon
        let (sessionD, dateD) = try makeSession(
            nowISO: "2024-04-16T06:30:00Z",
            nowOverrides: [
                "temp": 6.0, "dew_point": 2.0, "humidity": 76,
                "wind_kmh": 0.0, "wind_dir_deg": 0, "gust_kmh": NSNull(),
                "pressure_kpa": 101.8, "pressure_tendency": "steady",
                "precip_1h_mm": 0.0, "precip_so_far_mm": 0.2,
                "so_far_since": "2024-04-16T06:00:00Z",
                "condition": ["class": "clear"],
            ],
            hourWindKMH: 0.0, hourWindDir: 0,
            units: .metric
        )
        XCTAssertEqual(MoonPhase(date: dateD).phase, .firstQuarter)
        try attachWindow(
            MacWindowContent(session: sessionD, page: .constant(.weather))
                .frame(width: 1120, height: 740)
                .environment(\.nowOverride, dateD)
                .environment(\.locale, Locale(identifier: "en_US"))
                .environment(\.colorScheme, .dark),
            scheme: .dark, name: "readings-mac-d-first-quarter"
        )
    }

    func testDesktopWidgets() throws {
        let f = try BlendFixture.forecast()
        // Representative point proposals. WidgetKit supplies the actual size in its host.
        let sizes: [(ForecastLayout, CGFloat, CGFloat)] = [
            (.small, 164, 164), (.medium, 344, 164), (.large, 344, 344),
            (.extraLarge, 704, 344), (.portrait, 344, 704)
        ]
        for (layout, width, height) in sizes {
            try widget(layout, width, height, f, at: f.issuedAt, name: "widget-" + layout.rawValue)
        }
        let warning = try XCTUnwrap(AlertsPreview.model().forecast)
        try widget(.small, 164, 164, warning, at: AlertsPreview.clock, name: "widget-small-sample-warning")
    }

    private func widget(_ layout: ForecastLayout, _ width: CGFloat, _ height: CGFloat,
                        _ f: PlaceForecast, at date: Date, name: String) throws {
        let entry = WidgetForecast(layout: layout, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let content = WidgetFace(entry: entry)
            .frame(width: width, height: height)
            .background { WidgetSky(entry: entry) }
            .environment(\.colorScheme, .dark)
            .environment(\.locale, Locale(identifier: "en_CA"))
        try attach(content, name: name, scale: 2)
    }

    private func attach(_ view: some View, name: String, scale: CGFloat) throws {
        let renderer = ImageRenderer(content: view)
        renderer.scale = scale
        let bitmap = NSBitmapImageRep(cgImage: try XCTUnwrap(renderer.cgImage))
        let png = try XCTUnwrap(bitmap.representation(using: .png, properties: [:]))
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    func testAllDesktopWidgetsRenderWithoutClippingAcrossScenarios() async throws {
        let base = try BlendFixture.forecast()
        let t = base.issuedAt
        let rainfall = EcccAlerts.Event(type: "warning", priority: "high", colour: "yellow",
                                        description: "SAMPLE - YELLOW WARNING - RAINFALL",
                                        issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        let snowfall = EcccAlerts.Event(type: "warning", priority: "high", colour: "orange",
                                        description: "SAMPLE - ORANGE WARNING - SNOWFALL",
                                        issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        let wind = EcccAlerts.Event(type: "warning", priority: "high", colour: "red",
                                    description: "SAMPLE - RED WARNING - WIND",
                                    issuedAt: t.addingTimeInterval(-600), expiresAt: t.addingTimeInterval(6 * 3600), url: nil)
        func withAlerts(_ events: [EcccAlerts.Event], checkedAt: Date) -> PlaceForecast {
            var copy = base
            copy.alerts = EcccAlerts(source: EcccAlerts.eccc, credit: EcccAlerts.ecccCredit, licenceURL: nil,
                                     siteName: "Kitimat", pageURL: nil, checkedAt: checkedAt, staleAfterMinutes: 90,
                                     events: events)
            return copy
        }

        let staleCheck = t.addingTimeInterval(-100 * 60)
        let desktopSizes: [(ForecastLayout, CGSize)] = [
            (.small, CGSize(width: 164, height: 164)),
            (.medium, CGSize(width: 344, height: 164)),
            (.large, CGSize(width: 344, height: 344)),
        ]
        let scenarios: [(name: String, forecast: PlaceForecast, date: Date, typeSize: DynamicTypeSize, hasWarning: Bool, hasNotChecked: Bool)] = [
            ("normal", withAlerts([], checkedAt: t), t, .medium, false, false),
            ("one-warning", withAlerts([rainfall], checkedAt: t), t, .medium, true, false),
            ("three-warnings", withAlerts([rainfall, wind, snowfall], checkedAt: t), t, .medium, true, false),
            ("alerts-not-checked", withAlerts([], checkedAt: staleCheck), t, .medium, false, true),
            ("stale-data", withAlerts([], checkedAt: t.addingTimeInterval(7 * 3600)), t.addingTimeInterval(7 * 3600), .medium, false, false),
            ("largest-text", withAlerts([], checkedAt: t), t, WidgetFace.maxDynamicTypeSize, false, false),
        ]

        var largeStripHeights: [String: CGFloat] = [:]

        for (layout, size) in desktopSizes {
            let bounds = CGRect(origin: .zero, size: size)
            for scenario in scenarios {
                let tag = "\(layout.rawValue)-\(scenario.name)"
                let frames = try await measureWidget(layout: layout, size: size, forecast: scenario.forecast,
                                                     date: scenario.date, typeSize: scenario.typeSize, name: "widget-\(tag)")
                let place = try assertInside(frames["place"], "place", in: bounds, scenario: tag)
                XCTAssertNil(frames["updated"], "\(tag): no Updated label on desktop widgets")
                let info = try assertInside(frames["info"], "info", in: bounds, scenario: tag)
                XCTAssertLessThanOrEqual(place.maxX, info.minX + 0.5, "\(tag): info glyph right of place")
                if scenario.name == "stale-data" {
                    let stale = try assertInside(frames["stale"], "stale", in: bounds, scenario: tag)
                    XCTAssertLessThanOrEqual(place.maxX, stale.minX + 0.5, "\(tag): stale right of place")
                    XCTAssertLessThanOrEqual(stale.maxX, info.minX + 0.5, "\(tag): stale left of info glyph")
                } else {
                    XCTAssertNil(frames["stale"], "\(tag): no Stale label when fresh")
                }
                _ = try assertInside(frames["hero"], "hero", in: bounds, scenario: tag)
                _ = try assertInside(frames["credit"], "credit", in: bounds, scenario: tag)

                if layout != .small {
                    _ = try assertInside(frames["brand"], "brand", in: bounds, scenario: tag)
                }

                if scenario.hasWarning {
                    let warn = try assertInside(frames["warning-0"], "warning-0", in: bounds, scenario: tag)
                    XCTAssertNil(frames["not-checked"], "\(tag): never both warning and not-checked rows")
                    XCTAssertNil(frames["stats"], "\(tag): never both warning and stats rows")
                    if layout == .small {
                        XCTAssertLessThanOrEqual(warn.maxY, place.minY + 0.5)
                    } else if layout == .medium {
                        XCTAssertNil(frames["day-parts"])
                    } else if layout == .large && scenario.typeSize == .medium {
                        largeStripHeights[scenario.name] = warn.height
                    }
                } else if scenario.hasNotChecked {
                    let nc = try assertInside(frames["not-checked"], "not-checked", in: bounds, scenario: tag)
                    XCTAssertNil(frames["warning-0"], "\(tag): no warning when alerts not checked")
                    XCTAssertNil(frames["stats"], "\(tag): never both not-checked and stats rows")
                    if layout == .small {
                        XCTAssertLessThanOrEqual(nc.maxY, place.minY + 0.5)
                    } else if layout == .medium {
                        XCTAssertNil(frames["day-parts"])
                    } else if layout == .large && scenario.typeSize == .medium {
                        largeStripHeights[scenario.name] = nc.height
                    }
                } else {
                    XCTAssertNil(frames["warning-0"])
                    XCTAssertNil(frames["not-checked"])
                    if layout == .medium {
                        _ = try assertInside(frames["day-parts"], "day-parts", in: bounds, scenario: tag)
                    } else if layout == .large {
                        let stats = try assertInside(frames["stats"], "stats", in: bounds, scenario: tag)
                        _ = try assertInside(frames["day-parts"], "day-parts", in: bounds, scenario: tag)
                        _ = try assertInside(frames["day-rows"], "day-rows", in: bounds, scenario: tag)
                        if scenario.typeSize == .medium {
                            largeStripHeights[scenario.name] = stats.height
                        }
                    }
                }
            }
        }

        let baseHeight = try XCTUnwrap(largeStripHeights["normal"])
        for key in ["one-warning", "three-warnings", "alerts-not-checked"] {
            let h = try XCTUnwrap(largeStripHeights[key], "Missing strip height for \(key)")
            XCTAssertEqual(h, baseHeight, accuracy: 0.5, "Large strip height changed for \(key)")
        }
    }

    func testCertaintyLabelCentredUnderRing() async throws {
        let base = try BlendFixture.forecast()
        // The ring shows today's Certainty only, so check on the morning of the file's first day.
        let t = base.issuedAt.addingTimeInterval(24 * 3600)
        let checked: [(ForecastLayout, CGSize)] = [
            (.medium, CGSize(width: 344, height: 164)),
            (.large, CGSize(width: 344, height: 344)),
        ]
        for (layout, size) in checked {
            let bounds = CGRect(origin: .zero, size: size)
            for typeSize in [DynamicTypeSize.medium, WidgetFace.maxDynamicTypeSize] {
                let tag = "\(layout.rawValue)-certainty-\(typeSize)"
                let frames = try await measureWidget(layout: layout, size: size, forecast: base,
                                                     date: t, typeSize: typeSize, name: "widget-\(tag)")
                let ring = try assertInside(frames["certainty-ring"], "certainty-ring", in: bounds, scenario: tag)
                let label = try assertInside(frames["certainty-label"], "certainty-label", in: bounds, scenario: tag)
                XCTAssertEqual(ring.midX, label.midX, accuracy: 0.5,
                               "\(tag): Certainty label centre x (\(label.midX)) must equal ring centre x (\(ring.midX))")
                XCTAssertLessThanOrEqual(ring.maxY, label.minY + 0.5, "\(tag): Certainty label must sit under ring")
            }
        }
    }

    private func measureWidget(layout: ForecastLayout, size: CGSize, forecast f: PlaceForecast,
                               date: Date, typeSize: DynamicTypeSize, name: String) async throws -> [String: CGRect] {
        let entry = WidgetForecast(layout: layout, forecast: f, place: .kitimat, preferences: .init(), date: date)
        let baseView = WidgetFace(entry: entry)
            .frame(width: size.width, height: size.height)
            .coordinateSpace(name: WidgetFace.boundsSpace)
            .background { WidgetSky(entry: entry) }
            .environment(\.colorScheme, .dark)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, typeSize)
        try attach(baseView, name: name, scale: 2)

        let collector = WidgetBoundsCollector()
        let host = NSHostingView(rootView: baseView.environment(\.widgetBoundsCollector, collector))
        let window = NSWindow(contentRect: NSRect(origin: .zero, size: size),
                              styleMask: [.borderless], backing: .buffered, defer: false)
        window.appearance = NSAppearance(named: .darkAqua)
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        host.frame = NSRect(origin: .zero, size: size)
        host.layoutSubtreeIfNeeded()
        host.displayIfNeeded()
        try await Task.sleep(for: .milliseconds(200))
        return collector.frames
    }

    private func assertInside(_ rect: CGRect?, _ label: String, in bounds: CGRect, scenario: String) throws -> CGRect {
        let frame = try XCTUnwrap(rect, "\(scenario): missing \(label) frame")
        XCTAssertGreaterThan(frame.width, 0, "\(scenario): \(label) width")
        XCTAssertGreaterThan(frame.height, 0, "\(scenario): \(label) height")
        XCTAssertGreaterThanOrEqual(frame.minX, bounds.minX - 0.5, "\(scenario): \(label) clipped on left (\(frame))")
        XCTAssertGreaterThanOrEqual(frame.minY, bounds.minY - 0.5, "\(scenario): \(label) clipped on top (\(frame))")
        XCTAssertLessThanOrEqual(frame.maxX, bounds.maxX + 0.5, "\(scenario): \(label) clipped on right (\(frame))")
        XCTAssertLessThanOrEqual(frame.maxY, bounds.maxY + 0.5, "\(scenario): \(label) clipped on bottom (\(frame))")
        return frame
    }
}
