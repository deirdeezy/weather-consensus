import Foundation
import WidgetKit

/// Only named, published places can make a network request from a widget.
nonisolated struct WidgetPlace: Codable, Equatable, Identifiable, Sendable {
    let id: String?
    let name: String

    static let kitimat = Self(id: "kitimat", name: "Kitimat")
}

nonisolated struct WidgetPreferences: Codable, Equatable, Sendable {
    var selected: WidgetPlace = .kitimat
    var places: [WidgetPlace] = [.kitimat]
    var temperature = TemperatureUnit.celsius.rawValue
    var rain = RainUnit.millimetres.rawValue
    var livingSky = true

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

    static func load() -> Self {
        guard let file, let data = try? Data(contentsOf: file),
              let saved = try? JSONDecoder().decode(Self.self, from: data) else { return Self() }
        return saved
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
                   rain: RainUnit(rawValue: rain) ?? .millimetres)
    }
}
