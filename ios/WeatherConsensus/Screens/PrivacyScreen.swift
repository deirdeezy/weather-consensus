import SwiftUI

/// The privacy policy, in plain language, inside the app (pushed from About).
/// GitHub's wording checked 25 Nov 2026: GitHub Pages, "About GitHub Pages", Data collection
/// (https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages#data-collection), and the
/// GitHub General Privacy Statement, effective 27 Apr 2026
/// (https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).
/// Apple's crash sharing checked 25 Nov 2026: https://www.apple.com/legal/privacy/data/en/app-analytics/ and
/// https://help.apple.com/xcode/mac/current/en.lproj/deve2819c518.html (TestFlight sends crash data automatically).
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
        .modifier(NavyBar())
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

    static let updated = String(localized: "Last updated 29 November 2026", comment: "Privacy policy date")

    static let sections: [Section] = [
        Section(title: String(localized: "In short"), paragraphs: [
            String(localized: "There are no accounts, ads, analytics or tracking. You can use a published place without giving the app access to your location."),
        ]),
        Section(title: String(localized: "What stays on your phone"), paragraphs: [
            String(localized: "Your settings and selected place are stored only on this phone. For a location forecast, the saved selection contains the rounded area. A new selection replaces the previous one."),
            String(localized: "Published forecasts, their test results and the last available catalogue are saved on this phone for offline use. Removing the app deletes them."),
        ]),
        Section(title: String(localized: "What the app downloads"), paragraphs: [
            String(localized: "For named places, GitHub Pages receives a request for the catalogue or selected place file, and from the same site a public file of test results when those change. The host sees your internet address and the requested file name."),
        ]),
        Section(title: String(localized: "Place search and location"), paragraphs: [
            String(localized: "The named-place list is searched on your phone. Choosing Search Apple Maps sends the town search to Apple. This app does not attach your location to the search."),
            String(localized: "For a town outside the catalogue or when you use your current location, the phone requests forecasts directly from Open-Meteo. It sends a grid point rounded to about 1 km and the provider sees your internet address. Troubleshooting logs can include those coordinates and are deleted after 90 days."),
            String(localized: "Location access is optional. Approximate access works. Follow me requests a single fix when you open or return to the app. It does not track movement in the background. Switch it off in Places.")
        ], links: [
            Link(title: "Open-Meteo privacy", url: URL(string: "https://open-meteo.com/en/terms")!),
            Link(title: "Apple Maps privacy", url: URL(string: "https://www.apple.com/legal/privacy/data/en/apple-maps/")!)
        ]),
        Section(title: String(localized: "What GitHub may keep"), paragraphs: [
            String(localized: "GitHub hosts these files and, like any web host, may keep standard server logs. GitHub says that when a GitHub Pages site is visited, the visitor's IP address is logged and stored for security purposes. Your phone's internet address is part of every request it makes."),
            String(localized: "Those logs are GitHub's. This app has no access to them."),
        ], links: [
            Link(title: String(localized: "GitHub Privacy Statement"), url: githubPrivacyURL),
            Link(title: String(localized: "GitHub Pages: data collection"), url: githubPagesDataURL),
        ]),
        Section(title: String(localized: "Links and crash reports"), paragraphs: [
            String(localized: "Links in the app, such as credits and licences, open in your browser. Those sites have their own privacy policies."),
            String(localized: "If you have turned on Share With App Developers (Settings, Privacy & Security, Analytics & Improvements), Apple may share crash reports and usage statistics for this app with its developer. Test builds from TestFlight send crash reports to the developer. That is Apple's feature, under Apple's privacy policy; the app adds nothing of its own."),
        ]),
        Section(title: String(localized: "Changes"), paragraphs: [
            String(localized: "If this policy changes, the new version comes with an app update."),
        ]),
    ]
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
                        .foregroundStyle(Color(Palette.link))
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
        .modifier(NavyBar())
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

    static let interLicence = String(localized: "The Inter typeface is used under the SIL Open Font License, Version 1.1. The licence ships inside the app.")
    static let openMeteo = String(localized: "Weather data by Open-Meteo.com, under the Creative Commons Attribution 4.0 International licence (CC BY 4.0). Where local station records support it, each source is corrected and weighted. Other places show the average of the available forecasts.")
    static let bcAir = String(localized: "Contains information licensed under the Open Government Licence – British Columbia. The current temperature and humidity blend readings from the BC Ministry of Environment's air monitoring stations near the place (the Province's unverified data) with the ECCC station. Weather Consensus is not an official Government of British Columbia product, and the Province does not endorse it.")
    static let eccc = String(localized: "Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Station observations (the real-time latest observation and the records we check forecasts against) and the 1991 to 2020 climate normals come from ECCC. Weather Consensus is not an official ECCC product, and ECCC does not endorse it.")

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
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
                    .textSelection(.enabled)
            }
        } right: {
            EmptyView()
        }
        .navigationTitle(Text("SIL Open Font License"))
        .modifier(NavyBar())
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
