import SwiftUI

/// Shared Settings cards for iPhone and Mac, split into left and right columns for `SkyPage`.
struct SettingsCards: View {
    let model: ForecastScreenModel
    @Bindable var settings: AppSettings
    var openPlaces: () -> Void = {}
    var openConsensus: () -> Void = {}

    var body: some View {
        SkyPage(model: model) {
            Left(model: model, settings: settings, openPlaces: openPlaces)
        } right: {
            Right(model: model, openConsensus: openConsensus)
        }
    }

    struct Left: View {
        let model: ForecastScreenModel
        @Bindable var settings: AppSettings
        var openPlaces: () -> Void = {}

        @AppStorage("expandedPlaces") private var expandedPlaces = true

        init(model: ForecastScreenModel, settings: AppSettings, openPlaces: @escaping () -> Void = {}) {
            self.model = model
            self.settings = settings
            self.openPlaces = openPlaces
        }

        var body: some View {
            placesCard
            unitsCard
            lookCard
        }

        private var placesCard: some View {
            SectionCard(title: String(localized: "Places")) {
                Button { openPlaces() } label: {
                    SettingsRowLabel(title: SettingsText.placeName(model.forecast),
                                     subtitle: model.forecast.map { PlacesText.checkPill($0.place) }) {
                        ChipIcon(systemImage: "location.circle", colours: ChipColours.blue)
                    }
                }
                .buttonStyle(.plain)
                .accessibilityHint(Text("Opens the Places tab"))
                Toggle(isOn: $expandedPlaces) {
                    HStack(spacing: 8) {
                        Text("Place search and location")
                        BetaPill()
                    }
                }
                .frame(minHeight: 44)
            }
        }

        private var unitsCard: some View {
            SectionCard(title: String(localized: "Units")) {
                UnitSegments(title: String(localized: "Temperature"),
                             options: [(.celsius, "°C", String(localized: "Celsius")),
                                       (.fahrenheit, "°F", String(localized: "Fahrenheit"))],
                             selection: $settings.temperatureUnit)
                RowDivider()
                UnitSegments(title: String(localized: "Rain"),
                             options: [(.millimetres, "mm", String(localized: "millimetres")),
                                       (.inches, "in", String(localized: "inches"))],
                             selection: $settings.rainUnit)
                RowDivider()
                UnitSegments(title: String(localized: "Wind"),
                             options: [(.kilometresPerHour, "km/h", String(localized: "kilometres per hour")),
                                       (.milesPerHour, "mph", String(localized: "miles per hour"))],
                             selection: $settings.windUnit)
                RowDivider()
                UnitSegments(title: String(localized: "Pressure"),
                             options: [(.kilopascals, "kPa", String(localized: "kilopascals")),
                                       (.inchesOfMercury, "inHg", String(localized: "inches of mercury"))],
                             selection: $settings.pressureUnit)
                RowDivider()
                Text(verbatim: SettingsText.certaintyNote(settings.temperatureUnit))
                    .font(.inter(13, .regular, relativeTo: .footnote))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.vertical, 10)
            }
        }

        private var lookCard: some View {
            SectionCard(title: String(localized: "Look and feel")) {
                Toggle(isOn: $settings.livingSky) {
                    SettingsRowLabel(title: String(localized: "Living sky"), subtitle: SettingsText.livingSkyDetail,
                                     showsChevron: false) {
                        ChipIcon(systemImage: "cloud.sun", colours: ChipColours.sky)
                    }
                }
                .tint(Color(Palette.tierHigh))
                .frame(minHeight: 72)
            }
        }
    }

    struct Right: View {
        let model: ForecastScreenModel
        var openConsensus: () -> Void = {}

        init(model: ForecastScreenModel, openConsensus: @escaping () -> Void = {}) {
            self.model = model
            self.openConsensus = openConsensus
        }

        var body: some View {
            consensusCard
            aboutCard
            licencesCard
            SkyNote { Text(verbatim: SettingsText.footer(version: AppVersion.current)) }
        }

        private var consensusCard: some View {
            SectionCard(title: String(localized: "Consensus")) {
                Button { openConsensus() } label: {
                    SettingsRowLabel(title: String(localized: "How Consensus works")) {
                        ChipIcon(fill: ChipColours.grey.fill) { ThreeCircles() }
                    }
                }
                .buttonStyle(.plain)
                .accessibilityHint(Text("Opens the Consensus tab"))
                RowDivider()
                Button { openConsensus() } label: {
                    SettingsRowLabel(title: String(localized: "Sources"),
                                     subtitle: model.forecast.map(SettingsText.sourcesValue) ?? ValueText.missing) {
                        ChipIcon(systemImage: "chart.bar", colours: ChipColours.green)
                    }
                }
                .buttonStyle(.plain)
                .accessibilityHint(Text("Opens the Consensus tab"))
            }
        }

        /// Below the settings (owner, 29 Nov 2026): where the sources, licences and privacy policy live, instead of
        /// a card on every forecast screen.
        private var licencesCard: some View {
            SectionCard(title: String(localized: "Licences and credits")) {
                NavigationLink(value: SettingsPage.credits) {
                    SettingsRowLabel(title: String(localized: "Data and credits"),
                                     subtitle: String(localized: "Forecast sources, stations and their licences")) {
                        ChipIcon(systemImage: "cloud.sun", colours: ChipColours.blue)
                    }
                }
                .buttonStyle(.plain)
                RowDivider()
                NavigationLink(value: SettingsPage.acknowledgements) {
                    SettingsRowLabel(title: String(localized: "Acknowledgements")) {
                        ChipIcon(systemImage: "text.book.closed", colours: ChipColours.violet)
                    }
                }
                .buttonStyle(.plain)
                RowDivider()
                NavigationLink(value: SettingsPage.privacy) {
                    SettingsRowLabel(title: String(localized: "Privacy policy")) {
                        ChipIcon(systemImage: "hand.raised", colours: ChipColours.green)
                    }
                }
                .buttonStyle(.plain)
            }
        }

        private var aboutCard: some View {
            SectionCard(title: String(localized: "About")) {
                NavigationLink(value: SettingsPage.faq) {
                    SettingsRowLabel(title: FAQText.title) {
                        ChipIcon(systemImage: "questionmark.circle", colours: ChipColours.blue)
                    }
                }
                .buttonStyle(.plain)
                RowDivider()
                NavigationLink(value: SettingsPage.about) {
                    SettingsRowLabel(title: String(localized: "About Weather Consensus")) {
                        ChipIcon(systemImage: "info.circle", colours: ChipColours.blue)
                    }
                }
                .buttonStyle(.plain)
                RowDivider()
                SettingsRowLabel(title: SettingsText.noAds, subtitle: Self.placesStaySubtitle, showsChevron: false) {
                    ChipIcon(systemImage: "checkmark.shield", colours: ChipColours.green)
                }
                .accessibilityElement(children: .combine)
            }
        }

        private static var placesStaySubtitle: String {
            #if os(macOS)
            SettingsText.placesStayHere
            #else
            SettingsText.placesStay
            #endif
        }
    }
}
