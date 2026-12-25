import Foundation
import WidgetKit

/// Only named, published places can make a network request from a widget.
nonisolated struct WidgetPlace: Codable, Equatable, Identifiable, Sendable {
    let id: String?
    let name: String

    static let kitimat = Self(id: "kitimat", name: "Kitimat")

    /// The same rule as the place files (`^[a-z0-9-]+$`) with the widget URL's length limit.
    static func isValidID(_ id: String) -> Bool {
        id.utf8.count <= WidgetRoute.maxPlaceID && ForecastStore.isValidPlaceID(id)
    }
}

nonisolated struct WidgetPreferences: Codable, Equatable, Sendable {
    var selected: WidgetPlace = .kitimat
    var places: [WidgetPlace] = [.kitimat]
    var temperature = TemperatureUnit.celsius.rawValue
    var rain = RainUnit.millimetres.rawValue
    var wind = WindUnit.kilometresPerHour.rawValue
    var livingSky = true

    init(selected: WidgetPlace = .kitimat, places: [WidgetPlace] = [.kitimat],
         temperature: String = TemperatureUnit.celsius.rawValue, rain: String = RainUnit.millimetres.rawValue,
         wind: String = WindUnit.kilometresPerHour.rawValue, livingSky: Bool = true) {
        self.selected = selected
        self.places = places
        self.temperature = temperature
        self.rain = rain
        self.wind = wind
        self.livingSky = livingSky
    }

    init(from decoder: any Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        selected = try c.decode(WidgetPlace.self, forKey: .selected)
        places = try c.decode([WidgetPlace].self, forKey: .places)
        temperature = try c.decode(String.self, forKey: .temperature)
        rain = try c.decode(String.self, forKey: .rain)
        wind = try c.decodeIfPresent(String.self, forKey: .wind) ?? WindUnit.kilometresPerHour.rawValue
        livingSky = try c.decode(Bool.self, forKey: .livingSky)
    }

    static let kind = "WeatherConsensusForecast"
    static var container: URL? {
        guard let group = Bundle.main.object(forInfoDictionaryKey: "WeatherAppGroup") as? String,
              !group.isEmpty else { return nil }
        return FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group)
    }

    static var store: ForecastStore? {
        container.map { ForecastStore(directory: $0.appending(path: "Forecasts", directoryHint: .isDirectory)) }
    }

    private static var file: URL? { container?.appending(path: "widget-settings.json") }

    /// Before the app has saved anything for the widget: Kitimat, in the region's units.
    static var fresh: Self { fresh(region: Locale.current.region) }

    static func fresh(region: Locale.Region?) -> Self {
        let units = UnitChoice.regional(region)
        return Self(temperature: units.temperature.rawValue, rain: units.rain.rawValue, wind: units.wind.rawValue)
    }

    static func load() -> Self {
        guard let file, let data = try? Data(contentsOf: file) else { return .fresh }
        return decode(data)
    }

    /// The saved settings, with any place whose id is not a valid published id dropped (to-do #63). A bad selected
    /// place falls back to Kitimat; a map point (no id) stays a map point.
    static func decode(_ data: Data) -> Self {
        guard var saved = try? JSONDecoder().decode(Self.self, from: data) else { return .fresh }
        saved.places = saved.places.filter { $0.id.map(WidgetPlace.isValidID) == true }
        if let id = saved.selected.id, !WidgetPlace.isValidID(id) { saved.selected = .kitimat }
        return saved
    }

    /// The place a widget shows: its configured (pinned) place if that is a valid published id, else the app's.
    func place(configured: WidgetPlace?) -> WidgetPlace {
        guard let configured, let id = configured.id, WidgetPlace.isValidID(id) else { return selected }
        return configured
    }

    /// One app writer, atomic snapshot for the extension (including existing installations' units).
    func publish() {
        guard let file = Self.file, let data = try? JSONEncoder().encode(self) else { return }
        if let old = try? Data(contentsOf: file), (try? JSONDecoder().decode(Self.self, from: old)) == self { return }
        do {
            try data.write(to: file, options: .atomic)
            Self.reload()
        } catch { return }
    }

    static func reload() { WidgetCenter.shared.reloadTimelines(ofKind: kind) }

    var units: UnitChoice {
        UnitChoice(temperature: TemperatureUnit(rawValue: temperature) ?? .celsius,
                   rain: RainUnit(rawValue: rain) ?? .millimetres,
                   wind: WindUnit(rawValue: wind) ?? .kilometresPerHour)
    }
}
