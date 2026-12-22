import AppKit
import SwiftUI

@main
struct WeatherConsensusMac: App {
    @NSApplicationDelegateAdaptor(WarningDelegate.self) private var warningDelegate
    @State private var session = MacForecastSession()

    var body: some Scene {
        Window("Cedar Sky", id: "forecast") {
            if ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil {
                Color.clear
            } else {
                forecast
            }
        }
        .defaultSize(width: 1120, height: 740)
        // The sky runs under the title bar: no grey bar, and the window drags from any open patch of sky
        // (owner, 4 Dec 2026).
        .windowStyle(.hiddenTitleBar)
        .windowBackgroundDragBehavior(.enabled)
        .commands {
            CommandGroup(replacing: .appInfo) {
                Button("About Cedar Sky") {
                    NSApp.orderFrontStandardAboutPanel(options: [.applicationName: "Cedar Sky™"])
                }
            }
        }
        Settings { MacSettings(session: session) }
    }

    private var forecast: some View {
        MacForecastWindow(session: session)
            .frame(minWidth: 760, minHeight: 510)
            .task {
                let keepID = session.places.choice.placeID == nil ? session.places.choice.storageID : nil
                await ForecastStore.appDefault().prunePointForecastsInBackground(keeping: keepID)
            }
    }
}

@Observable
final class MacForecastSession {
    let places: PlaceSelection
    let settings: AppSettings
    private(set) var model: ForecastScreenModel
    @ObservationIgnored private let defaults: UserDefaults
    private(set) var savedIDs: Set<String>
    var page: MacForecastPage = .weather
    var settingsPath: [SettingsPage] = []
    /// The Marine page's file store; a test passes its own.
    @ObservationIgnored let marineStore: MarineStore

    init(places: PlaceSelection = PlaceSelection(), settings: AppSettings = AppSettings(),
         model: ForecastScreenModel? = nil, defaults: UserDefaults = .standard, marineStore: MarineStore = .shared) {
        self.defaults = defaults
        self.marineStore = marineStore
        savedIDs = Set(defaults.stringArray(forKey: "savedPublishedPlaces") ?? ["kitimat"])
        self.places = places
        self.settings = settings
        self.model = model ?? ForecastScreenModel.live(for: places.choice)
    }

    func show(_ choice: ForecastChoice) {
        guard !model.matches(choice) else { return }
        model = ForecastScreenModel.live(for: choice)
    }

    func toggleSaved(_ id: String) {
        guard places.catalogue.contains(where: { $0.placeID == id }) else { return }
        if savedIDs.contains(id) { savedIDs.remove(id) } else { savedIDs.insert(id) }
        defaults.set(savedIDs.sorted(), forKey: "savedPublishedPlaces")
    }

    /// View only: Follow me and the saved place are left as they were (to-do #66).
    func open(_ route: WidgetRoute, store: ForecastStore = .appDefault()) -> Bool {
        guard let link = ForecastChoice.linked(route, store: store) else { return false }
        show(link.choice)
        model.adoptWidgetCopy(link.saved)
        return true
    }

    var widgetPreferences: WidgetPreferences {
        let choice = places.choice
        return WidgetPreferences(selected: .init(id: choice.placeID, name: choice.name),
                                 places: places.catalogue.filter { savedIDs.contains($0.placeID ?? "") }.map { .init(id: $0.placeID, name: $0.name) },
                                 temperature: settings.temperatureUnit.rawValue, rain: settings.rainUnit.rawValue,
                                 wind: settings.windUnit.rawValue, livingSky: settings.livingSky)
    }
}
