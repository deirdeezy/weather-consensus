import AppKit
import SwiftUI

@main
struct WeatherConsensusMac: App {
    @State private var session = MacForecastSession()

    var body: some Scene {
        Window("Weather Consensus", id: "forecast") {
            MacForecastWindow(session: session)
                .frame(minWidth: 760, minHeight: 510)
        }
        .defaultSize(width: 1120, height: 740)
        .windowResizability(.contentMinSize)
        // The sky runs under the title bar: no grey bar, and the window drags from any open patch of sky
        // (owner, 4 Dec 2026).
        .windowStyle(.hiddenTitleBar)
        .windowBackgroundDragBehavior(.enabled)
        .commands {
            CommandGroup(replacing: .appInfo) {
                Button("About Weather Consensus") {
                    NSApp.orderFrontStandardAboutPanel(options: [.applicationName: "Weather Consensus™"])
                }
            }
        }
        Settings { MacSettings(session: session) }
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
    var widgetAlert: WidgetRoute?
    /// The Marine page's file store; a test passes its own.
    @ObservationIgnored let marineStore: MarineStore

    init(places: PlaceSelection = PlaceSelection(), settings: AppSettings = AppSettings(),
         model: ForecastScreenModel? = nil, defaults: UserDefaults = .standard, marineStore: MarineStore = .shared) {
        self.defaults = defaults
        self.marineStore = marineStore
        savedIDs = Set(defaults.stringArray(forKey: "savedPublishedPlaces") ?? ["kitimat"])
        self.places = places
        self.settings = settings
        self.model = model ?? Self.savedModel(places.choice.placeID ?? "kitimat")
    }

    private static func savedModel(_ id: String) -> ForecastScreenModel {
        let model = ForecastScreenModel(placeID: id, loader: .live(), backtests: .live())
        model.showSavedCopy()
        return model
    }

    func show(_ choice: ForecastChoice) {
        guard let id = choice.placeID else { return }
        guard model.placeID != id else { return }
        widgetAlert = nil
        model = Self.savedModel(id)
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
        widgetAlert = route.eventID == nil ? nil : route
        return true
    }

    var widgetPreferences: WidgetPreferences {
        let choice = places.choice
        return WidgetPreferences(selected: .init(id: choice.placeID, name: choice.name),
                                 places: places.catalogue.filter { savedIDs.contains($0.placeID ?? "") }.map { .init(id: $0.placeID, name: $0.name) },
                                 temperature: settings.temperatureUnit.rawValue, rain: settings.rainUnit.rawValue,
                                 livingSky: settings.livingSky)
    }
}
