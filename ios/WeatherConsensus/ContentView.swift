import SwiftUI
import UIKit

struct ForecastTabAppearance: ViewModifier {
    let place: PlaceForecast.Place?
    @Environment(\.nowOverride) private var nowOverride
    @State private var theme: CedarSkyTheme

    init(place: PlaceForecast.Place?) {
        self.place = place
        _theme = State(initialValue: CedarSkyTheme(place: place, now: .now))
    }

    func body(content: Content) -> some View {
        // The window reads this preference while laying out its tabs. Keep both
        // outside the timeline so a layout pass cannot recreate its own preference.
        content
            .tint(theme.accent.color)
            .preferredColorScheme(theme.night ? .dark : .light)
            .background {
                TimelineView(.everyMinute) { context in
                    let local = CedarSkyTheme(place: place, now: nowOverride ?? context.date)
                    Color.clear.task(id: local.night) {
                        if theme != local { theme = local }
                    }
                }
            }
    }
}

/// App shell: tabs Weather, Radar, Consensus, Marine, Places (locked; Marine added by the owner, 3 Dec 2026). Weather, Consensus and Places are built;
/// the gear on Weather opens Settings. The settings (units, living sky) flow to every screen from here.
struct ContentView: View {
    enum TabID: String, Hashable, CaseIterable {
        case weather, radar, consensus, marine, places
    }

    @State private var model: ForecastScreenModel
    @State private var places = PlaceSelection()
    @State private var needsForegroundFix = true
    @AppStorage("expandedPlaces") private var expandedPlaces = true
    @State private var settings: AppSettings
    // Kept per scene, so the open tab survives folding and unfolding iPhone Duo and app relaunches.
    @SceneStorage("selectedTab") private var selection: TabID = .weather
    @Environment(\.openURL) private var openURL
    @Environment(\.scenePhase) private var scenePhase
    @State private var showSettings = false
    @State private var settingsPath: [SettingsPage] = []

    init(model: ForecastScreenModel = ContentView.makeModel(), settings: AppSettings = AppSettings()) {
        _model = State(initialValue: model)
        _settings = State(initialValue: settings)
    }

    var body: some View {
        tabs.modifier(ForecastTabAppearance(place: model.forecast?.place))
    }

    private var tabs: some View {
        TabView(selection: $selection) {
            Tab(value: TabID.weather) {
                WeatherScreen(model: model,
                              openSettings: {
                                  settingsPath = []
                                  showSettings = true
                              },
                              openConsensus: { selection = .consensus },
                              openCredits: openCredits,
                              placeMenu: PlaceMenuActions(
                                  menu: PlaceMenu.make(
                                      places: expandedPlaces ? places.catalogue : [.kitimat],
                                      currentPlaceID: model.placeID,
                                      currentChoice: expandedPlaces ? places.choice : .kitimat,
                                      canUseCurrentLocation: expandedPlaces
                                  ),
                                  selectPlace: selectPlace,
                                  useCurrentLocation: useCurrentLocation,
                                  managePlaces: { selection = .places }
                              ))
            } label: {
                Label("Weather", systemImage: "cloud.sun")
            }
            Tab(value: TabID.radar) {
                if selection == .radar && scenePhase == .active {
                    RadarScreen(place: radarPlace, timeZone: model.forecast?.place.timeZone ?? .current,
                                skyForecast: model.forecast)
                }
            } label: {
                Label("Radar", systemImage: "map")
            }
            Tab(value: TabID.consensus) {
                ConsensusScreen(model: model, openCredits: openCredits, openSettings: {
                    settingsPath = []
                    showSettings = true
                })
            } label: {
                Label { Text("Consensus") } icon: { Image(uiImage: ConsensusGlyph.image) }
            }
            Tab(value: TabID.marine) {
                MarineScreen(store: ContentView.marineStore, skyForecast: model.forecast)
            } label: {
                Label("Marine", systemImage: "water.waves")
            }
            Tab(value: TabID.places) {
                if expandedPlaces {
                    PlaceBrowser(model: model, places: places, openWeather: openSelectedPlace)
                } else {
                    PlacesScreen(model: model, openWeather: { selection = .weather })
                }
            } label: {
                Label("Places", systemImage: "location.circle")
            }
        }
        .tabViewStyle(.sidebarAdaptable)
        .sheet(isPresented: $showSettings) {
            SettingsScreen(model: model, settings: settings, path: $settingsPath, savedPlaces: [expandedPlaces ? places.choice : .kitimat]) { tab in
                showSettings = false
                selection = tab
            }
        }
        .environment(\.unitChoice, settings.units)
        .environment(\.livingSky, settings.livingSky)
        // On launch and whenever the app comes back to the foreground, on whichever tab is open.
        .onChange(of: scenePhase, initial: true) { _, phase in
            if phase == .active {
                #if DEBUG
                Task { await WarningSubscriptions.shared.refresh() }
                #endif
                if expandedPlaces && needsForegroundFix { places.enteredForeground() }
                needsForegroundFix = false
                Task { await model.refreshIfDue() }
            } else if phase == .background {
                needsForegroundFix = true
                places.cancelFix()
            }
        }
        .onChange(of: widgetPreferences, initial: true) { _, prefs in prefs.publish() }
        .onOpenURL { url in
            if let choice = WarningRoute.choice(url: url) {
                applyChoice(choice)
                showSettings = false
                selection = .weather
                return
            }
            if url == AboutText.openMeteoURL {
                openURL(url)
                return
            }
            // View only: Follow me and the saved place are left as they were (to-do #66).
            guard let route = WidgetRoute(url), let link = ForecastChoice.linked(route) else { return }
            applyChoice(link.choice)
            model.adoptWidgetCopy(link.saved)
            showSettings = false
            selection = .weather
        }
        .onChange(of: expandedPlaces) { _, enabled in
            if !enabled { places.disable() }
            applyChoice(enabled ? places.choice : .kitimat)
        }
        .onChange(of: places.choice, initial: true) { _, choice in
            if expandedPlaces { applyChoice(choice) }
        }
        .task {
            let keepID = expandedPlaces && places.choice.placeID == nil ? places.choice.storageID : nil
            await ForecastStore.appDefault().prunePointForecastsInBackground(keeping: keepID)
        }
        .task(id: expandedPlaces) {
            if expandedPlaces { await places.loadCatalogue() }
        }
        #if DEBUG
        .onAppear {
            if let tab = DebugLaunch.tab { selection = tab }
            if let page = DebugLaunch.settingsPath {
                settingsPath = page
                showSettings = true
            }
        }
        #endif
    }

    private var radarPlace: ForecastChoice {
        if let point = model.point { return point }
        if let place = model.forecast?.place {
            return ForecastChoice(name: place.name, placeID: place.id, latitude: place.lat, longitude: place.lon)
        }
        return expandedPlaces ? places.choice : .kitimat
    }

    private var widgetPreferences: WidgetPreferences {
        let choice = expandedPlaces ? places.choice : .kitimat
        let published = places.catalogue.compactMap { item in
            item.placeID.map { WidgetPlace(id: $0, name: item.name) }
        }
        return WidgetPreferences(selected: WidgetPlace(id: choice.placeID, name: choice.name),
                                 places: published, temperature: settings.temperatureUnit.rawValue,
                                 rain: settings.rainUnit.rawValue, wind: settings.windUnit.rawValue,
                                 livingSky: settings.livingSky)
    }

    /// The footer's "Adaptive Consensus™": the menu, opened on Data and credits.
    private func openCredits() {
        settingsPath = [.credits]
        showSettings = true
    }

    /// Reused by both the Places tab and the Weather place menu so place switching follows one code path.
    private func openSelectedPlace() {
        applyChoice(places.choice) // back from a linked place, even if the saved one is unchanged
        if selection == .places { selection = .weather }
    }

    private func selectPlace(_ item: ForecastChoice) {
        places.select(item)
        openSelectedPlace()
    }

    private func useCurrentLocation() {
        places.requestFix(onSelection: openSelectedPlace)
    }

    private func applyChoice(_ choice: ForecastChoice) {
        if choice.placeID != nil, model.matches(choice) { return }
        model = ForecastScreenModel.live(for: choice)
        let selected = model
        Task { await selected.refreshIfDue() }
    }

    static var marineStore: MarineStore {
        #if DEBUG
        if let debug = DebugLaunch.marineStore { return debug }
        #endif
        return .shared
    }

    static func makeModel() -> ForecastScreenModel {
        #if DEBUG
        if let debug = DebugLaunch.model() { return debug }
        #endif
        let model = ForecastScreenModel(placeID: "kitimat", loader: .live(), backtests: .live())
        model.showSavedCopy()
        return model
    }
}

/// The Consensus tab icon from the canvas: three overlapping circles, drawn once as a template image.
enum ConsensusGlyph {
    static let image: UIImage = {
        let size = CGSize(width: 28, height: 24)
        let image = UIGraphicsImageRenderer(size: size).image { context in
            let cg = context.cgContext
            cg.setLineWidth(1.9)
            cg.setStrokeColor(UIColor.black.cgColor)
            for (x, y) in [(9.0, 9.0), (19.0, 9.0), (14.0, 16.0)] {
                cg.strokeEllipse(in: CGRect(x: x - 6.2, y: y - 6.2, width: 12.4, height: 12.4))
            }
        }
        return image.withRenderingMode(.alwaysTemplate)
    }()
}

#if DEBUG
/// Debug-only launch arguments, for simulator screenshots of fixed cases. Never in release builds.
/// - `-fixture`: show the saved 25 Nov 2026 file (real data) instead of the network.
/// - `-offline`: with `-fixture`, every refresh fails as offline.
/// - `-withNow`: with `-fixture`, add the real 25 Nov 2026 21:00 UTC Kitimat Forest Ave observation as `now`.
/// - `-trackRecord`: with `-fixture`, use the 27 Nov 2026 file with the track record (real data, scored locally).
/// - `-normals`: with `-fixture`, use the 29 Nov 2026 16:16 UTC file with each day's normal and ECCC's fog block
///   (real data; Kitimat's forecast named no fog that day).
/// - `-sampleFog`: with `-fixture`, the same file with a SAMPLE fog block made from other places' real ECCC text
///   (`FogPreview`), to show the fog lines and the advisory card. Use with `-now 2026-11-29T16:30:00Z`.
/// - `-sampleAlerts`: with `-fixture`, a real 30 Nov 2026 file with a SAMPLE alerts block (`AlertsPreview`; every
///   description starts "SAMPLE"). Use with `-now 2026-11-30T18:20:00Z` (checked recently) or `-now 2026-11-30T21:20:00Z`
///   (the check is old).
/// - `-fixtureFile /path/to/place.json`: show a published place file from disk (for example a dry publish), never
///   the network (to-do #71).
/// - `-now 2026-11-25T16:30:00Z`: pretend it is this time (for the stale-data case).
/// - `-tab consensus`: open on that tab.
/// - `-settings` (or `-settings about`, `faq`, `privacy`, `acknowledgements`): open the Settings sheet, on that page.
/// Units and the living sky can be set for one run with the standard defaults arguments, for example
/// `-temperatureUnit fahrenheit -rainUnit inches -livingSky NO` (not saved).
enum DebugLaunch {
    static var arguments: [String] { ProcessInfo.processInfo.arguments }

    static func model() -> ForecastScreenModel? {
        if let path = value(after: "-fixtureFile"), let data = try? Data(contentsOf: URL(filePath: path)),
           let forecast = try? ForecastDecoder.decode(data) {
            let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
            return ForecastScreenModel(placeID: forecast.place.id, forecast: forecast,
                                       loader: ForecastLoader(store: store) { _ in data }, backtest: nil)
        }
        guard arguments.contains("-fixture") else { return nil }
        if arguments.contains("-sampleAlertsIncomplete") { return AlertsPreview.model(incomplete: true) }
        if arguments.contains("-sampleAlerts") { return AlertsPreview.model() }
        if arguments.contains("-lakelseAlerts") { return AlertsPreview.lakelseLake() }
        if arguments.contains("-sampleFog") { return FogPreview.model(sampleFog: true) }
        if arguments.contains("-normals") { return FogPreview.model(sampleFog: false) }
        return .previewFixture(offline: arguments.contains("-offline"), withNow: arguments.contains("-withNow"),
                               trackRecord: arguments.contains("-trackRecord"))
    }

    /// `-marineFixture`: the Marine tab reads the recorded 3 Dec 2026 Douglas Channel file (real data) instead of the
    /// network. Use with `-now 2026-12-03T21:22:47Z` (its publish time) so nothing reads as stale.
    static var marineStore: MarineStore? {
        guard arguments.contains("-marineFixture"),
              let url = Bundle.main.url(forResource: "preview-marine-douglas-channel-2026-12-03T2122Z", withExtension: "json"),
              let bytes = try? Data(contentsOf: url) else { return nil }
        return MarineStore(directory: URL.temporaryDirectory.appending(path: "MarineFixture-\(UUID().uuidString)")) { _ in bytes }
    }

    /// `-marineSection trip`: the Marine tab scrolls to that card (now, forecast, hours, days, trip, tides, fishing, footer).
    static var marineSection: String? {
        guard let index = arguments.firstIndex(of: "-marineSection"), arguments.indices.contains(index + 1) else { return nil }
        return arguments[index + 1]
    }

    /// `-tab consensus`: open on this tab (screenshots).
    static var tab: ContentView.TabID? {
        guard let index = arguments.firstIndex(of: "-tab"), arguments.indices.contains(index + 1) else { return nil }
        return ContentView.TabID(rawValue: arguments[index + 1])
    }

    /// `-settings`, `-settings about`: the Settings sheet, opened on launch at that page.
    static var settingsPath: [SettingsPage]? {
        guard let index = arguments.firstIndex(of: "-settings") else { return nil }
        guard arguments.indices.contains(index + 1), let page = SettingsPage(rawValue: arguments[index + 1]) else { return [] }
        switch page {
        case .about: return [.about]
        case .faq: return [.faq]
        case .privacy: return [.about, .privacy]
        case .acknowledgements: return [.about, .acknowledgements]
        case .interLicence: return [.about, .acknowledgements, .interLicence]
        case .credits: return [.credits]
        }
    }

    private static func value(after flag: String) -> String? {
        guard let index = arguments.firstIndex(of: flag), arguments.indices.contains(index + 1) else { return nil }
        return arguments[index + 1]
    }

    static var now: Date? {
        guard let index = arguments.firstIndex(of: "-now"), arguments.indices.contains(index + 1) else { return nil }
        return ISO8601DateFormatter().date(from: arguments[index + 1])
    }
}

#Preview("App, light") {
    ContentView(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.fresh)
        .preferredColorScheme(.light)
}

#Preview("App, dark") {
    ContentView(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.fresh)
        .preferredColorScheme(.dark)
}

#Preview("App, landscape", traits: .landscapeLeft) {
    ContentView(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.afternoon)
}
// iPhone Duo sizes measured in the iPhone Duo simulator (iOS 27.2): outer display 466 x 678 pt,
// inner display open 951 x 669 pt. Render these on the "iPhone Duo" preview destination.
#Preview("iPhone Duo, folded", traits: .fixedLayout(width: 466, height: 678)) {
    ContentView(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.fresh)
        .environment(\.horizontalSizeClass, .compact)
}

#Preview("iPhone Duo, unfolded", traits: .fixedLayout(width: 951, height: 669)) {
    ContentView(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.afternoon)
        .environment(\.horizontalSizeClass, .regular)
}
#endif
