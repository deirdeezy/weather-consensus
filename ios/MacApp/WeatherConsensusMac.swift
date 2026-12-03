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
    var settingsPath: [SettingsPage] = []
    var widgetAlert: WidgetRoute?

    init(places: PlaceSelection = PlaceSelection(), settings: AppSettings = AppSettings(),
         model: ForecastScreenModel? = nil, defaults: UserDefaults = .standard) {
        self.defaults = defaults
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

    func open(_ route: WidgetRoute) -> Bool {
        guard let saved = ForecastStore.appDefault().savedForecast(placeID: route.placeID) else { return false }
        let p = saved.place
        let choice = ForecastChoice(name: p.name, placeID: p.id, latitude: p.lat, longitude: p.lon)
        places.select(choice)
        show(choice)
        model.adoptWidgetCopy(saved)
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
