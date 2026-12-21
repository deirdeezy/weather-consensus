import SwiftUI

struct MacSettings: View {
    @Bindable var session: MacForecastSession
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        @Bindable var settings = session.settings
        GeometryReader { area in
            NavigationStack(path: $session.settingsPath) {
                SkyPage(model: session.model) {
                    SettingsCards.Left(model: session.model, settings: settings, openPlaces: openPlaces)
                } right: {
                    #if DEBUG
                    WarningSettingsCard(saved: session.places.catalogue.filter { session.savedIDs.contains($0.placeID ?? "") })
                    #endif
                    SettingsCards.Right(model: session.model, openConsensus: openConsensus)
                }
                .navigationTitle(Text("Settings"))
                .modifier(SettingsBar())
                .navigationDestination(for: SettingsPage.self) { page in
                    switch page {
                    case .credits: CreditsScreen(model: session.model)
                    case .acknowledgements: AcknowledgementsScreen(model: session.model)
                    case .privacy: PrivacyScreen(model: session.model)
                    case .interLicence: LicenceTextScreen(model: session.model)
                    case .about: AboutScreen(model: session.model, openConsensus: openConsensus)
                    case .faq: FAQScreen(model: session.model, openConsensus: openConsensus)
                    }
                }
            }
            .toggleStyle(.switch)
            .environment(\.wideForecastDetail, area.size.width >= 680)
        }
        .preferredColorScheme(.dark)
        .environment(\.unitChoice, settings.units)
        .environment(\.livingSky, settings.livingSky)
        .frame(minWidth: 640, idealWidth: 760, minHeight: 560, idealHeight: 680)
        .onChange(of: session.widgetPreferences, initial: true) { _, prefs in prefs.publish() }
    }

    private func openPlaces() {
        session.page = .weather
        openWindow(id: "forecast")
    }

    private func openConsensus() {
        session.page = .consensus
        openWindow(id: "forecast")
    }
}
