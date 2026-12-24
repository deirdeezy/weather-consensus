#if os(iOS) && DEBUG
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Pictures of every screen, sheet and pop-up over the brightest skies, to check that all words read (owner, 23 Dec 2026).
/// SAMPLE weather. Export with `xcresulttool export attachments`.
final class ContrastRainDayTourTests: XCTestCase {
    @MainActor func testRainDay() async throws { try await ContrastTour(test: self).run(night: false, sky: "rain") }
}

final class ContrastSnowDayTourTests: XCTestCase {
    @MainActor func testSnowDay() async throws { try await ContrastTour(test: self).run(night: false, sky: "snow") }
}

final class ContrastSnowNightTourTests: XCTestCase {
    @MainActor func testSnowNight() async throws { try await ContrastTour(test: self).run(night: true, sky: "snow") }
}

/// One sky, every page. Three classes, so the three skies can run at the same time.
@MainActor private struct ContrastTour {
    let test: XCTestCase

    func run(night: Bool, sky: String) async throws {
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.overrideUserInterfaceStyle = .dark
        defer { window.isHidden = true }
        let dir = URL.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: dir) }
        let marineBytes = try MarineFixture.data()
        let marine = try MarineForecast.decode(marineBytes, for: .douglasChannel)

        let sample = ForecastSample(night: night, rain: false, wide: false)
        let model = sample.model(sky: sky)
        let forecast = try XCTUnwrap(model.forecast)
        let style = SkyStyle.current(for: forecast, now: sample.clock)
        let name = (night ? "night-" : "day-") + sky
        let days = forecast.upcomingDays(at: sample.clock)
        let sources = ["ecmwf_ifs025", "ecmwf_aifs025_single", "gfs_seamless", "gem_seamless", "icon_seamless", "ukmo_seamless",
                       "jma_seamless", "cma_grapes_global", "meteofrance_seamless"]
        let detail = Agreement.Detail(title: "SAMPLE", percent: 67, published: 0.2, publishedPrecipMM: 6.2, models: sources.enumerated().map {
            .init(id: $1, label: $1, temp: Double($0) - 3, precipMM: 6, within: (1...5).contains($0))
        })
        let store = MarineStore(directory: dir.appending(path: name)) { _ in marineBytes }
        let settings = AppSettings(defaults: .preview)

        func shoot(_ view: some View, _ page: String, scroll: [CGFloat] = []) async throws {
            window.rootViewController = UIHostingController(rootView: view.modifier(ForecastTabAppearance())
                .environment(\.nowOverride, sample.clock))
            window.isHidden = false
            try await Task.sleep(for: .milliseconds(1300))
            try save(window, "\(name)-\(page)")
            for y in scroll {
                guard let view = tall(window) else { continue }
                view.setContentOffset(CGPoint(x: 0, y: y), animated: false)
                try await Task.sleep(for: .milliseconds(350))
                try save(window, "\(name)-\(page)-\(Int(y))")
            }
        }
        /// A page with something in front of it, as the app presents it.
        func front(_ page: String, sheet: Bool, _ content: some View) async throws {
            let view = VStack {
                Spacer()
                Capsule().fill(.white).frame(width: 40, height: 6).popover(isPresented: .constant(!sheet)) { content }
                Color.clear.frame(height: 150)
            }
            .frame(maxWidth: .infinity)
                .sheet(isPresented: .constant(sheet)) { content }
                .forecastSurface(style.theme, sky: style)
            try await shoot(view, page)
            window.rootViewController?.dismiss(animated: false)
            try await Task.sleep(for: .milliseconds(200))
        }

        func tabbed(_ page: some View) -> some View {
            TabView { Tab("Weather", systemImage: "cloud") { page }; Tab("Places", systemImage: "location") { Color.clear } }
        }
        try await shoot(tabbed(WeatherScreen(model: model)), "weather", scroll: [90, 330])
        try await shoot(tabbed(ConsensusScreen(model: model)), "consensus", scroll: [90])
        try await shoot(MarineScreen(store: store, skyForecast: forecast).environment(\.nowOverride, marine.published), "marine", scroll: [90])
        try await shoot(RadarScreen(place: .kitimat, timeZone: forecast.place.timeZone, skyForecast: forecast), "radar")
        try await shoot(PlaceBrowser(model: model, places: PlaceSelection(), openWeather: {}), "places")
        try await shoot(SettingsScreen(model: model, settings: settings), "settings", scroll: [200])
        for page in [SettingsPage.about, .faq, .privacy, .credits, .acknowledgements] {
            try await shoot(SettingsScreen(model: model, settings: settings, path: .constant([page])), "settings-\(page.rawValue)")
        }
        try await front("pop-strength", sheet: false, AgreementPopup(detail: detail, units: .metric))
        try await front("pop-certainty", sheet: false, CertaintyExplainer(forecast: forecast, openConsensus: {}, asCard: false)
            .padding(16).frame(idealWidth: 340, maxWidth: 360).scrollsIfTall().skyPresentation().presentationCompactAdaptation(.popover))
        try await front("sheet-day", sheet: true, DayConsensusSheet(day: days[0], names: SourceNames(forecast), noStation: false)
            .presentationDetents([.large]).skyPresentation())
        try await front("sheet-info", sheet: true, InfoSheet { NoStationInfo(forecast: forecast) })
        try await front("sheet-marine", sheet: true, MarineDetailsSheet(area: .douglasChannel, doc: marine, now: marine.published))
        let warned = try XCTUnwrap(ForecastSample(night: night, rain: true, wide: false).model().forecast?.alerts)
        try await front("sheet-alert", sheet: true, AlertDetailSheet(event: warned.events[0], alerts: warned, now: sample.clock,
                                                                     timeZone: forecast.place.timeZone))
    }

    private func tall(_ view: UIView) -> UIScrollView? {
        if let scroll = view as? UIScrollView, scroll.contentSize.height > scroll.bounds.height + 100 { return scroll }
        return view.subviews.lazy.compactMap { tall($0) }.first
    }

    private func save(_ window: UIWindow, _ name: String) throws {
        let image = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
        }
        let attachment = XCTAttachment(data: try XCTUnwrap(image.jpegData(compressionQuality: 0.9)), uniformTypeIdentifier: "public.jpeg")
        attachment.name = name + ".jpg"
        attachment.lifetime = .keepAlways
        test.add(attachment)
    }
}
#endif
