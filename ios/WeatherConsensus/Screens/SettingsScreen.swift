import SwiftUI

/// Pages pushed inside the Settings sheet.
enum SettingsPage: String, Hashable {
    case about, faq, privacy, acknowledgements, interLicence, credits
}

/// Settings, opened by the gear on the Weather tab, from the design canvas artboard `Settings.dc.html`.
/// Only what works today: the place, units, living sky, links into Consensus and About.
/// Warning subscriptions are account-wide. Units and display choices use local AppSettings.
#if os(iOS)
struct SettingsScreen: View {
    let model: ForecastScreenModel
    @Bindable var settings: AppSettings
    let savedPlaces: [ForecastChoice]
    var openTab: (ContentView.TabID) -> Void = { _ in }

    @Environment(\.dismiss) private var dismiss
    /// Owned by the app shell, which clears it each time the gear opens Settings.
    @Binding var path: [SettingsPage]

    init(model: ForecastScreenModel, settings: AppSettings, path: Binding<[SettingsPage]> = .constant([]),
         savedPlaces: [ForecastChoice] = [.kitimat], openTab: @escaping (ContentView.TabID) -> Void = { _ in }) {
        self.model = model
        self.settings = settings
        self.savedPlaces = savedPlaces
        self.openTab = openTab
        _path = path
    }

    var body: some View {
        NavigationStack(path: $path) {
            SkyPage(model: model) {
                SettingsCards.Left(model: model, settings: settings, openPlaces: { openTab(.places) })
            } right: {
                #if DEBUG
                WarningSettingsCard(saved: savedPlaces)
                #endif
                SettingsCards.Right(model: model, openConsensus: { openTab(.consensus) })
            }
            .navigationTitle(Text("Settings"))
            .modifier(SettingsBar())
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            .navigationDestination(for: SettingsPage.self) { page in
                switch page {
                case .about: AboutScreen(model: model, openConsensus: { openTab(.consensus) })
                case .faq: FAQScreen(model: model, openConsensus: { openTab(.consensus) })
                case .privacy: PrivacyScreen(model: model)
                case .acknowledgements: AcknowledgementsScreen(model: model)
                case .interLicence: LicenceTextScreen(model: model)
                case .credits: CreditsScreen(model: model)
                }
            }
        }
    }
}

#endif

/// Every Settings string that is built, not fixed.
nonisolated enum SettingsText {
    static let noAds = String(localized: "No ads, no tracking, no account")
    static let placesStay = String(localized: "Your places are saved on this device")
    static let placesStayHere = String(localized: "Your places stay on this Mac")
    static let livingSkyDetail = String(localized: "On: the background follows the time of day at the place. Off: a calm, fixed sky.",
                                        comment: "Settings, under the Living sky switch")
    /// "Certainty means the chance the high lands within 2 °C of our number." In the chosen unit only.
    static func certaintyNote(_ unit: TemperatureUnit) -> String {
        String(localized: "Certainty means the chance the high lands within \(CertaintyText.band(unit)) of our number.",
               comment: "Settings, under the units. Value: the Certainty band in the chosen unit.")
    }

    /// The place in the file; "Kitimat" (the only place) before the first file arrives.
    static func placeName(_ forecast: PlaceForecast?) -> String {
        forecast?.place.name ?? String(localized: "Kitimat", comment: "Place name")
    }

    /// "9 models and the normal", counted from the file's sources.
    static func sourcesValue(_ forecast: PlaceForecast) -> String {
        let models = forecast.modelIDs.count
        let hasNormal = forecast.sources.contains { $0.id == "normal" }
        return switch (models == 1, hasNormal) {
        case (true, false): String(localized: "1 model")
        case (true, true): String(localized: "1 model and the normal")
        case (false, false): String(localized: "\(models) models", comment: "Settings, Sources row; counted from the file")
        case (false, true): String(localized: "\(models) models and the normal", comment: "Settings, Sources row; counted from the file")
        }
    }

    /// "Weather Consensus 0.1 (1)", version and build from the app bundle.
    static func footer(version: String) -> String {
        String(localized: "Weather Consensus \(version)", comment: "Settings footer. The value is the version and build, e.g. 1.0 (1).")
    }
}

#if DEBUG && os(iOS)
#Preview("Settings") {
    @Previewable @State var path: [SettingsPage] = []
    SettingsScreen(model: .previewFixture(), settings: AppSettings(defaults: .preview), path: $path)
        .environment(\.nowOverride, PreviewClock.afternoon)
}

#Preview("Settings, night, °F", traits: .portrait) {
    let settings = AppSettings(defaults: .preview)
    settings.temperatureUnit = .fahrenheit
    return SettingsScreen(model: .previewFixture(), settings: settings)
        .environment(\.nowOverride, PreviewClock.fresh)
}

#Preview("Settings, largest text") {
    SettingsScreen(model: .previewFixture(), settings: AppSettings(defaults: .preview))
        .environment(\.nowOverride, PreviewClock.afternoon)
        .dynamicTypeSize(.accessibility5)
}

#Preview("Settings, iPhone Duo unfolded", traits: .fixedLayout(width: 951, height: 669)) {
    SettingsScreen(model: .previewFixture(), settings: AppSettings(defaults: .preview))
        .environment(\.nowOverride, PreviewClock.afternoon)
        .environment(\.horizontalSizeClass, .regular)
}

#endif

#if DEBUG
extension UserDefaults {
    /// A throwaway store for previews, so they never touch the app's real settings.
    static var preview: UserDefaults {
        let name = "preview-\(UUID().uuidString)"
        return UserDefaults(suiteName: name)!
    }
}
#endif
