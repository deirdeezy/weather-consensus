import SwiftUI

/// About, pushed from Settings. Brand hero, How it works strip, Why it exists, Promise tiles,
/// Questions and answers, More links and footer, laid out in one or two columns via `SkyPage`.
struct AboutScreen: View {
    @AppStorage("lastRefreshProblem") private var lastProblem = ""
    let model: ForecastScreenModel
    var openConsensus: () -> Void = {}

    var body: some View {
        SkyPage(model: model) {
            AboutBrandHero()
            HowItWorksStrip(modelCount: model.forecast?.modelIDs.count, openConsensus: openConsensus)
            Card(padding: EdgeInsets(top: 18, leading: 16, bottom: 18, trailing: 16)) {
                VStack(alignment: .leading, spacing: 10) {
                    capsHead(String(localized: "Why it exists"))
                    Paragraph(text: AboutText.why)
                }
            }
        } right: {
            PromiseTiles()
            Card(padding: EdgeInsets(top: 6, leading: 14, bottom: 6, trailing: 14)) {
                NavigationLink(value: SettingsPage.faq) {
                    SettingsRowLabel(title: FAQText.title) {
                        ChipIcon(systemImage: "questionmark.circle", colours: ChipColours.blue)
                    }
                }
                .buttonStyle(.plain)
            }
            SectionCard(title: String(localized: "More")) {
                NavigationLink(value: SettingsPage.credits) {
                    SettingsRowLabel(title: String(localized: "Data and credits")) {
                        ChipIcon(systemImage: "cloud.sun", colours: ChipColours.blue)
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
                RowDivider()
                NavigationLink(value: SettingsPage.acknowledgements) {
                    SettingsRowLabel(title: String(localized: "Acknowledgements")) {
                        ChipIcon(systemImage: "text.book.closed", colours: ChipColours.violet)
                    }
                }
                .buttonStyle(.plain)
            }
            SkyNote {
                HStack(spacing: 8) {
                    MountainGlyph().frame(width: 40, height: 13)
                    Text(verbatim: AboutText.madeIn)
                }
            }
            .frame(maxWidth: .infinity)
            .accessibilityElement(children: .combine)
            if !lastProblem.isEmpty {
                Text("Last refresh problem: \(lastProblem)")
                    .font(.inter(12, .regular, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
            }
        }
        .navigationTitle(Text("About"))
        .modifier(SettingsBar())
    }

    private func capsHead(_ text: String) -> some View {
        Text(verbatim: text.uppercased())
            .font(.inter(12.5, .extraBold, relativeTo: .caption))
            .tracking(0.9)
            .foregroundStyle(CedarSkyTheme.secondary)
            .accessibilityAddTraits(.isHeader)
    }
}

/// Brand hero panel: the cedar sky gradient (0x2F8AAB to 0x0D3942) with its 0xA8CCFF glow,
/// the two mountain ridges along the bottom edge, 120 pt AppMark with a soft glow, app name (only ™ on the page),
/// tagline, and version capsule pill. Static (no motion).
private struct AboutBrandHero: View {
    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 28, style: .continuous)
        VStack(spacing: 8) {
            ZStack {
                Circle()
                    .fill(RadialGradient(
                        colors: [Color(RGB(0xA8CCFF)).opacity(0.38), Color(RGB(0xA8CCFF)).opacity(0)],
                        center: .center, startRadius: 20, endRadius: 86
                    ))
                    .frame(width: 164, height: 164)
                    .accessibilityHidden(true)
                AppMark()
                    .frame(width: 120, height: 120)
                    .shadow(color: Color(Palette.ink).opacity(0.35), radius: 14, y: 10)
            }
            Text(verbatim: AboutText.appName)
                .font(.inter(28, .extraBold, relativeTo: .largeTitle))
                .tracking(-0.5)
                .foregroundStyle(.white)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityLabel(Text(verbatim: "Cedar Sky"))
                .accessibilityAddTraits(.isHeader)
            Text(verbatim: AboutText.tagline)
                .font(.inter(17, .semibold, relativeTo: .headline))
                .foregroundStyle(Color.white)
                .fixedSize(horizontal: false, vertical: true)
            Text(verbatim: AboutText.version(AppVersion.current))
                .font(.inter(13, .semibold, relativeTo: .footnote))
                .foregroundStyle(CedarSkyTheme.secondary)
                .padding(.horizontal, 12)
                .padding(.vertical, 5)
                .background(Capsule().fill(CedarSkyTheme.navyDeep.color.opacity(0.75)))
                .overlay(Capsule().strokeBorder(Color.white.opacity(0.18), lineWidth: 1))
                .padding(.top, 4)
        }
        .multilineTextAlignment(.center)
        .padding(.horizontal, 20)
        .padding(.top, 22)
        .padding(.bottom, 24)
        .frame(maxWidth: .infinity)
        .background(AboutHeroBackdrop())
        .clipShape(shape)
        .overlay(shape.strokeBorder(Color.white.opacity(0.16), lineWidth: 1))
        .shadow(color: Color(Palette.ink).opacity(0.28), radius: 14, y: 10)
    }
}

/// The sky, soft glow and two mountain ridges behind the brand hero.
private struct AboutHeroBackdrop: View {
    var body: some View {
        Canvas { context, size in
            let full = CGRect(origin: .zero, size: size)
            context.fill(Path(full), with: .linearGradient(
                Gradient(colors: [Color(RGB(0x2F8AAB)), Color(RGB(0x0D3942))]),
                startPoint: .zero, endPoint: CGPoint(x: 0, y: size.height)))
            context.fill(Path(full), with: .radialGradient(
                Gradient(colors: [Color(RGB(0xA8CCFF)).opacity(0.35), Color(RGB(0xA8CCFF)).opacity(0)]),
                center: CGPoint(x: size.width / 2, y: min(size.height * 0.34, 118)),
                startRadius: 0, endRadius: max(size.width, size.height) * 0.65))
            let ridgeScale = min(size.height * 0.34, 116) / 330
            context.fill(Self.ridge(
                [(0, 862), (150, 752), (262, 820), (420, 694), (560, 802), (690, 718), (820, 810), (1024, 704)],
                size: size, scale: ridgeScale
            ), with: .color(Color(RGB(0x1A5755))))
            context.fill(Self.ridge(
                [(0, 936), (180, 842), (330, 904), (500, 818), (660, 908), (820, 846), (1024, 926)],
                size: size, scale: ridgeScale
            ), with: .color(Color(RGB(0x0F4240))))
        }
        .accessibilityHidden(true)
    }

    private static func ridge(_ points: [(Double, Double)], size: CGSize, scale: Double) -> Path {
        Path { path in
            func point(_ p: (Double, Double)) -> CGPoint {
                CGPoint(x: (p.0 / 1024) * size.width, y: size.height - (1024 - p.1) * scale)
            }
            path.move(to: point(points[0]))
            for p in points.dropFirst() { path.addLine(to: point(p)) }
            path.addLine(to: CGPoint(x: size.width, y: size.height))
            path.addLine(to: CGPoint(x: 0, y: size.height))
            path.closeSubpath()
        }
    }
}

/// Three compact steps ("Gather", "Check", "Answer") in one card. Tapping opens How Consensus works.
private struct HowItWorksStrip: View {
    let modelCount: Int?
    let openConsensus: () -> Void

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @ScaledMetric(relativeTo: .body) private var iconSize: CGFloat = 38

    var body: some View {
        let big = dynamicTypeSize.isAccessibilitySize
        Button(action: openConsensus) {
            Card(padding: EdgeInsets(top: 16, leading: 16, bottom: 16, trailing: 16)) {
                VStack(alignment: .leading, spacing: 14) {
                    HStack(spacing: 8) {
                        Text(verbatim: AboutText.howItWorksHead.uppercased())
                            .font(.inter(12.5, .extraBold, relativeTo: .caption))
                            .tracking(0.9)
                            .foregroundStyle(CedarSkyTheme.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 0)
                        Image(systemName: "chevron.right")
                            .font(.system(size: 13, weight: .bold))
                            .foregroundStyle(CedarSkyTheme.secondary)
                            .accessibilityHidden(true)
                    }

                    let layout = big
                        ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
                        : AnyLayout(HStackLayout(alignment: .top, spacing: 10))
                    layout {
                        step(
                            icon: "square.stack.3d.up",
                            colours: ChipColours.brandYellow,
                            title: AboutText.gatherTitle,
                            subtitle: AboutText.gatherSubtitle(modelCount: modelCount),
                            horizontal: big
                        )
                        step(
                            icon: "checkmark.seal",
                            colours: ChipColours.brandCoral,
                            title: AboutText.checkTitle,
                            subtitle: AboutText.checkSubtitle,
                            horizontal: big
                        )
                        step(
                            icon: "percent",
                            colours: ChipColours.brandCyan,
                            title: AboutText.answerTitle,
                            subtitle: AboutText.answerSubtitle,
                            horizontal: big
                        )
                    }
                }
            }
            .contentShape(RoundedRectangle(cornerRadius: 28, style: .continuous))
        }
        .buttonStyle(.plain)
        .accessibilityHint(Text("Opens the Consensus tab"))
    }

    @ViewBuilder
    private func step(icon: String, colours: (fill: RGB, ink: RGB), title: String, subtitle: String,
                      horizontal: Bool) -> some View {
        let badge = Image(systemName: icon)
            .resizable().scaledToFit()
            .fontWeight(.semibold)
            .foregroundStyle(Color(colours.ink))
            .frame(width: iconSize * 0.48, height: iconSize * 0.48)
            .frame(width: iconSize, height: iconSize)
            .background(Circle().fill(Color(colours.fill)))
            .accessibilityHidden(true)

        if horizontal {
            HStack(alignment: .center, spacing: 12) {
                badge
                VStack(alignment: .leading, spacing: 3) {
                    Text(verbatim: title)
                        .font(.inter(18, .extraBold, relativeTo: .headline))
                        .foregroundStyle(.white)
                        .fixedSize(horizontal: false, vertical: true)
                    Text(verbatim: subtitle)
                        .font(.inter(12, .regular, relativeTo: .caption))
                        .foregroundStyle(CedarSkyTheme.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
            }
        } else {
            // Owner, 10 Dec 2026: the step names must stand out from the line under them.
            VStack(spacing: 4) {
                badge.padding(.bottom, 4)
                Text(verbatim: title)
                    .font(.inter(18, .extraBold, relativeTo: .headline))
                    .foregroundStyle(.white)
                    .fixedSize(horizontal: false, vertical: true)
                Text(verbatim: subtitle)
                    .font(.inter(12, .regular, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .multilineTextAlignment(.center)
            .frame(maxWidth: .infinity)
        }
    }
}

/// Data and credits, from the menu's Licences and credits (owner, 29 Nov 2026): who makes the forecasts,
/// who delivers them, what checks them, and each licence statement for the place on screen.
struct CreditsScreen: View {
    let model: ForecastScreenModel

    var body: some View {
        SkyPage(model: model) {
            SourcesCard(model: model)
        } right: {
            if let credits = model.forecast?.credits, !credits.isEmpty {
                SectionCard(title: String(localized: "Licence statements")) {
                    ForEach(credits, id: \.text) { credit in
                        VStack(alignment: .leading, spacing: 3) {
                            Paragraph(text: credit.text)
                            if let url = URL(string: credit.licenceURL ?? credit.url), url.scheme == "https" {
                                CardLink(title: credit.licence, url: url)
                            }
                        }
                        .padding(.vertical, 8)
                    }
                }
            }
        }
        .navigationTitle(Text("Data and credits"))
        .modifier(SettingsBar())
    }
}

/// The sources card that used to sit in About.
private struct SourcesCard: View {
    let model: ForecastScreenModel

    var body: some View {
        SectionCard(title: String(localized: "Data and credits")) {
            let forecast = model.forecast
            if let forecast, let agencies = AboutText.agencies(forecast) {
                creditRow(String(localized: "Forecasts")) { Paragraph(text: agencies) }
                RowDivider()
            }
            creditRow(String(localized: "Delivered by")) {
                Paragraph(text: AboutText.deliveredBy)
                Paragraph(text: AboutText.changedFromOriginal)
                HStack(spacing: 16) {
                    CardLink(title: "Open-Meteo.com", url: AboutText.openMeteoURL)
                    CardLink(title: "CC BY 4.0", url: AboutText.ccByURL)
                }
            }
            RowDivider()
            creditRow(String(localized: "UK Met Office", comment: "Data and credits: label for the UK Met Office licence row")) {
                Paragraph(text: AboutText.ukmoLicence)
                CardLink(title: "CC BY-SA 4.0", url: AboutText.ccBySAURL)
            }
            if let place = forecast?.place, place.isTownBlend, let station = place.truthStation,
               let town = station.townCorrection {
                // A town blend (to-do #71): the airport's climate archive sets the weights, the town station the rest.
                RowDivider()
                creditRow(String(localized: "Checked against")) {
                    Paragraph(text: AboutText.townBlendStation(station.name))
                    CardLink(title: AboutText.oglCanadaTitle, url: AboutText.oglCanadaURL)
                    Paragraph(text: AboutText.townBlendTown(town.name))
                    CardLink(title: AboutText.oglBCTitle, url: AboutText.oglBCURL)
                }
            } else if let place = forecast?.place, let checked = AboutText.checkedAgainst(place) {
                RowDivider()
                creditRow(String(localized: "Checked against")) {
                    Paragraph(text: checked)
                    CardLink(title: AboutText.ecccLicenceTitle, url: AboutText.ecccLicenceURL)
                }
            }
            RowDivider()
            creditRow(String(localized: "Nearby stations")) {
                Paragraph(text: AboutText.nearbyStations)
                CardLink(title: AboutText.oglBCTitle, url: AboutText.oglBCURL)
            }
            if let forecast, AboutText.hasNormal(forecast) {
                RowDivider()
                creditRow(String(localized: "Normals")) { Paragraph(text: NormalText.source(forecast.normals)) }
            }
            #if os(iOS)
            RowDivider()
            creditRow(String(localized: "Radar")) {
                Paragraph(text: AcknowledgementText.radar)
                Paragraph(text: AcknowledgementText.radarUS)
                CardLink(title: AcknowledgementText.radarLicence, url: AcknowledgementText.ecccLicenceURL)
            }
            #endif
            if forecast?.fog != nil {
                RowDivider()
                creditRow(String(localized: "Fog and mist", comment: "About, Data and credits: label for Environment Canada's fog forecast")) {
                    Paragraph(text: AboutText.fog)
                    CardLink(title: AboutText.ecccLicenceTitle, url: AboutText.ecccLicenceURL)
                }
            }
            if model.alerts?.isUS == true {
                RowDivider()
                creditRow(String(localized: "Warnings", comment: "About, Data and credits: label for US warnings")) {
                    Paragraph(text: AboutText.usWarnings)
                    CardLink(title: AboutText.usWarningsTitle, url: UsWarnings.site)
                }
            }
            if forecast?.alerts != nil {
                RowDivider()
                creditRow(String(localized: "Alerts", comment: "About, Data and credits: label for Environment Canada's alerts")) {
                    Paragraph(text: AboutText.alerts)
                    CardLink(title: AboutText.ecccLicenceTitle, url: AboutText.ecccLicenceURL)
                }
            }
        }
    }

    private func creditRow<Content: View>(_ label: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(verbatim: label).font(.inter(13, .bold, relativeTo: .footnote))
                .foregroundStyle(CedarSkyTheme.secondary)
            content()
        }
        .padding(.vertical, 10)
        .accessibilityElement(children: .contain)
    }
}

/// The four canvas tiles: No ads, No tracking, No account, Just the forecast. Two columns, one at
/// accessibility text sizes.
private struct PromiseTiles: View {
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        let columns = dynamicTypeSize.isAccessibilitySize ? 1 : 2
        LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 10), count: columns), spacing: 10) {
            tile(String(localized: "No ads")) { ChipIcon(systemImage: "nosign", colours: ChipColours.brandYellow) }
            tile(String(localized: "No tracking")) { ChipIcon(systemImage: "eye.slash", colours: ChipColours.brandCoral) }
            tile(String(localized: "No account")) { ChipIcon(systemImage: "person", colours: ChipColours.brandCyan) }
            tile(String(localized: "Just the forecast")) { ChipIcon(fill: ChipColours.blue.fill) { ThreeCircles() } }
        }
    }

    private func tile<Chip: View>(_ title: String, @ViewBuilder chip: () -> Chip) -> some View {
        HStack(spacing: 10) {
            chip()
            Text(verbatim: title).font(.inter(15, .bold, relativeTo: .body))
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .foregroundStyle(.white)
        .padding(.horizontal, 12).padding(.vertical, 10)
        .frame(maxWidth: .infinity, minHeight: 60, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(CedarSkyTheme.navy.color))
        .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
        .accessibilityElement(children: .combine)
    }
}

/// The three Icon Composer paths on their original 1024 grid. The right cedar repeats the left 280 units over.
struct AppMark: View {
    var body: some View {
        Canvas { context, size in
            let scale = min(size.width, size.height) / 1024
            context.scaleBy(x: scale, y: scale)
            let full = CGRect(x: 0, y: 0, width: 1024, height: 1024)
            context.clip(to: Path(roundedRect: full, cornerRadius: 224))
            context.fill(Path(full), with: .linearGradient(
                Gradient(colors: [Color(RGB(0x16479E)), Color(RGB(0x050E24))]),
                startPoint: .zero, endPoint: CGPoint(x: 0, y: 1024)))
            context.drawLayer { layer in
                layer.blendMode = .screen
                let side = Self.sideCedar
                layer.fill(side, with: .color(Color(RGB(0x4C9BF5))))
                layer.fill(side.offsetBy(dx: 280, dy: 0), with: .color(Color(RGB(0x38C6EE))))
                layer.fill(Self.middleCedar, with: .color(Color(RGB(0x2F6DF0))))
            }
        }
        .aspectRatio(1, contentMode: .fit)
        .accessibilityHidden(true)
    }

    private static let sideCedar = Path { path in
        path.move(to: CGPoint(x: 372, y: 232))
        path.addCurve(to: CGPoint(x: 502, y: 535), control1: CGPoint(x: 385, y: 412), control2: CGPoint(x: 452, y: 555))
        path.addCurve(to: CGPoint(x: 424, y: 555), control1: CGPoint(x: 476, y: 637), control2: CGPoint(x: 443, y: 613))
        path.addCurve(to: CGPoint(x: 606, y: 817), control1: CGPoint(x: 447, y: 735), control2: CGPoint(x: 517, y: 838))
        path.addCurve(to: CGPoint(x: 466, y: 838), control1: CGPoint(x: 559, y: 920), control2: CGPoint(x: 501, y: 896))
        path.addCurve(to: CGPoint(x: 702, y: 1089), control1: CGPoint(x: 499, y: 1018), control2: CGPoint(x: 577, y: 1109))
        path.addCurve(to: CGPoint(x: 504, y: 1109), control1: CGPoint(x: 636, y: 1191), control2: CGPoint(x: 554, y: 1167))
        path.addLine(to: CGPoint(x: 412, y: 1103))
        path.addLine(to: CGPoint(x: 423, y: 1200))
        path.addLine(to: CGPoint(x: 321, y: 1200))
        path.addLine(to: CGPoint(x: 332, y: 1103))
        path.addLine(to: CGPoint(x: 240, y: 1109))
        path.addCurve(to: CGPoint(x: 42, y: 1089), control1: CGPoint(x: 190, y: 1167), control2: CGPoint(x: 108, y: 1191))
        path.addCurve(to: CGPoint(x: 278, y: 838), control1: CGPoint(x: 167, y: 1109), control2: CGPoint(x: 245, y: 1018))
        path.addCurve(to: CGPoint(x: 138, y: 817), control1: CGPoint(x: 243, y: 896), control2: CGPoint(x: 185, y: 920))
        path.addCurve(to: CGPoint(x: 320, y: 555), control1: CGPoint(x: 227, y: 838), control2: CGPoint(x: 297, y: 735))
        path.addCurve(to: CGPoint(x: 242, y: 535), control1: CGPoint(x: 301, y: 613), control2: CGPoint(x: 268, y: 637))
        path.addCurve(to: CGPoint(x: 372, y: 232), control1: CGPoint(x: 292, y: 555), control2: CGPoint(x: 359, y: 412))
        path.closeSubpath()
    }

    private static let middleCedar = Path { path in
        path.move(to: CGPoint(x: 512, y: 112))
        path.addCurve(to: CGPoint(x: 642, y: 452), control1: CGPoint(x: 525, y: 314), control2: CGPoint(x: 592, y: 475))
        path.addCurve(to: CGPoint(x: 564, y: 475), control1: CGPoint(x: 616, y: 567), control2: CGPoint(x: 583, y: 540))
        path.addCurve(to: CGPoint(x: 746, y: 770), control1: CGPoint(x: 587, y: 677), control2: CGPoint(x: 657, y: 793))
        path.addCurve(to: CGPoint(x: 606, y: 793), control1: CGPoint(x: 699, y: 885), control2: CGPoint(x: 641, y: 858))
        path.addCurve(to: CGPoint(x: 842, y: 1075), control1: CGPoint(x: 639, y: 995), control2: CGPoint(x: 717, y: 1098))
        path.addCurve(to: CGPoint(x: 644, y: 1098), control1: CGPoint(x: 776, y: 1190), control2: CGPoint(x: 694, y: 1163))
        path.addLine(to: CGPoint(x: 552, y: 1091))
        path.addLine(to: CGPoint(x: 563, y: 1200))
        path.addLine(to: CGPoint(x: 461, y: 1200))
        path.addLine(to: CGPoint(x: 472, y: 1091))
        path.addLine(to: CGPoint(x: 380, y: 1098))
        path.addCurve(to: CGPoint(x: 182, y: 1075), control1: CGPoint(x: 330, y: 1163), control2: CGPoint(x: 248, y: 1190))
        path.addCurve(to: CGPoint(x: 418, y: 793), control1: CGPoint(x: 307, y: 1098), control2: CGPoint(x: 385, y: 995))
        path.addCurve(to: CGPoint(x: 278, y: 770), control1: CGPoint(x: 383, y: 858), control2: CGPoint(x: 325, y: 885))
        path.addCurve(to: CGPoint(x: 460, y: 475), control1: CGPoint(x: 367, y: 793), control2: CGPoint(x: 437, y: 677))
        path.addCurve(to: CGPoint(x: 382, y: 452), control1: CGPoint(x: 441, y: 540), control2: CGPoint(x: 408, y: 567))
        path.addCurve(to: CGPoint(x: 512, y: 112), control1: CGPoint(x: 432, y: 475), control2: CGPoint(x: 499, y: 314))
        path.closeSubpath()
    }
}

// `MountainGlyph` lives in `ForecastShared/Theme/Brand.swift` so About and page footers share it.

/// Every About string that is fixed or built from the file.
nonisolated enum AboutText {
    /// The app name with the trademark sign, shown once on About (to-do #43). Never ®.
    static let appName = "Cedar Sky™"
    static let tagline = String(localized: "The forecast that keeps score.", comment: "About hero tagline")
    static let howItWorksHead = String(localized: "How it works", comment: "About, How it works strip heading")
    static let gatherTitle = String(localized: "Gather", comment: "About, How it works strip, step 1 title")
    static let checkTitle = String(localized: "Check", comment: "About, How it works strip, step 2 title")
    static let checkSubtitle = String(localized: "Against local stations", comment: "About, How it works strip, step 2 subtitle")
    static let answerTitle = String(localized: "Answer", comment: "About, How it works strip, step 3 title")
    static let answerSubtitle = String(localized: "With Certainty", comment: "About, How it works strip, step 3 subtitle")

    /// "9 forecasts" (counted from the file, as Settings counts models).
    static func gatherSubtitle(modelCount: Int?) -> String {
        guard let modelCount, modelCount > 0 else {
            return String(localized: "Many forecasts", comment: "About, How it works strip, step 1 fallback before a forecast loads")
        }
        if modelCount == 1 {
            return String(localized: "1 forecast", comment: "About, How it works strip, step 1 subtitle for 1 model")
        }
        return String(localized: "\(modelCount) forecasts", comment: "About, How it works strip, step 1 subtitle; counted from the file")
    }
    static let why = String(localized: "Adaptive Consensus compares several leading forecast models. Where we have local station records, it corrects and weighs each one by how it has done there. Everywhere else, every model counts the same.",
                            comment: "About, Why it exists")
    static let deliveredBy = String(localized: "Open-Meteo, under CC\u{00A0}BY\u{00A0}4.0")
    /// The fog lines repeat Environment Canada's public forecast (licence: https://eccc-msc.github.io/open-data/licence/readme_en/,
    /// v2.1.1, checked 29 Nov 2026; its attribution example is "Data Source: Environment and Climate Change Canada").
    static let fog = String(localized: "Environment Canada's public forecast for the place, shown as issued and not checked by us. Data Source: Environment and Climate Change Canada.",
                            comment: "About, Data and credits: the fog and mist lines. Keep 'Data Source: Environment and Climate Change Canada' exact.")
    /// The alert banners repeat Environment Canada's public alerts for the place unaltered (licence: alerts are reproduced
    /// without changing content or intent; no official status or endorsement implied).
    static let alerts = String(localized: "Environment Canada's public alerts for the place, shown exactly as sent, with when we last checked them. Cedar Sky is an independent app. Data Source: Environment and Climate Change Canada.",
                               comment: "About, Data and credits: the alert banners. Keep 'Data Source: Environment and Climate Change Canada' exact.")
    static let usWarnings = String(localized: "US National Weather Service warnings for the place, shown exactly as sent. Cedar Sky is an independent app.",
                                   comment: "About, Data and credits: warnings for a place in the United States")
    static let usWarningsTitle = String(localized: "National Weather Service")
    static let ecccLicenceTitle = String(localized: "ECCC End-use Licence")
    static let ecccLicenceURL = URL(string: "https://eccc-msc.github.io/open-data/licence/readme_en/")!
    /// The Open Government Licence – British Columbia's own attribution statement (licence page, checked 28 Nov 2026:
    /// https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc), after what it covers.
    static let nearbyStations = String(localized: "BC Ministry of Environment air monitoring stations, for the current temperature and humidity. Contains information licensed under the Open Government Licence – British Columbia.",
                                       comment: "About, Data and credits: the BC air stations. The second sentence is the licence's required statement; keep its meaning exact.")
    static let oglBCTitle = String(localized: "Open Government Licence – BC")
    /// A town blend's truth station (to-do #71): ECCC's climate archive, under the Open Government Licence – Canada
    /// (open.canada.ca record 5f963c2d, checked 3 Dec 2026). "Based on Environment and Climate Change Canada data" is
    /// the credit ECCC's data licence page asks for (climate.weather.gc.ca/prods_servs/attachment1_e.html).
    static func townBlendStation(_ name: String) -> String {
        String(localized: "\(name), Environment Canada's climate archive, for each model's weight. Based on Environment and Climate Change Canada data.",
               comment: "Data and credits, Checked against, at a town blend (Terrace). Value: the truth station. Keep 'Based on Environment and Climate Change Canada data' exact.")
    }
    /// The town station behind the habit fix and Certainty, with the licence's required statement.
    static func townBlendTown(_ name: String) -> String {
        String(localized: "\(name), BC Ministry of Environment air station, for the habit fix and Certainty. Contains information licensed under the Open Government Licence – British Columbia.",
               comment: "Data and credits, Checked against, at a town blend (Terrace). Value: the town station. The second sentence is the licence's required statement; keep its meaning exact.")
    }
    static let oglCanadaTitle = String(localized: "Open Government Licence – Canada")
    static let oglCanadaURL = URL(string: "https://open.canada.ca/en/open-government-licence-canada")!
    static let oglBCURL = URL(string: "https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc")!
    static let madeIn = String(localized: "Made in Kitimat, BC", comment: "About footer")

    /// Open-Meteo's CC BY 4.0 asks us to "indicate if changes were made" (https://open-meteo.com/en/licence, read 29 Nov 2026).
    static let changedFromOriginal = String(localized: "Our forecasts are adaptively tuned and bias-corrected from the original model data.",
                                            comment: "Data and credits, Delivered by: the change statement CC BY 4.0 asks for")
    /// UK Met Office data via Open-Meteo are CC BY-SA 4.0, and derived products go out under the same or a compatible
    /// licence (https://open-meteo.com/en/docs/ukmo-api and https://open-meteo.com/en/licence, read 29 Nov 2026).
    static let ukmoLicence = String(localized: "UK Met Office data are used under CC\u{00A0}BY\u{2011}SA\u{00A0}4.0. Forecasts that include them are shared under the same licence.",
                                    comment: "Data and credits: the UK Met Office share-alike statement; keep its meaning exact")
    static let ccBySAURL = URL(string: "https://creativecommons.org/licenses/by-sa/4.0/")!
    static let openMeteoURL = URL(string: "https://open-meteo.com/")!
    static let ccByURL = URL(string: "https://creativecommons.org/licenses/by/4.0/")!

    /// "Version 0.1 (1)".
    static func version(_ version: String) -> String {
        String(localized: "Version \(version)", comment: "About, under the name. The value is the version and build.")
    }

    /// The agency behind each model id, in the canvas order.
    static let agencyByID: [(id: String, agency: String)] = [
        ("gem_seamless", String(localized: "Environment and Climate Change Canada")),
        ("ecmwf_ifs", "ECMWF"),
        ("ecmwf_aifs025_single", "ECMWF"),
        ("gfs_seamless", "NOAA"),
        ("icon_seamless", "DWD"),
        ("ukmo_seamless", String(localized: "UK Met Office")),
        ("jma_seamless", "JMA"),
        ("cma_grapes_global", "CMA"),
        ("meteofrance_seamless", "Météo-France"),
    ]

    /// "Environment and Climate Change Canada, ECMWF, NOAA, DWD, UK Met Office, JMA, CMA and Météo-France":
    /// the agencies behind the models in the file, in the canvas order, each once. A model id the app does not
    /// know adds the file's label at the end. nil when the file has no models.
    static func agencies(_ forecast: PlaceForecast) -> String? {
        let ids = Set(forecast.sources.map(\.id))
        var names: [String] = []
        for entry in agencyByID where ids.contains(entry.id) && !names.contains(entry.agency) {
            names.append(entry.agency)
        }
        let known = Set(agencyByID.map(\.id)).union(["normal"])
        for source in forecast.sources where !known.contains(source.id) && !names.contains(source.label) {
            names.append(source.label)
        }
        guard let last = names.last else { return nil }
        guard names.count > 1 else { return last }
        // Canvas style: no comma before "and".
        return String(localized: "\(names.dropLast().joined(separator: ", ")) and \(last)",
                      comment: "About, Forecasts: a list of agencies, then the last one")
    }

    /// "ECCC weather station, Kitimat Forest Ave"; nil for a place with no station.
    static func checkedAgainst(_ place: PlaceForecast.Place) -> String? {
        guard !place.consensusOnly, let station = place.truthStation else { return nil }
        return String(localized: "\(station.network) weather station, \(station.name)",
                      comment: "About, Checked against. Values: the station's network (ECCC), the station name.")
    }

    static func hasNormal(_ forecast: PlaceForecast) -> Bool {
        forecast.sources.contains { $0.id == "normal" }
    }
}

#if DEBUG && os(iOS)
#Preview("About") {
    NavigationStack { AboutScreen(model: .previewFixture()) }
        .environment(\.nowOverride, PreviewClock.afternoon)
}

#Preview("About, largest text") {
    NavigationStack { AboutScreen(model: .previewFixture()) }
        .environment(\.nowOverride, PreviewClock.afternoon)
        .dynamicTypeSize(.accessibility5)
}

#Preview("About, iPhone Duo unfolded", traits: .fixedLayout(width: 951, height: 669)) {
    NavigationStack { AboutScreen(model: .previewFixture()) }
        .environment(\.nowOverride, PreviewClock.fresh)
        .environment(\.horizontalSizeClass, .regular)
}

#Preview("App mark", traits: .sizeThatFitsLayout) {
    HStack(spacing: 20) {
        AppMark().frame(width: 108, height: 108)
        AppMark().frame(width: 44, height: 44)
    }
    .padding()
}
#endif
