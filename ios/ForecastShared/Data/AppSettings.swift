import Foundation
import Observation
import SwiftUI

/// Temperature unit for every high, low and temperature value. The published file is always deg C.
nonisolated enum TemperatureUnit: String, CaseIterable, Sendable {
    case celsius, fahrenheit
}

/// Unit for precipitation amounts. The published file is always mm.
nonisolated enum RainUnit: String, CaseIterable, Sendable {
    case millimetres, inches
}

/// Unit for wind and gusts. The published file is always km/h.
nonisolated enum WindUnit: String, CaseIterable, Sendable {
    case kilometresPerHour, milesPerHour
}

/// Unit for air pressure. The published file is always kPa.
nonisolated enum PressureUnit: String, CaseIterable, Sendable {
    case kilopascals, inchesOfMercury
}

/// The units the screens draw with, read from `AppSettings` and passed down the view tree.
nonisolated struct UnitChoice: Equatable, Sendable {
    var temperature: TemperatureUnit = .celsius
    var rain: RainUnit = .millimetres
    var wind: WindUnit = .kilometresPerHour
    var pressure: PressureUnit = .kilopascals

    /// Deg C, mm, km/h and kPa.
    static let metric = UnitChoice()

    private static let usRegions: Set<String> = ["US", "AS", "GU", "MP", "PR", "UM", "VI"]

    /// What the units start as, before any choice: US units in the US, miles per hour with deg C in the UK,
    /// else metric. The region is the one in the device's Settings. Mirrors `regionalSettings()` in
    /// `web/js/settings.js`, which only has the device's time zone to go by.
    static func regional(_ region: Locale.Region?) -> UnitChoice {
        guard let code = region?.identifier else { return .metric }
        if usRegions.contains(code) {
            return UnitChoice(temperature: .fahrenheit, rain: .inches, wind: .milesPerHour, pressure: .inchesOfMercury)
        }
        return code == "GB" ? UnitChoice(wind: .milesPerHour) : .metric
    }
}

extension EnvironmentValues {
    /// Units for every value on screen. Default: deg C and mm.
    @Entry var unitChoice: UnitChoice = .metric
    /// Living sky on (time of day at the place) or off (a calm, fixed sky).
    @Entry var livingSky: Bool = true
}

/// The app's settings. Stored on this phone only, in the app's own `UserDefaults`: never synced,
/// never sent anywhere (no iCloud key-value store, no network). Defaults: the region's units, living sky on.
@Observable
final class AppSettings {
    enum Key {
        static let temperatureUnit = "temperatureUnit"
        static let rainUnit = "rainUnit"
        static let windUnit = "windUnit"
        static let pressureUnit = "pressureUnit"
        static let livingSky = "livingSky"
        static let all = [temperatureUnit, rainUnit, windUnit, pressureUnit, livingSky]
    }

    @ObservationIgnored private let defaults: UserDefaults

    var temperatureUnit: TemperatureUnit {
        didSet { defaults.set(temperatureUnit.rawValue, forKey: Key.temperatureUnit) }
    }

    var rainUnit: RainUnit {
        didSet { defaults.set(rainUnit.rawValue, forKey: Key.rainUnit) }
    }

    var windUnit: WindUnit {
        didSet { defaults.set(windUnit.rawValue, forKey: Key.windUnit) }
    }

    var pressureUnit: PressureUnit {
        didSet { defaults.set(pressureUnit.rawValue, forKey: Key.pressureUnit) }
    }

    var livingSky: Bool {
        didSet { defaults.set(livingSky, forKey: Key.livingSky) }
    }

    /// Reads what was saved; anything missing or unreadable falls back to the region's default, which is not
    /// written, so only a choice the person made is ever stored.
    init(defaults: UserDefaults = .standard, region: Locale.Region? = Locale.current.region) {
        let start = UnitChoice.regional(region)
        self.defaults = defaults
        temperatureUnit = defaults.string(forKey: Key.temperatureUnit).flatMap(TemperatureUnit.init(rawValue:)) ?? start.temperature
        rainUnit = defaults.string(forKey: Key.rainUnit).flatMap(RainUnit.init(rawValue:)) ?? start.rain
        windUnit = defaults.string(forKey: Key.windUnit).flatMap(WindUnit.init(rawValue:)) ?? start.wind
        pressureUnit = defaults.string(forKey: Key.pressureUnit).flatMap(PressureUnit.init(rawValue:)) ?? start.pressure
        livingSky = defaults.object(forKey: Key.livingSky) == nil ? true : defaults.bool(forKey: Key.livingSky)
    }

    var units: UnitChoice {
        UnitChoice(temperature: temperatureUnit, rain: rainUnit, wind: windUnit, pressure: pressureUnit)
    }
}

/// The app's version and build number, read from the bundle (never typed into the source).
nonisolated enum AppVersion {
    /// "0.1 (1)": marketing version, then the build number in brackets.
    static func text(info: [String: Any]?) -> String {
        let version = info?["CFBundleShortVersionString"] as? String ?? "?"
        let build = info?["CFBundleVersion"] as? String
        return build.map { "\(version) (\($0))" } ?? version
    }

    static var current: String { text(info: Bundle.main.infoDictionary) }
}
