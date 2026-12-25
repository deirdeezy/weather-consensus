import SwiftUI

/// The privacy policy, in plain language, inside the app (pushed from About).
/// Provider policies and the data-flow audit are linked in the App Store handoff.
struct PrivacyScreen: View {
    let model: ForecastScreenModel

    var body: some View {
        SkyPage(model: model) {
            ForEach(PrivacyText.sections.prefix(3)) { section in sectionCard(section) }
        } right: {
            ForEach(PrivacyText.sections.dropFirst(3)) { section in sectionCard(section) }
            SkyNote { Text(verbatim: PrivacyText.updated) }
        }
        .navigationTitle(Text("Privacy policy"))
        .modifier(SettingsBar())
    }

    private func sectionCard(_ section: PrivacyText.Section) -> some View {
        SectionCard(title: section.title) {
            VStack(alignment: .leading, spacing: 10) {
                ForEach(section.paragraphs, id: \.self) { Paragraph(text: $0) }
                ForEach(section.links, id: \.url) { CardLink(title: $0.title, url: $0.url) }
            }
            .padding(.top, 4)
            .padding(.bottom, 10)
        }
    }
}

nonisolated enum LegalContact {
    static let sellerName = "[SELLER NAME]"
    static let contactEmail = "[CONTACT EMAIL]"
    static let date = "20 December 2026"
    /// The owner fills in the operator and contact before submission; until then the policy says so
    /// instead of showing placeholders to testers.
    static var isSet: Bool { !sellerName.hasPrefix("[") && !contactEmail.hasPrefix("[") }
}

nonisolated enum PrivacyText {
    struct Link: Sendable { let title: String; let url: URL }

    struct Section: Identifiable, Sendable {
        let title: String
        let paragraphs: [String]
        var links: [Link] = []
        var id: String { title }
    }

    static let githubPrivacyURL = URL(string: "https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement")!
    static let githubPagesDataURL = URL(string: "https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages#data-collection")!
    static let openMeteoPrivacyURL = URL(string: "https://open-meteo.com/en/terms")!
    static let appleMapsPrivacyURL = URL(string: "https://www.apple.com/legal/privacy/data/en/apple-maps/")!

    static let publishedDownloads = String(localized: "For named places, GitHub Pages receives a request for the catalogue, the BC weather station list, or the selected place file, and from the same site a public file of test results when those change. The host sees your internet address and the requested file name.")
    static let widgetAndMarineDownloads = String(localized: "Widgets also download forecast files for your saved place from GitHub Pages in the background. The Marine tab downloads marine files from the same GitHub Pages site.")
    static let pointForecastDownloads = String(localized: "For a town outside the catalogue or your current location, Open-Meteo receives a grid point rounded to about 1 km (0.6 mi), hourly weather fields (temperature, precipitation, cloud, snowfall, humidity, wind speed and direction), model names, dates, and your internet address, and the app checks when each model last ran. Apple Maps resolves the time zone, and Environment and Climate Change Canada receives the nearest station ID, time range and app version. Open-Meteo logs can hold coordinates and are deleted after 90 days. The app sends no town name or account identifier to Open-Meteo.")

    static let usWarnings = String(localized: "For a place in the United States, the US National Weather Service (api.weather.gov) receives the place's point, rounded to about 1 km (0.6 mi) for searches and your location, and the app version, to return its warnings.")

    static let updated = String(localized: "Last updated \(LegalContact.date)")
    #if DEBUG
    static let warnings = Section(title: String(localized: "Warning notifications"), paragraphs: [
        String(localized: "If you turn on warnings, the app sends Apple your chosen places, warning colours and whether you want notices when a warning ends. Apple stores these subscriptions in iCloud for your account and delivers public warning headlines. Cedar Sky keeps no device tokens or subscriber list.")
    ])
    #endif
    static let contact = Section(title: String(localized: "Contact"), paragraphs: LegalContact.isSet ? [
        String(localized: "Operator: \(LegalContact.sellerName). Contact: \(LegalContact.contactEmail)."),
        String(localized: "We keep support emails for up to 12 months, then delete them. To withdraw consent, turn off the feature or revoke permission. To ask for deletion, email \(LegalContact.contactEmail). Providers listed here may process data outside Canada. The app is not directed to children.")
    ] : [
        String(localized: "This is a test version. The operator and a contact email will be listed here before release.", comment: "Privacy policy, Contact, before the owner fills in the operator"),
        String(localized: "To withdraw consent, turn off the feature or revoke permission. Providers listed here may process data outside Canada. The app is not directed to children.")
    ])

    #if os(macOS)
    static let sections: [Section] = {
        var list: [Section] = [
            Section(title: String(localized: "On this Mac"), paragraphs: [
                String(localized: "We run no server that receives your personal information. Some features send limited data to the providers listed below. Settings and forecasts are saved on your device. Cedar Sky saves your units, selected place, catalogue, BC weather station list, downloaded forecasts and marine files locally. For a searched town or location forecast, only the rounded area is saved, and its forecast is saved on this device for offline use, named by rounded area, and excluded from backup. Older areas are deleted when a newer one is saved. Downloaded forecast, test result and marine files are excluded from backup. Widgets read the same saved place, units, display choices and saved forecasts from the shared app group. There are no accounts, ads, analytics or tracking.")
            ]),
            Section(title: String(localized: "Search and current location"), paragraphs: [
                String(localized: "Typing filters the places list on this Mac. Pressing Return or choosing Search Apple Maps sends the entered text to Apple. The app adds no location to the search. Apple handles Maps requests under its own policy."),
                pointForecastDownloads,
                usWarnings,
                String(localized: "Location access is optional. Approximate access works. Use current location requests one fix and matches a nearby forecast place when one is available, or loads a forecast for your rounded area. Follow me repeats this when the forecast window becomes active. Only the rounded area is saved for a location or searched town forecast. Switch Follow me off in the sidebar to stop new fixes, select a named place to stop forecasts for the saved area, or revoke access in System Settings.")
            ], links: [
                Link(title: String(localized: "Open-Meteo privacy"), url: openMeteoPrivacyURL),
                Link(title: String(localized: "Apple Maps privacy"), url: appleMapsPrivacyURL)
            ]),
        ]
        #if DEBUG
        list.append(warnings)
        #endif
        list.append(contentsOf: [
            Section(title: String(localized: "What the app downloads"), paragraphs: [
                publishedDownloads,
                widgetAndMarineDownloads,
                String(localized: "GitHub logs IP addresses for security. Opening a credit or alert link sends your browser to that site.")
            ], links: [Link(title: String(localized: "GitHub Privacy Statement"), url: githubPrivacyURL),
                       Link(title: String(localized: "GitHub Pages: data collection"), url: githubPagesDataURL)]),
            contact,
        ])
        return list
    }()
    #else
    static let sections: [Section] = {
        var list: [Section] = [
            Section(title: String(localized: "In short"), paragraphs: [
                String(localized: "We run no server that receives your personal information. Some features send limited data to the providers listed below. There are no accounts, ads, analytics or tracking. You can choose a place without giving the app access to your location."),
            ]),
            Section(title: String(localized: "What stays on your phone"), paragraphs: [
                String(localized: "Settings and forecasts are saved on your device. The app saves units, display choices, Follow me and the selected place in its settings. A new selection replaces the previous one. For a location forecast it saves only the rounded area. Device backups are controlled by iOS."),
                String(localized: "Named forecasts, test results, a list of BC weather stations and marine files are saved locally and replaced when updated. These files are excluded from backup. The last catalogue is saved in settings. Forecasts for searched towns or current location are saved on this device for offline use, named by rounded area, and excluded from backup. Older areas are deleted when a newer one is saved."),
                String(localized: "Widgets read the same saved place, units, display choices and saved forecasts from the shared app group on this device."),
            ]),
        ]
        #if DEBUG
        list.append(warnings)
        #endif
        list.append(contentsOf: [
            Section(title: String(localized: "What the app downloads"), paragraphs: [
                publishedDownloads,
                widgetAndMarineDownloads,
                String(localized: "Opening Radar loads the base map from Apple Maps and sends GeoMet the map tile areas on screen and the scan time, without sending your place name or device location or requiring location permission.")
            ]),
            Section(title: String(localized: "Place search and location"), paragraphs: [
                String(localized: "Typing filters the named-place list on your phone. Pressing Search on the keyboard or choosing Search Apple Maps sends the entered text to Apple. The app adds no location to the search. Apple handles Maps requests under its own policy."),
                pointForecastDownloads,
                usWarnings,
                String(localized: "Location access is optional. Approximate access works. Use current location requests one fix. Follow me also requests a fix when the app returns to the foreground. Switch it off in Places to stop new fixes. Select a named place to stop forecasts for the saved area. You can revoke permission in iOS Settings or delete the app to remove its local data.")
            ], links: [
                Link(title: String(localized: "Open-Meteo privacy"), url: openMeteoPrivacyURL),
                Link(title: String(localized: "Apple Maps privacy"), url: appleMapsPrivacyURL)
            ]),
            Section(title: String(localized: "What GitHub may keep"), paragraphs: [
                String(localized: "GitHub hosts these files and, like any web host, may keep standard server logs. GitHub says that when a GitHub Pages site is visited, the visitor's IP address is logged and stored for security purposes. Your phone's internet address is part of every request it makes."),
                String(localized: "GitHub does not specify a fixed retention period for these logs. The app cannot read or erase provider logs. A request can associate your internet address with a place file or forecast area. The app uses no advertising identifiers."),
            ], links: [
                Link(title: String(localized: "GitHub Privacy Statement"), url: githubPrivacyURL),
                Link(title: String(localized: "GitHub Pages: data collection"), url: githubPagesDataURL),
            ]),
            Section(title: String(localized: "Links and crash reports"), paragraphs: [
                String(localized: "Opening an alert, credit or policy link sends the browser to that site. The site receives the web request and handles it under its own policy."),
                String(localized: "Apple controls optional App Store analytics and crash sharing in Settings, Privacy & Security, Analytics & Improvements. TestFlight separately sends crash reports. The app has no analytics or crash-reporting SDK."),
            ]),
            Section(title: String(localized: "Changes"), paragraphs: [
                String(localized: "We will post changes here with a new date."),
            ]),
            contact,
        ])
        return list
    }()
    #endif
}

/// Acknowledgements (pushed from About): the font, the forecast data and the station data, with their licences.
struct AcknowledgementsScreen: View {
    let model: ForecastScreenModel

    var body: some View {
        SkyPage(model: model) {
            SectionCard(title: "Inter") {
                VStack(alignment: .leading, spacing: 8) {
                    Paragraph(text: AcknowledgementText.interCopyright)
                    Paragraph(text: AcknowledgementText.interLicence)
                    NavigationLink(value: SettingsPage.interLicence) {
                        HStack {
                            Text("Read the licence").font(.inter(15, .bold, relativeTo: .body))
                            Image(systemName: "chevron.right").font(.system(size: 12, weight: .bold))
                                .accessibilityHidden(true)
                        }
                        .foregroundStyle(CedarSkyTheme.link.color)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
                .padding(.vertical, 6)
            }
        } right: {
            SectionCard(title: "Open-Meteo") {
                VStack(alignment: .leading, spacing: 8) {
                    Paragraph(text: AcknowledgementText.openMeteo)
                    CardLink(title: "Open-Meteo.com", url: AboutText.openMeteoURL)
                    CardLink(title: String(localized: "CC BY 4.0 licence"), url: AboutText.ccByURL)
                }
                .padding(.vertical, 6)
            }
            SectionCard(title: String(localized: "Environment and Climate Change Canada")) {
                VStack(alignment: .leading, spacing: 8) {
                    Paragraph(text: AcknowledgementText.eccc)
                    #if os(iOS)
                    Paragraph(text: AcknowledgementText.radar)
                    Paragraph(text: AcknowledgementText.radarUS)
                    #endif
                    CardLink(title: String(localized: "ECCC Data Servers End-use Licence"), url: AcknowledgementText.ecccLicenceURL)
                }
                .padding(.vertical, 6)
            }
            SectionCard(title: String(localized: "Government of British Columbia")) {
                VStack(alignment: .leading, spacing: 8) {
                    Paragraph(text: AcknowledgementText.bcAir)
                    CardLink(title: String(localized: "Open Government Licence – British Columbia"), url: AboutText.oglBCURL)
                }
                .padding(.vertical, 6)
            }
        }
        .navigationTitle(Text("Acknowledgements"))
        .modifier(SettingsBar())
    }
}

nonisolated enum AcknowledgementText {
    /// Sources checked 25 Nov 2026: https://open-meteo.com/en/licence (CC BY 4.0; credit, link, say if changed),
    /// https://eccc-msc.github.io/open-data/licence/readme_en/ (attribution sentence, section 3; the licence covers
    /// all information from ECCC's data servers, real-time observations included; section 5: no use that suggests
    /// official status or endorsement),
    /// https://openfontlicense.org/ (OFL 1.1),
    /// https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc (checked 28 Nov 2026:
    /// the attribution statement; no use that suggests official status or endorsement).
    static let ecccLicenceURL = URL(string: "https://eccc-msc.github.io/open-data/licence/readme_en/")!

    static var interCopyright: String {
        // The first line of the licence file shipped with the font.
        licenceText?.split(separator: "\n").first.map(String.init)
            ?? "Copyright (c) 2016 The Inter Project Authors"
    }

    #if os(iOS)
    static let radar = String(localized: "Radar: Environment and Climate Change Canada")
    static let radarUS = String(localized: "US radar data from NOAA.")
    static let radarLicence = String(localized: "Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada.")
    #endif

    static let interLicence = String(localized: "The Inter typeface is used under the SIL Open Font License, Version 1.1. The licence ships inside the app.")
    static let openMeteo = String(localized: "Weather data by Open-Meteo.com, under the Creative Commons Attribution 4.0 International licence (CC BY 4.0). Where local station records support it, each source is corrected and weighted. Other places show the average of the available forecasts.")
    static let bcAir = String(localized: "Contains information licensed under the Open Government Licence – British Columbia. The current temperature and humidity combine readings from the BC Ministry of Environment's air monitoring stations near the place (the Province's unverified data) with the ECCC station. Cedar Sky is not an official Government of British Columbia product, and the Province does not endorse it.")
    static let eccc = String(localized: "Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Station observations (the real-time latest observation and the records we check forecasts against) and the 1991 to 2020 climate normals come from ECCC. Cedar Sky is not an official ECCC product, and ECCC does not endorse it.")

    /// The OFL text bundled with the font (`Fonts/Inter-OFL.txt`).
    static var licenceText: String? {
        guard let url = Bundle.main.url(forResource: "Inter-OFL", withExtension: "txt") else { return nil }
        return try? String(contentsOf: url, encoding: .utf8)
    }
}

/// The full Inter licence, as shipped in the app bundle.
struct LicenceTextScreen: View {
    let model: ForecastScreenModel

    var body: some View {
        SkyPage(model: model) {
            Card {
                Text(verbatim: AcknowledgementText.licenceText ?? ValueText.missing)
                    .font(.inter(13, .regular, relativeTo: .footnote))
                    .foregroundStyle(Color.white)
                    .fixedSize(horizontal: false, vertical: true)
                    .textSelection(.enabled)
            }
        } right: {
            EmptyView()
        }
        .navigationTitle(Text("SIL Open Font License"))
        .modifier(SettingsBar())
    }
}

#if DEBUG
#Preview("Privacy policy") {
    NavigationStack { PrivacyScreen(model: .previewFixture()) }
        .environment(\.nowOverride, PreviewClock.afternoon)
}

#Preview("Acknowledgements") {
    NavigationStack { AcknowledgementsScreen(model: .previewFixture()) }
        .environment(\.nowOverride, PreviewClock.fresh)
}
#endif
