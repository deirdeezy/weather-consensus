import SwiftUI

extension EnvironmentValues {
    /// A fixed "now" for previews and the debug stale-data run. nil: the real clock.
    @Entry var nowOverride: Date? = nil
}

/// Weather and the station or model estimate share one local sky.
struct WeatherScreen: View {
    let model: ForecastScreenModel
    var openSettings: () -> Void = {}
    var openConsensus: () -> Void = {}
    var openCredits: () -> Void = {}

    /// Place switcher menu on iOS Weather. Nil on Mac, where the sidebar switches places.
    var placeMenu: PlaceMenuActions? = nil

    @State private var expandedDay: Int?
    @ForecastColumns private var wideLayout
    @Environment(\.nowOverride) private var nowOverride
    @Environment(\.livingSky) private var livingSky
    @Environment(\.dynamicTypeSize) private var type
    @State private var topInset: CGFloat = 0

    var body: some View {
        TimelineView(.everyMinute) { context in
            let now = nowOverride ?? context.date
            let style = skyStyle(now: now)
            let theme = style.theme
            ScrollView {
                content(now: now, style: style)
                    .padding(.bottom, 24)
                    .frame(maxWidth: .infinity)
            }
            .scrollIndicators(.hidden)
            .scrollEdgeEffectHidden(for: .top)
            .onGeometryChange(for: CGFloat.self, of: { $0.safeAreaInsets.top }) { topInset = $0 }
            .background { if model.forecast == nil { PageSky(style: style) } }
            .overlay {
                if model.forecast == nil { NoForecastView(model: model, style: style) }
            }
            .forecastSurface(theme, sky: style)
            .readableEdges(theme)
            .refreshable { await model.load() }
        }
        // On appear, then about every 10 minutes while Weather stays on screen (to-do #56); restarts for a new place.
        #if os(iOS)
        .task(id: ObjectIdentifier(model)) { await model.recheckWhileVisible() }
        #endif
    }

    // MARK: Layout

    private func content(now: Date, style: SkyStyle) -> some View {
        #if os(macOS)
        let desktop = wideLayout && type < .xxLarge
        #else
        let desktop = false
        #endif
        let margin: CGFloat = desktop ? 26 : 16
        return VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: desktop ? 16 : 6) {
                ForecastMasthead(openSettings: openSettings)
                if let forecast = model.forecast {
                    if desktop {
                        SkyColumns {
                            VStack(alignment: .leading, spacing: 16) {
                                header(style: style, now: now)
                                WeatherHero(forecast: forecast, now: now, desktop: true)
                                WeatherWarnings(forecast: forecast, alerts: model.alerts, now: now)
                            }
                            TomorrowTile(forecast: forecast, now: now).frame(maxWidth: .infinity, alignment: .trailing)
                        }
                    } else {
                        header(style: style, now: now)
                        WeatherHero(forecast: forecast, now: now, desktop: false)
                        WeatherWarnings(forecast: forecast, alerts: model.alerts, now: now)
                        TomorrowTile(forecast: forecast, now: now).frame(maxWidth: .infinity).padding(.vertical, 4)
                    }
                    WeatherReadings(forecast: forecast, now: now)
                }
            }
            .frame(maxWidth: wideLayout ? 1540 : 640, alignment: .leading)
            .padding(.horizontal, margin)
            .padding(.top, desktop ? 30 : 6)
            .padding(.bottom, desktop ? 16 : 6)
            .frame(maxWidth: .infinity)
            .background {
                if model.forecast != nil { BlueSky(style: style).padding(.top, -topInset) }
            }
            if let forecast = model.forecast {
                WeatherOutlook(forecast: forecast, now: now, desktop: desktop, problemNote: model.problem == nil ? nil :
                    RefreshRecovery.note(forecast.issuedAt, now: now, zone: forecast.place.timeZone),
                               expandedDay: $expandedDay, openConsensus: openConsensus, openCredits: openCredits)
                    .frame(maxWidth: wideLayout ? 1540 : 640)
                    .padding(.horizontal, margin)
                    .frame(maxWidth: .infinity)
            }
        }
    }

    private func header(style: SkyStyle, now: Date) -> some View {
        HStack(spacing: 12) {
            placeHeader(style: style, now: now)
            if let forecast = model.forecast, forecast.place.consensusOnly {
                NoStationInfoButton(forecast: forecast, style: style)
            } else if let forecast = model.forecast, forecast.place.isTownBlend {
                TownBlendInfoButton(forecast: forecast, style: style)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder
    private func placeHeader(style: SkyStyle, now: Date) -> some View {
        let localTime = model.forecast.map { (now, $0.place.timeZone) }
        if let placeMenu, let name = model.forecast?.place.name {
            Menu {
                Section {
                    ForEach(Array(placeMenu.menu.rows.enumerated()), id: \.offset) { _, row in
                        if case let .place(item, isCurrent) = row {
                            Button { placeMenu.selectPlace(item) } label: {
                                if isCurrent {
                                    Label { Text(verbatim: item.name) } icon: { Image(systemName: "checkmark") }
                                } else {
                                    Text(verbatim: item.name)
                                }
                            }
                        }
                    }
                }
                if placeMenu.menu.rows.contains(.currentLocation) {
                    Section {
                        Button { placeMenu.useCurrentLocation() } label: {
                            Label { Text(verbatim: PlaceMenu.currentLocationTitle) } icon: {
                                Image(systemName: PlaceMenu.currentLocationIcon)
                            }
                        }
                    }
                }
                if placeMenu.menu.rows.contains(.managePlaces) {
                    Section {
                        Button { placeMenu.managePlaces() } label: {
                            Text(verbatim: PlaceMenu.managePlacesTitle)
                        }
                    }
                }
            } label: {
                PlaceTitlePill(name: name, style: style, localTime: localTime)
            }
            .accessibilityLabel(Text(verbatim: PlaceTitlePill.menuAccessibilityLabel(name)))
            .accessibilityAddTraits(.isButton)
        } else {
            PlaceTitlePill(name: model.forecast?.place.name, style: style, localTime: localTime)
        }
    }

    private func skyStyle(now: Date) -> SkyStyle {
        SkyStyle.current(for: model.forecast, now: now, living: livingSky)
    }
}

private struct WeatherHero: View {
    let forecast: PlaceForecast
    let now: Date
    let desktop: Bool

    var body: some View {
        if let observation = forecast.now {
            NowCard(observation: observation, place: forecast.place, now: now,
                    today: forecast.localToday(at: now), fog: forecast.fog, summary: desktop ? nil : forecast)
                .frame(maxWidth: .infinity, alignment: .leading)
        } else {
            ModelNowCard(forecast: forecast, now: now, summary: desktop ? nil : forecast)
                .frame(maxWidth: desktop ? 282 : .infinity, alignment: .leading)
        }
        if desktop, let observation = forecast.now, ObservationAge(observedAt: observation.cardAsOf, now: now).state != .hidden {
            DaySummaryLine(forecast: forecast, now: now, onSky: true).skyShade()
                .frame(maxWidth: .infinity, alignment: .leading).zIndex(-1)
        } else if desktop, forecast.now == nil, ModelNowText.current(forecast.hourlyStrip, now: now) != nil {
            DaySummaryLine(forecast: forecast, now: now, onSky: true).skyShade()
                .frame(maxWidth: .infinity, alignment: .leading).zIndex(-1)
        }
    }
}

/// Tomorrow's Certainty and what it is made of, above the sun and moon (owner, 25 Dec 2026).
private struct TomorrowTile: View {
    let forecast: PlaceForecast
    let now: Date

    var body: some View {
        if let tomorrow = forecast.upcomingDays(at: now).first(where: {
            $0.date == .tomorrow(at: now, in: forecast.place.timeZone)
        }), tomorrow.high != nil {
            CertaintyTile(day: tomorrow, title: String(localized: "Tomorrow’s high"),
                          place: forecast.place.id, noStation: forecast.place.consensusOnly)
        }
    }
}

private struct WeatherWarnings: View {
    let forecast: PlaceForecast
    let alerts: EcccAlerts?
    let now: Date

    var body: some View {
        if let alerts {
            if AlertsSection.isShown(alerts, now: now) {
                AlertsSection(alerts: alerts, now: now, timeZone: forecast.place.timeZone)
            }
        } else if let fog = forecast.fog {
            FogAlertCard(fog: fog, now: now, timeZone: forecast.place.timeZone)
        } else {
            WarningsNotCovered()
        }
    }
}

private struct WeatherReadings: View {
    let forecast: PlaceForecast
    let now: Date

    var body: some View {
        if let observation = forecast.now {
            NowCard(observation: observation, place: forecast.place, now: now,
                    hour: ModelNowText.current(forecast.hourlyStrip, now: now), readingsOnly: true)
        } else if let hour = ModelNowText.current(forecast.hourlyStrip, now: now) {
            ReadingsPanel(place: forecast.place, now: now, hour: hour)
        }
    }
}

private struct WeatherOutlook: View {
    let forecast: PlaceForecast
    let now: Date
    let desktop: Bool
    let problemNote: String?
    @Binding var expandedDay: Int?
    let openConsensus: () -> Void
    let openCredits: () -> Void

    var body: some View {
        let hours = HourlyText.nextDay(forecast.hourlyStrip, now: now)
        let upcoming = HourlyText.upcoming(forecast.hourlyStrip, now: now)
        let parts = !DayPart.split(upcoming, timeZone: forecast.place.timeZone).isEmpty
        let noteSection = UnverifiedInfoText.section(hasNextDay: parts, hasHourly: !hours.isEmpty)
        let layout = desktop ? AnyLayout(CardColumns())
                             : AnyLayout(VStackLayout(spacing: 0))
        VStack(alignment: .leading, spacing: 0) {
            if StatusCard.isNeeded(forecast: forecast, now: now, problemNote: problemNote) {
                StatusCard(forecast: forecast, now: now, problemNote: problemNote)
            }
            let freshness = Freshness(forecast: forecast, now: now)
            if freshness.isStale && problemNote == nil {
                Label { Text(verbatim: freshness.headerText) } icon: { Image(systemName: "clock") }
                    .font(.inter(13, .medium, relativeTo: .footnote))
                    .foregroundStyle(CedarSkyTheme.secondary)
                    .padding(.vertical, 8)
            }
            ForecastRule()
            layout {
                if parts { NextDayCard(forecast: forecast, now: now, desktop: desktop) }
                if !hours.isEmpty {
                    HourlyCard(forecast: forecast, now: now, showUnverifiedNote: noteSection == .hourly, desktop: desktop)
                }
            }
            .padding(.top, desktop ? 12 : 4)
            ForecastCard(forecast: forecast, expandedDay: $expandedDay, now: now, openConsensus: openConsensus,
                         showUnverifiedNote: noteSection == .forecast)
                .frame(maxWidth: .infinity, alignment: .topLeading)
            SourceLine(forecast: forecast, openCredits: openCredits)
        }
    }
}

// MARK: - Cards

extension View {
    /// A soft deep-blue shade behind words that sit on the sky, so they read over bright cloud (owner, 23 Dec 2026).
    /// It melts into a dark sky. Same shade as `.sky-shade` in web/css/app.css.
    func skyShade(round: Bool = false, on: Bool = true) -> some View {
        background {
            if on {
                // The blur is drawn into the picture, once; as a layer effect the Mac could show the box's hard edges.
                Canvas { context, size in
                    let box = CGRect(origin: .zero, size: size).insetBy(dx: 26, dy: 26)
                    context.addFilter(.blur(radius: 11))
                    context.fill(Path(roundedRect: box, cornerRadius: round ? box.height / 2 : 18, style: .continuous),
                                 with: .color(RGB(0x081C50).color.opacity(round ? 0.8 : 0.66)))
                }
                .padding(round ? -38 : -41)
                .allowsHitTesting(false)
                .accessibilityHidden(true)
            }
        }
    }
}

extension View {
    /// Keeps the phone's clock and the tab bar readable over a scrolled page: the page colour fades in behind them.
    /// The top waits until something has scrolled under it, so the sky opens clear (owner, 23 Dec 2026).
    @ViewBuilder func readableEdges(_ theme: CedarSkyTheme) -> some View {
        #if os(iOS)
        modifier(ReadableEdges(color: theme.surface.color))
        #else
        self
        #endif
    }

    /// A pop-up taller than the room it gets scrolls from its title, instead of losing its top and bottom.
    @ViewBuilder func scrollsIfTall() -> some View {
        #if os(iOS)
        ScrollView { self }.scrollBounceBehavior(.basedOnSize)
        #else
        self
        #endif
    }
}

#if os(iOS)
private struct ReadableEdges: ViewModifier {
    let color: Color
    @State private var scrolled = false

    func body(content: Content) -> some View {
        content
            .onScrollGeometryChange(for: Bool.self, of: { $0.contentOffset.y + $0.contentInsets.top > 10 }) { scrolled = $1 }
            .overlay {
                GeometryReader { page in
                    let top = page.safeAreaInsets.top, foot = page.safeAreaInsets.bottom
                    VStack(spacing: 0) {
                        LinearGradient(stops: [.init(color: color.opacity(0.94), location: 0), .init(color: color.opacity(0.88), location: 0.7),
                                               .init(color: color.opacity(0), location: 1)], startPoint: .top, endPoint: .bottom)
                            .frame(height: top + 22)
                            .opacity(scrolled ? 1 : 0)
                            .animation(.easeOut(duration: 0.2), value: scrolled)
                        Spacer(minLength: 0)
                        LinearGradient(stops: [.init(color: color.opacity(0), location: 0), .init(color: color.opacity(0.9), location: 0.35),
                                               .init(color: color.opacity(0.94), location: 1)], startPoint: .top, endPoint: .bottom)
                            .frame(height: foot > 40 ? foot + 26 : 0) // only where there is a tab bar
                    }
                    .ignoresSafeArea()
                }
                .allowsHitTesting(false)
                .accessibilityHidden(true)
            }
    }
}
#endif

struct ForecastMasthead: View {
    var openSettings: () -> Void

    var body: some View {
        #if os(iOS)
        HStack(spacing: 9) {
            AppMark().frame(width: 39, height: 39).accessibilityHidden(true)
            Text("Cedar Sky").font(.inter(21, .bold, relativeTo: .title2))
            Spacer(minLength: 4)
            Button(action: openSettings) {
                Image(systemName: "line.3.horizontal").font(.title2.bold()).skyShade(round: true).frame(width: 44, height: 44)
            }
            .buttonStyle(.plain)
            .accessibilityLabel(Text("Menu"))
        }
        #else
        EmptyView()
        #endif
    }
}

struct Card<Content: View>: View {
    var padding = EdgeInsets(top: 16, leading: 14, bottom: 14, trailing: 14)
    var stretch = false
    @ViewBuilder let content: Content

    var body: some View {
        content
            .padding(padding)
            .frame(maxWidth: .infinity, maxHeight: stretch ? .infinity : nil, alignment: .topLeading)
            .foregroundStyle(.white)
            .background(CardFillShape(cornerRadius: 28))
            .overlay(RoundedRectangle(cornerRadius: 28, style: .continuous).strokeBorder(CedarSkyTheme.hairline))
    }
}

/// Actions wired into the Weather screen's place menu (owner, 10 Dec 2026). Nil on Mac, where the sidebar switches places.
struct PlaceMenuActions {
    let menu: PlaceMenu
    let selectPlace: (ForecastChoice) -> Void
    let useCurrentLocation: () -> Void
    let managePlaces: () -> Void
}

/// The rows shown in the Weather screen's place menu (owner, 10 Dec 2026), built from the same list
/// the Places tab shows so the menu and tests read one source of truth.
nonisolated struct PlaceMenu: Equatable, Sendable {
    nonisolated enum Row: Equatable, Sendable {
        case place(ForecastChoice, isCurrent: Bool)
        case currentLocation
        case managePlaces
    }

    let rows: [Row]

    static let currentLocationTitle = String(localized: "Use current location")
    static let currentLocationIcon = "location"
    static let managePlacesTitle = String(localized: "Manage places",
                                          comment: "Weather place menu: last row, switches to the Places tab")

    /// Builds the menu in display order: each saved place (current one marked), "Use current location"
    /// when location is available, then "Manage places".
    static func make(places: [ForecastChoice], currentPlaceID: String?, currentChoice: ForecastChoice? = nil,
                     canUseCurrentLocation: Bool) -> PlaceMenu {
        var rows: [Row] = places.map { item in
            let isCurrent: Bool
            if let currentPlaceID, let itemID = item.placeID {
                isCurrent = itemID == currentPlaceID
            } else {
                isCurrent = item == currentChoice
            }
            return .place(item, isCurrent: isCurrent)
        }
        if canUseCurrentLocation {
            rows.append(.currentLocation)
        }
        rows.append(.managePlaces)
        return PlaceMenu(rows: rows)
    }
}

/// The place title includes local time where available. Places keeps its original pill.
struct PlaceTitlePill: View {
    nonisolated static let pinIcon = "location"  // owner chose the location arrow for places (10 Dec)

    nonisolated static func menuAccessibilityLabel(_ name: String) -> String {
        String(localized: "\(name), change place",
               comment: "VoiceOver, Weather tab place button: opens a menu to switch places. Value: place name")
    }

    @Environment(\.cedarTheme) private var theme
    @ForecastColumns private var wide
    let name: String?
    let style: SkyStyle
    var showsPin = true
    var localTime: (Date, TimeZone)? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(verbatim: name ?? "")
                .font(.inter(localTime == nil ? 24 : wide ? 50 : 35, .extraBold, relativeTo: .largeTitle))
                .tracking(-0.8).fixedSize(horizontal: false, vertical: true)
            if let (now, zone) = localTime {
                Text(now, format: Date.FormatStyle(timeZone: zone).weekday(.wide).hour().minute())
                    .font(.inter(wide ? 23 : 17, .medium, relativeTo: .subheadline))
            }
        }
        .foregroundStyle(Color(theme?.ink ?? style.headerInk))
        .frame(minHeight: 44)
        .background {
            if theme == nil { Capsule().fill(Color(style.headerBackdrop.color).opacity(style.headerBackdrop.opacity)) }
        }
        .contentShape(Rectangle())
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
        .opacity(name == nil ? 0 : 1)
    }
}

/// Shown when there is no forecast at all yet: animated brand circles while loading, otherwise why, and how to retry.
struct NoForecastView: View {
    let model: ForecastScreenModel
    let style: SkyStyle

    var body: some View {
        VStack(spacing: 14) {
            if model.isLoading {
                BrandLoader(
                    caption: String(localized: "Loading forecast", comment: "Shown under BrandLoader while the first forecast loads"),
                    captionColor: Color.primary
                )
            } else {
                Card {
                    BrandEmptyState(
                        title: String(localized: "No forecast yet"),
                        message: model.problemNote ?? String(localized: "Pull down to try again.")
                    )
                }
                .frame(maxWidth: 420)
                .padding(24)
            }
        }
    }
}

extension ForecastScreenModel {
    var problemNote: String? {
        guard let problem, forecast == nil else { return nil }
        switch problem {
        case .unsupportedSchemaVersion: return String(localized: "This forecast needs an app update.")
        case .offline: return String(localized: "Offline.")
        default: return String(localized: "Could not load the forecast.")
        }
    }
}

/// A download problem, or the update time for the model-only layout.
struct StatusCard: View {
    let forecast: PlaceForecast
    let now: Date
    let problemNote: String?

    /// Shown only when there is something to warn about. "Updated X ago" lives in the 14-day header
    /// (owner, 28 Nov 2026), at every place since to-do #70.
    /// Stale data has its own line above the outlook.
    static func isNeeded(forecast: PlaceForecast, now: Date, problemNote: String?) -> Bool {
        problemNote != nil
    }

    var body: some View {
        if let problemNote {
            Text(verbatim: problemNote)
                .font(.inter(13, .medium, relativeTo: .footnote))
                .foregroundStyle(CedarSkyTheme.secondary)
                .padding(.vertical, 8)
        }
    }
}

/// What Certainty means, with the first day's real value as the worked example.
/// Since 28 Nov 2026 (owner) it opens from the info button on the 14-day card (`asCard: false`), since Certainty
/// is a number for each of those days; it is no longer a card of its own on the Weather tab.
struct CertaintyExplainer: View {
    let forecast: PlaceForecast
    let openConsensus: () -> Void
    var asCard = true
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units

    var body: some View {
        if asCard {
            Card { content }
        } else {
            content
        }
    }

    private var content: some View {
        let big = dynamicTypeSize.isAccessibilitySize
        let headerLayout = big ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4)) : AnyLayout(HStackLayout())
        let legendLayout = big ? AnyLayout(VStackLayout(spacing: 6)) : AnyLayout(HStackLayout(spacing: 6))
        return VStack(alignment: .leading, spacing: 10) {
                headerLayout {
                    HStack(spacing: 8) {
                        CertaintyRing(certainty: 75, tier: .high).frame(width: 20, height: 20)
                            .accessibilityHidden(true)
                        Text("Certainty").font(.inter(17, .extraBold, relativeTo: .headline))
                            .accessibilityAddTraits(.isHeader)
                    }
                    if !big { Spacer(minLength: 8) }
                    Button(action: openConsensus) {
                        Text("How it works ›").font(.inter(13, .bold, relativeTo: .footnote))
                            .foregroundStyle(CedarSkyTheme.link.color)
                            .frame(minHeight: 44)
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(Text("Opens the Consensus tab"))
                }
                Text(verbatim: CertaintyText.explainer(units.temperature))
                    .font(.inter(13, .regular, relativeTo: .footnote))
                    .foregroundStyle(Color.white)
                    .fixedSize(horizontal: false, vertical: true)

                if let firstDay = forecast.days.first(where: { $0.certainty != nil }) {
                    example(firstDay)
                }

                legendLayout {
                    legend(.high, String(localized: "75% and up"))
                    legend(.medium, String(localized: "50% to 74%"))
                    legend(.low, String(localized: "under 50%"))
                }
        }
    }

    private func example(_ day: PlaceForecast.Day) -> some View {
        let filled = CertaintyText.filledDots(day.certainty)
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 8))
            : AnyLayout(HStackLayout(alignment: .center, spacing: 12))
        return layout {
            VStack(alignment: .leading, spacing: 0) {
                Text(verbatim: ValueText.percent(day.certainty)).font(.inter(22, .extraBold, relativeTo: .title2))
                Text(verbatim: ValueText.weekday(day.date)).font(.inter(12, .medium, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
            }
            VStack(alignment: .leading, spacing: 6) {
                CertaintyDots(day: day)
                Text("means about \(filled) of every 10 days like this land within \(CertaintyText.band(units.temperature))")
                    .font(.inter(12, .regular, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(.horizontal, 12).padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 14).fill(Color.white.opacity(0.06)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text("\(ValueText.spokenDate(day.date)): Certainty \(ValueText.percent(day.certainty)). \(CertaintyText.dotsLabel(day, unit: units.temperature))",
                                 comment: "VoiceOver label for the worked Certainty example"))
    }

    private func legend(_ tier: CertaintyTier, _ range: String) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            HStack(spacing: 5) {
                Circle().fill(Color(Palette.tier(tier))).frame(width: 9, height: 9)
                Text(verbatim: ValueText.tier(tier)).font(.inter(12, .extraBold, relativeTo: .caption))
            }
            Text(verbatim: range).font(.inter(12, .regular, relativeTo: .caption))
                .foregroundStyle(CedarSkyTheme.secondary)
        }
        .padding(.horizontal, 8).padding(.vertical, 7)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 12).fill(Color.white.opacity(0.06)))
        .accessibilityElement(children: .combine)
    }
}

/// The footer on Weather and Consensus (to-do #42, owner, 29 Nov 2026), one line on every place:
/// "Adaptive Consensus™ · 9 models via Open-Meteo.com". "Adaptive Consensus™" opens Data and credits;
/// "Open-Meteo.com" stays a link, because Open-Meteo's licence asks for "a link next to any location
/// Open-Meteo data are displayed" (https://open-meteo.com/en/licence, read 29 Nov 2026).
/// N is counted from the file on screen (`FooterText.modelCount`), never fixed.
struct SourceLine: View {
    let forecast: PlaceForecast
    var openCredits: () -> Void = {}

    var body: some View {
        let count = FooterText.modelCount(forecast)
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 0) { parts(count) }.fixedSize()
            VStack(spacing: 0) { parts(count) }
        }
        .font(.inter(12, .semibold, relativeTo: .caption))
        .foregroundStyle(ForecastInk())
        .multilineTextAlignment(.center)
        .padding(.horizontal, 14)
        .frame(maxWidth: .infinity)
    }

    @ViewBuilder
    private func parts(_ count: Int) -> some View {
        Button(action: openCredits) {
            HStack(spacing: 6) {
                BrandCircles()
                    .frame(width: 16, height: 16)
                Text(verbatim: FooterText.brand)
                    .foregroundStyle(ForecastInk())
                    .underline()
            }
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(verbatim: FooterText.creditsLabel(count)))
        .accessibilityHint(Text("Opens Data and credits", comment: "Footer: VoiceOver hint on Adaptive Consensus"))
        Link(destination: AboutText.openMeteoURL) {
            Text("Weather data by Open-Meteo.com")
                .foregroundStyle(CedarSkyTheme.link.color)
                .underline()
                .padding(.horizontal, 8)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .accessibilityHint(Text("Opens open-meteo.com"))
    }
}

/// Footer and no-station strings, with N counted from the file.
nonisolated enum FooterText {
    static let brand = String(localized: "Adaptive Consensus™", comment: "Footer: the feature name, with the trademark sign. Never ®.")

    /// Forecast models used for this place, each once, the climate normal left out (`PlaceForecast.modelIDs`).
    static func modelCount(_ forecast: PlaceForecast) -> Int {
        forecast.modelIDs.count
    }

    /// " · 9 models via " (the text between the two links).
    static func middle(_ count: Int) -> String {
        switch count {
        case 0: String(localized: " · via ", comment: "Footer, between Adaptive Consensus and Open-Meteo.com, when the file lists no models")
        case 1: String(localized: " · 1 model via ", comment: "Footer, between Adaptive Consensus and Open-Meteo.com")
        default: String(localized: " · \(count) models via ", comment: "Footer, between Adaptive Consensus and Open-Meteo.com. Value: models in the file")
        }
    }

    /// VoiceOver label on "Adaptive Consensus™" (the trademark sign is left out of speech).
    static func creditsLabel(_ count: Int) -> String {
        switch count {
        case 0: String(localized: "Adaptive Consensus, data and credits", comment: "Footer: VoiceOver label")
        case 1: String(localized: "Adaptive Consensus of 1 model, data and credits", comment: "Footer: VoiceOver label")
        default: String(localized: "Adaptive Consensus of \(count) models, data and credits", comment: "Footer: VoiceOver label. Value: models in the file")
        }
    }

}

/// The words for places with no truth station (to-do #70): the info button, its sheet, and the empty rings.
nonisolated enum NoStationText {
    static let title = String(localized: "No local weather station",
                              comment: "Title of the info at places without a station (button beside the place name)")

    static let buttonHint = String(localized: "Explains what is different at a place with no weather station",
                                   comment: "VoiceOver hint on the red info button beside the place name")

    /// The main text, with the same model count as the footer.
    static func body(_ count: Int) -> String {
        let models = count == 1
            ? String(localized: "1 model", comment: "No-station info: the model count")
            : String(localized: "\(count) models", comment: "No-station info: the model count. Value: models in the file")
        return String(localized: "There's no weather station here, so the forecast is a plain average of \(models), without local scoring. Certainty can't be measured without a station, so each day's Certainty ring stays empty, with a dash.",
                      comment: "Info at places without a station. Value: '9 models'")
    }

    /// "The nearest place with a station is Kitimat."
    static func nearest(_ name: String) -> String {
        String(localized: "The nearest place with a station is \(name).",
               comment: "Info at places without a station. Value: a catalogue place that has a station")
    }

    /// Beside the big empty ring in a day's consensus.
    static let certaintyWhy = String(localized: "Certainty needs readings from a local weather station, and there isn't one here.",
                                     comment: "Day consensus sheet at a place with no station, beside the empty ring")

    /// The models are averaged with no weights.
    static let plainAverage = String(localized: "With no local scores, every model counts the same.",
                                     comment: "At a place with no station: how the models are blended")

    /// The same on a town blend's unscored day (to-do #71).
    static let plainAverageAhead = String(localized: "With no local scores this far ahead, every model counts the same.",
                                          comment: "Day past the scored days (Terrace days 8 to 14): how the models are blended")

    /// "HOW 8 MODELS WERE BLENDED".
    static func modelsHead(_ count: Int) -> String {
        (count == 1
            ? String(localized: "How 1 model was used")
            : String(localized: "How \(count) models were combined", comment: "Heading over the model list at a place with no station"))
            .uppercased()
    }
}

/// What the red info button opens: no station here, a plain average, no Certainty, the nearest station place.
struct NoStationInfo: View {
    let forecast: PlaceForecast

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                NoStationInfoGlyph(size: 22)
                Text(verbatim: NoStationText.title)
                    .font(.inter(18, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.isHeader)
            }
            Text(verbatim: NoStationText.body(FooterText.modelCount(forecast)))
                .font(.inter(14, .regular, relativeTo: .subheadline))
                .foregroundStyle(Color.white)
                .fixedSize(horizontal: false, vertical: true)
            if let nearest = forecast.place.nearestStationPlace() {
                Text(verbatim: NoStationText.nearest(nearest.name))
                    .font(.inter(14, .semibold, relativeTo: .subheadline))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

/// The words for a town blend (to-do #71, Terrace): the info button beside the place name and its sheet.
nonisolated enum TownBlendText {
    static func title(_ place: String) -> String {
        String(localized: "How \(place) is checked",
               comment: "Title of the info beside the place name at a town blend (Terrace). Value: the place name")
    }

    static let buttonHint = String(localized: "Explains which weather stations check this place's forecast",
                                   comment: "VoiceOver hint on the info button beside the place name at a town blend (Terrace)")

    /// "Terrace's forecast is for town. ..."
    static func body(place: String, station: String, town: String, lastDay: Int) -> String {
        String(localized: "\(place)'s forecast is for town. Each model's say comes from its record at \(station), and its habit fix and Certainty from the town air station, \(town). Days 1 to \(lastDay) are checked this way; later days and rain are a plain average of the models.",
               comment: "Info at a town blend (Terrace). Values: place name, the truth station (Terrace A (airport)), the town station, the last scored day")
    }
}

/// What the info button beside the place name opens at a town blend.
struct TownBlendInfo: View {
    let forecast: PlaceForecast

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                TownBlendInfoGlyph(size: 22)
                Text(verbatim: TownBlendText.title(forecast.place.name))
                    .font(.inter(18, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityAddTraits(.isHeader)
            }
            if let station = forecast.place.truthStation, let town = station.townCorrection {
                Text(verbatim: TownBlendText.body(place: forecast.place.name, station: station.name, town: town.name,
                                                  lastDay: DayRowText.lastScoredDay(forecast) ?? 7))
                    .font(.inter(14, .regular, relativeTo: .subheadline))
                    .foregroundStyle(Color.white)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

// `TownBlendInfoGlyph` and `NoStationInfoGlyph` live in `ForecastShared/Screens/DayParts.swift`
// so the app and widgets share one copy.

struct TownBlendInfoButton: View {
    let forecast: PlaceForecast
    let style: SkyStyle
    @State private var showing = false

    var body: some View {
        Button { showing = true } label: {
            TownBlendInfoGlyph(size: 22)
                .frame(width: 44, height: 44)
                .contentShape(Circle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(verbatim: TownBlendText.title(forecast.place.name)))
        .accessibilityHint(Text(verbatim: TownBlendText.buttonHint))
        .sheet(isPresented: $showing) {
            InfoSheet { TownBlendInfo(forecast: forecast) }
        }
    }
}

/// The red ⓘ beside the place name at places without a local truth station (to-do #70). Soft rose red, never the
/// deep red of a weather warning. Opens a short sheet.
struct NoStationInfoButton: View {
    let forecast: PlaceForecast
    let style: SkyStyle
    @State private var showing = false

    var body: some View {
        Button { showing = true } label: {
            NoStationInfoGlyph(size: 22)
                .frame(width: 44, height: 44)
                .contentShape(Circle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(verbatim: NoStationText.title))
        .accessibilityHint(Text(verbatim: NoStationText.buttonHint))
        .sheet(isPresented: $showing) {
            InfoSheet { NoStationInfo(forecast: forecast) }
        }
    }
}

/// The short info sheet behind the button beside the place name, with Done.
struct InfoSheet<Content: View>: View {
    @ViewBuilder let content: Content
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                content
                Button { dismiss() } label: {
                    Text("Done", comment: "Closes the no-station info")
                        .font(.inter(15, .bold, relativeTo: .body))
                        .foregroundStyle(CedarSkyTheme.link.color)
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .overlay(Capsule().strokeBorder(CedarSkyTheme.link.color.opacity(0.6)))
                }
                .buttonStyle(.plain)
            }
            .padding(20)
            .padding(.top, 8)
        }
        .foregroundStyle(.white)
        .presentationDetents([.medium, .large])
        #if os(iOS)
        .presentationDragIndicator(.visible)
        #endif
        .skyPresentation()
        #if os(macOS)
        .frame(minWidth: 380, idealWidth: 420, minHeight: 260)
        #endif
    }
}

#if DEBUG
extension ForecastScreenModel {
    /// Real published data saved on 25 Nov 2026 (`PreviewContent/preview-fixture-...json`, a development
    /// asset left out of archives), never the network. `offline: true` makes every refresh fail as offline.
    /// `withNow: true` adds the real Kitimat Forest Ave observation of 25 Nov 2026 21:00 UTC
    /// (`PreviewContent/preview-now-kitimat-2026-11-25T2100Z.json`, as the backend published it) as the `now` block.
    /// `trackRecord`: the file scored and published locally on 27 Nov 2026 00:49 UTC from the `data` branch
    /// with the track record code (real data, before the live file had the block), instead of the 25 Nov file.
    /// `beta`: a real file with the beta fields (today, hourly, blocks, conditions), published on 28 Nov 2026 05:57 UTC
    /// from a copy of the `data` branch (`PreviewContent/preview-beta-kitimat-2026-11-28T0557Z.json`).
    /// A saved file from `PreviewContent/` by name, never the network.
    static func previewFile(_ name: String) -> ForecastScreenModel {
        let url = Bundle.main.url(forResource: name, withExtension: "json")!
        let data = try! Data(contentsOf: url)
        let forecast = try! ForecastDecoder.decode(data)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        let loader = ForecastLoader(store: store) { _ in data }
        return ForecastScreenModel(placeID: "kitimat", forecast: forecast, loader: loader, backtest: nil)
    }

    static func previewFixture(offline: Bool = false, withNow: Bool = false, trackRecord: Bool = false,
                               beta: Bool = false) -> ForecastScreenModel {
        let name = beta ? "preview-beta-kitimat-2026-11-28T0557Z"
            : trackRecord ? "preview-track-record-kitimat-2026-11-27T0049Z" : "preview-fixture-kitimat-2026-11-25T0407Z"
        let url = Bundle.main.url(forResource: name, withExtension: "json")!
        var data = try! Data(contentsOf: url)
        if withNow {
            let nowURL = Bundle.main.url(forResource: "preview-now-kitimat-2026-11-25T2100Z", withExtension: "json")!
            var object = try! JSONSerialization.jsonObject(with: data) as! [String: Any]
            object["now"] = try! JSONSerialization.jsonObject(with: Data(contentsOf: nowURL))
            data = try! JSONSerialization.data(withJSONObject: object)
        }
        let forecast = try! ForecastDecoder.decode(data)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        let fileData = data
        let loader = ForecastLoader(store: store) { _ in
            if offline { throw URLError(.notConnectedToInternet) }
            return fileData
        }
        var backtest: Backtest?
        if trackRecord, let url = Bundle.main.url(forResource: "preview-backtest-kitimat", withExtension: "json"),
           let bytes = try? Data(contentsOf: url) {
            backtest = BacktestLoader.decode(bytes)
        }
        return ForecastScreenModel(placeID: "kitimat", forecast: forecast, loader: loader, backtest: backtest)
    }
}

/// Fixture times. The file was issued 25 Nov 2026 04:07 UTC. Kitimat clocks are UTC-7 in the iOS 27.2
/// time zone data; the sun rises about 16:20 UTC and sets about 00:24 UTC on that date.
enum PreviewClock {
    static let fresh = ISO8601DateFormatter().date(from: "2026-11-25T05:00:00Z")!     // night, about 1 hour old
    static let afternoon = ISO8601DateFormatter().date(from: "2026-11-25T21:00:00Z")! // day, stale (17 hours)
    static let stale = ISO8601DateFormatter().date(from: "2026-11-25T16:30:00Z")!     // dawn, stale (12 hours)
    /// 40 minutes after the preview observation (21:00 UTC).
    static let observedFresh = ISO8601DateFormatter().date(from: "2026-11-25T21:40:00Z")!
    /// 5 hours after it: dimmed.
    static let observedOld = ISO8601DateFormatter().date(from: "2026-11-26T02:05:00Z")!
    /// The beta file (issued 28 Nov 2026 05:57 UTC): 10 minutes after its observation, at night.
    static let beta = ISO8601DateFormatter().date(from: "2026-11-28T06:06:00Z")!
    /// The beta file at midday in Kitimat (its observation is then too old to show).
    static let betaMidday = ISO8601DateFormatter().date(from: "2026-11-28T20:00:00Z")!
}

#Preview("Beta: Weather with hourly and conditions") {
    WeatherScreen(model: .previewFixture(beta: true))
        .environment(\.nowOverride, PreviewClock.beta)
}

#Preview("Beta: midday") {
    WeatherScreen(model: .previewFixture(beta: true))
        .environment(\.nowOverride, PreviewClock.betaMidday)
}

#Preview("Beta: largest text") {
    WeatherScreen(model: .previewFixture(beta: true))
        .environment(\.nowOverride, PreviewClock.beta)
        .dynamicTypeSize(.accessibility5)
}

#Preview("Weather, light") {
    WeatherScreen(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.fresh)
        .preferredColorScheme(.light)
}

#Preview("Weather with the Now card") {
    WeatherScreen(model: .previewFixture(withNow: true))
        .environment(\.nowOverride, PreviewClock.observedFresh)
}

#Preview("Now card, 5 hours old, imperial") {
    WeatherScreen(model: .previewFixture(withNow: true))
        .environment(\.nowOverride, PreviewClock.observedOld)
        .environment(\.unitChoice, UnitChoice(temperature: .fahrenheit, rain: .inches, wind: .milesPerHour, pressure: .inchesOfMercury))
}

#Preview("Weather, dark") {
    WeatherScreen(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.fresh)
        .preferredColorScheme(.dark)
}

#Preview("Stale and offline, daytime", traits: .portrait) {
    WeatherScreen(model: .previewFixture(offline: true))
        .environment(\.nowOverride, PreviewClock.afternoon)
}

#if os(iOS)
#Preview("Landscape", traits: .landscapeLeft) {
    WeatherScreen(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.stale)
}

#endif

#Preview("Largest text") {
    WeatherScreen(model: .previewFixture())
        .environment(\.nowOverride, PreviewClock.fresh)
        .dynamicTypeSize(.accessibility3)
}
#Preview("Day rows, largest text") {
    @Previewable @State var expanded: Int? = 1
    let model = ForecastScreenModel.previewFixture()
    ScrollView {
        ForecastCard(forecast: model.forecast!, expandedDay: $expanded, now: PreviewClock.fresh).padding(16)
    }
    .background(CedarSkyTheme.navyDeep.color)
    .dynamicTypeSize(.accessibility3)
}

#Preview("Day rows, daytime sky") {
    @Previewable @State var expanded: Int? = 1
    let model = ForecastScreenModel.previewFixture()
    ScrollView {
        ForecastCard(forecast: model.forecast!, expandedDay: $expanded, now: PreviewClock.fresh).padding(16)
    }
    .forecastSurface(SkyStyle.calm.theme, sky: .calm)
    // Render with the canvas Contrast variant set to Increased Contrast.
}
#endif
