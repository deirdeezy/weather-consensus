import SwiftUI

/// The Marine tab (owner, to-do #74, 3 Dec 2026): its own tab on iPhone and its own page on the Mac, not tied to a
/// place. Built so a boater finds the answer at a glance, in this order: ECCC marine warnings (only when there are
/// some, or when the check is not good), the buoy right now, ECCC's own forecast, the model's next hours and days,
/// the trip planner, tides (a link to CHS, never their values) and fishing tiles. Grid points, model runs and the
/// full source list sit behind the info button (`MarineDetailsSheet`); each card keeps its own linked credit.
/// Times are the area's local time. Never says "safe" or "go".
struct MarineScreen: View {
    let store: MarineStore
    /// Share the other tabs' sky, falling back to the area's daylight and model rain.
    var skyForecast: PlaceForecast? = nil
    @SceneStorage("marineArea") private var areaID = CoastalArea.douglasChannel.rawValue
    @State private var doc: MarineForecast?
    @Environment(\.scenePhase) private var phase
    @State private var recovery = 0
    @State private var cached = false
    @State private var loading = true
    @State private var launch: Date?
    @State private var back: Date?
    @State private var showDetails = false
    @ForecastColumns private var wide
    @Environment(\.nowOverride) private var fixedNow
    @Environment(\.livingSky) private var livingSky
    @State private var topInset: CGFloat = 0
    @Environment(\.drawsScreenSky) private var drawsScreenSky

    init(store: MarineStore = .shared, skyForecast: PlaceForecast? = nil, launch: Date? = nil) {
        self.skyForecast = skyForecast
        self.store = store
        _launch = State(initialValue: launch)
    }

    private var area: CoastalArea { CoastalArea.withID(areaID) ?? .douglasChannel }

    /// The title is a menu only when there is more than one area to choose.
    static func offersPicker(_ areas: [CoastalArea]) -> Bool { areas.count > 1 }

    var body: some View {
        TimelineView(.everyMinute) { clock in
            let now = fixedNow ?? clock.date
            let style = sky(now: now)
            ScrollViewReader { proxy in
                ScrollView {
                    content(now: now, style: style)
                        .environment(\.cardFill, .on(style))   // glass cards on the sky (to-do #85)
                        .padding(.horizontal, 16)
                        .padding(.top, 8)
                        .padding(.bottom, 24)
                        .frame(maxWidth: wide ? 1100 : 640)
                        .frame(maxWidth: .infinity)
                        .background(alignment: .top) {
                            if drawsScreenSky { BlueSky(style: style).frame(height: 500).padding(.top, -topInset) }
                        }
                }
                .onGeometryChange(for: CGFloat.self, of: { $0.safeAreaInsets.top }) { topInset = $0 }
                .scrollIndicators(.hidden)
                .scrollEdgeEffectHidden(for: .top)
                #if DEBUG && os(iOS)
                .task(id: doc?.published) {
                    // `-marineSection trip` scrolls to that card's top, `trip-end` to its bottom (simulator screenshots only).
                    guard doc != nil, let section = DebugLaunch.marineSection else { return }
                    try? await Task.sleep(for: .milliseconds(300))
                    if section.hasSuffix("-end") { proxy.scrollTo(String(section.dropLast(4)), anchor: .bottom) }
                    else { proxy.scrollTo(section, anchor: .top) }
                }
                #endif
            }
            .forecastSurface(style.theme, sky: style)
            .readableEdges(style.theme)
            .refreshable { await refresh() }
        }
        .environment(\.timeZone, area.zone)
        .sheet(isPresented: $showDetails) {
            MarineDetailsSheet(area: area, doc: doc, now: fixedNow ?? .now)
                .environment(\.forecastSky, sky(now: fixedNow ?? .now))
        }
        // Loads on appear and for a new area, then rechecks every 10 minutes while the tab is on screen.
        .task { await RefreshRecovery.watch { recovery += 1 } }
        .onChange(of: phase) { _, phase in
            if phase == .active { recovery += 1 }
        }
        .task(id: "\(areaID)-\(recovery)") {
            if doc?.area != area.rawValue { doc = await store.saved(area) }
            if doc == nil { cached = false }
            await refresh()
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(600))
                if Task.isCancelled { break }
                await refresh()
            }
        }
    }

    // MARK: Layout

    @ViewBuilder
    private func content(now: Date, style: SkyStyle) -> some View {
        let launchTime = launch ?? MarineTripDefaults.launch(now: now)
        let backTime = back ?? launchTime.addingTimeInterval(4 * 3600)
        let launchBinding = Binding<Date>(get: { launchTime }, set: { launch = $0 })
        let backBinding = Binding<Date>(get: { backTime }, set: { back = $0 })
        let hours = doc?.hours(at: now) ?? []
        // AnyLayout keeps each column's identity when the size class changes (iPhone Duo fold and unfold).
        let layout = wide ? AnyLayout(HStackLayout(alignment: .top, spacing: 20)) : AnyLayout(VStackLayout(spacing: 14))
        VStack(spacing: 14) {
            header(style: style)
            banners(now: now)
            MarineWarningSection(area: area, bulletin: doc?.official, now: now)
            layout {
                VStack(spacing: 14) {
                    MarineNowCard(area: area, buoy: doc?.buoy, now: now).id("now")
                    MarineOfficialCard(area: area, bulletin: doc?.official, now: now).id("forecast")
                    MarineHoursCard(area: area, doc: doc, hours: hours, now: now).id("hours")
                }
                VStack(spacing: 14) {
                    MarineDaysCard(area: area, hours: hours, now: now).id("days")
                    MarineTripCard(area: area, doc: doc, now: now,
                                   launch: launchBinding, back: backBinding).id("trip")
                    MarineTideCard(area: area, launch: launchTime, back: backTime).id("tides")
                    MarineFishingCard(area: area, buoy: doc?.buoy, day: launchTime, now: now).id("fishing")
                }
            }
            footer(now: now).id("footer")
            BrandSignOff()
        }
    }

    private func header(style: SkyStyle) -> some View {
        HStack(spacing: 12) {
            if Self.offersPicker(CoastalArea.all) {
                Menu {
                    Picker(selection: $areaID) {
                        ForEach(CoastalArea.all) { Text(verbatim: $0.name).tag($0.rawValue) }
                    } label: { Text("Marine area") }
                } label: {
                    HStack(spacing: 6) {
                        PlaceTitlePill(name: area.name, style: style, showsPin: false)
                        Image(systemName: "chevron.down").font(.system(size: 14, weight: .bold))
                            .foregroundStyle(.white)
                    }
                }
                .accessibilityLabel(Text("Marine area: \(area.name)"))
                .accessibilityHint(Text("Choose another marine area"))
            } else {
                PlaceTitlePill(name: area.name, style: style, showsPin: false)
            }
            Spacer(minLength: 0)
            Button { showDetails = true } label: {
                // Same size, weight and backdrop as the Weather tab's menu button.
                Image(systemName: "info")
                    .font(.system(size: 20, weight: .semibold))
                    .foregroundStyle(.white)
                    .frame(width: 44, height: 44)
                    .background(Circle().fill(CedarSkyTheme.glass))
            }
            .buttonStyle(.plain)
            .accessibilityLabel(Text("Marine sources and details"))
            .accessibilityHint(Text("Shows the wind levels, model details and every source"))
        }
    }

    @ViewBuilder
    private func banners(now: Date) -> some View {
        if loading && doc == nil {
            BrandLoader(
                caption: String(localized: "Loading marine data"),
                size: 28,
                captionColor: Color.white,
                axis: .horizontal
            )
            .frame(maxWidth: .infinity, alignment: .leading)
            .marineBanner()
        } else if doc == nil {
            Card {
                BrandEmptyState(
                    title: "",
                    message: String(localized: "Marine data unavailable. The official links below still work.")
                )
            }
        } else if cached, let doc, let note = RefreshRecovery.note(doc.published, now: now, zone: area.zone) {
            Text(verbatim: note)
                .font(.inter(13, .medium, relativeTo: .footnote))
                .foregroundStyle(CedarSkyTheme.secondary)
        }
    }

    private func footer(now: Date) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Label {
                Text("Trip planning only. Not for navigation: use official charts, forecasts and warnings.")
            } icon: { Image(systemName: "exclamationmark.circle") }
            Text("Times are \(area.tideStationName) local time (\(area.zone.abbreviation(for: now) ?? area.zone.identifier)).")
                .foregroundStyle(CedarSkyTheme.secondary)
        }
        .fixedSize(horizontal: false, vertical: true)
        .frame(maxWidth: .infinity, alignment: .leading)
        .marineBanner()
    }

    private func sky(now: Date) -> SkyStyle {
        guard livingSky else { return .calm }
        if let skyForecast { return SkyStyle.current(for: skyForecast, now: now) }
        let sun = SolarTimes(date: now, latitude: area.daylightLatitude, longitude: area.daylightLongitude, timeZone: area.zone)
        let rain = doc?.hour(for: now, now: now)?.rain ?? 0
        return SkyStyle(time: SkyTime.at(now, solar: sun), weather: rain >= 0.2 ? .rain : nil)
    }

    private func refresh() async {
        let selected = area
        let result = await store.load(selected)
        guard !Task.isCancelled, selected == area else { return }
        doc = result.0
        cached = result.cached
        loading = false
    }
}

nonisolated enum MarineTripDefaults {
    /// Launch at the next whole hour, so the planner opens on a forecast hour.
    static func launch(now: Date) -> Date {
        let hour = (now.timeIntervalSince1970 / 3600).rounded(.up) * 3600
        return Date(timeIntervalSince1970: hour)
    }
}

extension View {
    func marineBanner() -> some View {
        self.font(.inter(13, .semibold, relativeTo: .footnote))
            .foregroundStyle(.white)
            .padding(.horizontal, 14).padding(.vertical, 11)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(CardFillShape(cornerRadius: 18))
            .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
    }
}

/// A cedar green card with an icon, a title, an optional Beta pill, an optional info button and something on the right.
struct MarineCard<Content: View>: View {
    let title: LocalizedStringKey
    let icon: String
    var info: CardInfo? = nil
    var trailing: AnyView? = nil
    @ViewBuilder var content: Content

    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 8) {
                    Image(systemName: icon)
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(Color(Palette.windTint))
                        .frame(width: 28, height: 28)
                        .background(Circle().fill(Color(Palette.windTint).opacity(0.18)))
                        .accessibilityHidden(true)
                    Text(title).font(.inter(18, .extraBold, relativeTo: .headline))
                        .accessibilityAddTraits(.isHeader)
                        .fixedSize(horizontal: false, vertical: true)
                    if let info { CardInfoButton(info: info) }
                    Spacer(minLength: 0)
                    if let trailing { trailing }
                }
                content
            }
        }
    }
}

/// The level in words on its colour, with the range for VoiceOver.
struct StrengthPill: View {
    let strength: MarineStrength
    var small = false

    var body: some View {
        Text(verbatim: strength.name)
            .font(.inter(small ? 11.5 : 12.5, .extraBold, relativeTo: .caption))
            .lineLimit(1)
            .fixedSize()
            .foregroundStyle(Color(MarineStrength.ink))
            .padding(.horizontal, small ? 7 : 9)
            .padding(.vertical, small ? 2.5 : 4)
            .background(Capsule().fill(Color(strength.fill)))
            .accessibilityLabel(Text("Wind level: \(strength.name), \(strength.range)"))
    }
}

/// The gust caution, as prominent as the wind level: same size, the level's colour and a wind mark.
struct GustPill: View {
    let strength: MarineStrength
    var small = false

    var body: some View {
        HStack(spacing: 4) {
            Image(systemName: "wind").font(.system(size: small ? 10 : 11, weight: .heavy))
            Text(verbatim: strength.gustName).lineLimit(1).fixedSize()
        }
        .font(.inter(small ? 11.5 : 12.5, .extraBold, relativeTo: .caption))
        .foregroundStyle(Color(MarineStrength.ink))
        .padding(.horizontal, small ? 7 : 9)
        .padding(.vertical, small ? 2.5 : 4)
        .background(Capsule().fill(Color(strength.fill)))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text("Gust caution: \(strength.gustName), \(strength.range)"))
    }
}

/// The wind level, followed by a gust caution whenever the gusts reach a higher level from 20 kt up, so a calm
/// wind level never stands alone beside strong gusts. Side by side when they fit, else stacked.
struct LevelPills: View {
    let wind: MarineStrength?
    let gust: MarineStrength?
    var small = false
    /// Where stacked pills line up.
    var alignment: HorizontalAlignment = .leading

    init(windKmh: Double?, gustKmh: Double?, small: Bool = false, alignment: HorizontalAlignment = .leading) {
        wind = MarineStrength(kmh: windKmh)
        gust = MarineStrength.gustCaution(gustKmh: gustKmh, windKmh: windKmh)
        self.small = small
        self.alignment = alignment
    }

    var body: some View {
        if wind != nil || gust != nil {
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 6) { pills }
                VStack(alignment: alignment, spacing: 4) { pills }
            }
        }
    }

    @ViewBuilder private var pills: some View {
        if let wind { StrengthPill(strength: wind, small: small) }
        if let gust { GustPill(strength: gust, small: small) }
    }
}

/// One compact credit: the linked source name, then a short note. Wraps under at large text.
struct MarineSourceLine: View {
    let title: String
    let url: URL
    var note: String? = nil
    var linkLabel: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 2) { link; noteText }
            .font(.inter(12.5, .regular, relativeTo: .caption))
            .frame(maxWidth: .infinity, minHeight: 32, alignment: .leading)
    }

    private var link: some View {
        Link(destination: url) {
            HStack(alignment: .firstTextBaseline, spacing: 3) {
                Text(verbatim: title).font(.inter(12.5, .bold, relativeTo: .caption))
                    .multilineTextAlignment(.leading)
                Image(systemName: "arrow.up.right").font(.system(size: 9, weight: .bold)).accessibilityHidden(true)
            }
            .foregroundStyle(CedarSkyTheme.link.color)
        }
        .accessibilityLabel(Text(verbatim: linkLabel ?? title))
        .accessibilityHint(Text("Opens in your browser"))
    }

    @ViewBuilder private var noteText: some View {
        if let note {
            Text(verbatim: note).foregroundStyle(CedarSkyTheme.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// "Open-Meteo.com", linked, beside every Open-Meteo value (its licence asks for a link wherever its
/// data is shown, and for a note of changes: the app averages two ECCC models).
struct MarineModelCredit: View {
    nonisolated static let linkTitle = "Open-Meteo.com"

    var body: some View {
        MarineSourceLine(title: Self.linkTitle, url: AboutText.openMeteoURL,
                         note: String(localized: "ECCC models, averaged by Cedar Sky"),
                         linkLabel: String(localized: "Weather data by Open-Meteo.com",
                                           comment: "Footer: VoiceOver label on the Open-Meteo link"))
    }
}

nonisolated enum MarineFormat {
    static func time(_ date: Date, _ zone: TimeZone, day: Bool = true) -> String {
        var format = Date.FormatStyle(date: day ? .abbreviated : .omitted, time: .shortened)
        format.timeZone = zone
        return date.formatted(format)
    }

    /// "3 PM".
    static func hour(_ date: Date, _ zone: TimeZone) -> String {
        date.formatted(Date.FormatStyle(timeZone: zone).hour())
    }

    /// "2:00 PM" today, "Sat 2:00 PM" on another day.
    static func clock(_ date: Date, now: Date, _ zone: TimeZone) -> String {
        AlertText.time(date, now: now, timeZone: zone)
    }

    /// "Today", "Tomorrow", then "Sat".
    static func dayName(_ date: Date, now: Date, _ zone: TimeZone) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        if calendar.isDate(date, inSameDayAs: now) { return String(localized: "Today") }
        if let next = calendar.date(byAdding: .day, value: 1, to: now), calendar.isDate(date, inSameDayAs: next) {
            return String(localized: "Tomorrow")
        }
        return date.formatted(Date.FormatStyle(timeZone: zone).weekday(.abbreviated))
    }

    static func age(_ date: Date, at now: Date) -> String {
        let format = RelativeDateTimeFormatter()
        format.unitsStyle = .short
        return format.localizedString(for: date, relativeTo: now)
    }

    static var missing: String { String(localized: "Unavailable") }

    /// "NE 10 kt" (knots, the marine unit), or "10 kt" when calm or the direction is missing.
    static func wind(_ kmh: Double?, direction: Double? = nil) -> String {
        guard let knots = MarineWind.knots(kmh) else { return missing }
        let speed = String(localized: "\(knots)\u{00A0}kt")
        guard let direction, (0...360).contains(direction), knots > 0 else { return speed }
        return String(localized: "\(ValueText.compass(direction))\u{00A0}\(speed)")
    }

    /// Model visibility arrives in metres; shown in km or mi, never as a tide-style height.
    static func visibility(_ metres: Double?, miles: Bool) -> String {
        guard let metres, (0...1_000_000).contains(metres) else { return missing }
        let n = (miles ? metres / 1609.344 : metres / 1000).formatted(.number.precision(.fractionLength(0...1)))
        return miles ? String(localized: "\(n) mi") : String(localized: "\(n) km")
    }

    static func height(_ metres: Double?, feet: Bool) -> String {
        guard let metres else { return missing }
        let n = (feet ? metres / 0.3048 : metres).formatted(.number.precision(.fractionLength(1)))
        return feet ? String(localized: "\(n)\u{00A0}ft") : String(localized: "\(n)\u{00A0}m")
    }
}
