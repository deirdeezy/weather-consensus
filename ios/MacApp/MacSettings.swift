import SwiftUI

struct MacSettings: View {
    @Bindable var session: MacForecastSession

    var body: some View {
        @Bindable var settings = session.settings
        NavigationStack(path: $session.settingsPath) {
            Form {
                Section("Units") {
                    Picker("Temperature", selection: $settings.temperatureUnit) {
                        Text("°C").tag(TemperatureUnit.celsius)
                        Text("°F").tag(TemperatureUnit.fahrenheit)
                    }
                    Picker("Rain", selection: $settings.rainUnit) {
                        Text("mm").tag(RainUnit.millimetres)
                        Text("in").tag(RainUnit.inches)
                    }
                    Picker("Wind", selection: $settings.windUnit) {
                        Text("km/h").tag(WindUnit.kilometresPerHour)
                        Text("mph").tag(WindUnit.milesPerHour)
                    }
                    Picker("Pressure", selection: $settings.pressureUnit) {
                        Text("kPa").tag(PressureUnit.kilopascals)
                        Text("inHg").tag(PressureUnit.inchesOfMercury)
                    }
                }
                Section("Appearance") { Toggle("Living sky", isOn: $settings.livingSky) }
                Section("Licences and credits") {
                    NavigationLink("Data and credits", value: SettingsPage.credits)
                    NavigationLink("Acknowledgements", value: SettingsPage.acknowledgements)
                    NavigationLink("Privacy policy", value: SettingsPage.privacy)
                }
            }
            .formStyle(.grouped)
            .navigationDestination(for: SettingsPage.self) { page in
                switch page {
                case .credits: CreditsScreen(model: session.model)
                case .acknowledgements: AcknowledgementsScreen(model: session.model)
                case .privacy: PrivacyScreen(model: session.model)
                case .interLicence: LicenceTextScreen(model: session.model)
                case .about: AboutScreen(model: session.model)
                }
            }
        }
        .environment(\.unitChoice, settings.units)
        .environment(\.livingSky, settings.livingSky)
        .frame(width: 580, height: 530)
        .onChange(of: session.widgetPreferences, initial: true) { _, prefs in prefs.publish() }
    }
}
