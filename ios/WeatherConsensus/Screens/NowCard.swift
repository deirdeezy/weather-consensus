import SwiftUI

/// The Now card at the top of the Weather tab: the latest observation at the place's approved station,
/// from the file's optional `now` block. Built from the design canvas's top card ("CURRENT CONDITIONS",
/// `Main.dc.html`). Option b (owner decision, 28 Nov 2026): the station observation as before, plus the
/// condition from `now.condition` (rain or snow measured by the station, the sky from the forecast) and
/// today's high and low (`today`: the station so far and the forecast for the rest of the day). Both are a
/// beta with no accuracy claim. No summary line.
///
/// - One label line, "Observed at <station>, X min ago", X counted from the oldest value shown (including blended
///   readings). The newer-record and nearby-station lines (`NowText.newerLine`, `NowText.blendLine`) are no longer
///   shown on the card (owner, 28 Nov 2026: less backend detail on the Weather tab). The card dims and hides by the
///   oldest reading used.
/// - Tiles (owner, 10 Dec 2026): on the narrow layout, all six tiles (Last hour, Wind, Sun, Humidity, Pressure and
///   Moon) stay hidden behind "More" and reset to collapsed on a cold start and whenever the app returns from the
///   background. On the wide layout (`hero`), all six tiles stay visible with no "More". No "LATEST OBSERVATION"
///   heading; the Beta pill and info button sit at the top right.
/// - Over 3 h old: values dimmed, "Last observation X h ago". Over 12 h: values hidden, label only.
/// - Units follow Settings. Clock times use the phone's own time zone.
/// - Feels like: wind chill from 10 °C (50 °F) down, a wider range than Environment Canada shows, or humidex
///   (`FeelsLike`), otherwise the air temperature.
/// - Sunrise and sunset come from `SolarTimes` (worked out on the phone, not observed).
struct NowCard: View {
    let observation: StationObservation
    let place: PlaceForecast.Place
    let now: Date
    var today: TodayForecast? = nil
    /// Environment Canada's fog forecast (29 Nov 2026): a Fog chip when it names fog for the current part of the day.
    var fog: FogForecast? = nil
    /// The file, for the plain-language summary under the reading (owner, 5 Dec 2026, to-do #91).
    var summary: PlaceForecast? = nil

    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.colorSchemeContrast) private var contrast
    @Environment(\.scenePhase) private var scenePhase
    /// Collapsed on cold start and after returning from the background (owner, 10 Dec 2026). Not persisted.
    @State private var tilesState = NowTilesState()
    @ForecastColumns private var wide
    @State private var showsInfo = false
    @State private var showsFog = false

    private var placeTimeZone: TimeZone { place.timeZone }

    /// ECCC's sentences that cover the part of the day we are in now (night, morning, afternoon, evening at the place).
    private var fogNow: [FogForecast.Mention] {
        guard let fog else { return [] }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = placeTimeZone
        return fog.mentions(date: LocalDate.of(now, in: placeTimeZone), slot: calendar.component(.hour, from: now) / 6, now: now)
    }

    var body: some View {
        // The card's age is its oldest value's (minute and hourly records can differ by up to an hour; a blend's
        // readings can be older still).
        let age = ObservationAge(observedAt: observation.cardAsOf, now: now)
        let dim = age.state == .dimmed && contrast != .increased ? NowText.dimOpacity : 1
        VStack(alignment: .leading, spacing: hero ? 10 : 12) {
            if age.state == .hidden {
                staleHeader(age: age, showsControls: true)
            } else if hero {
                topBar(age: age)
                // Wide (Mac redesign, 4 Dec 2026): the reading on the left, every tile beside it.
                HStack(alignment: .top, spacing: 18) {
                    // Left-aligned: hero at the top of the grid, summary tile at its bottom (to-do #92).
                    VStack(alignment: .leading, spacing: 10) {
                        temperatureBlock
                        pointStationNote
                        Spacer(minLength: 0)
                        summaryLine
                    }
                    .frame(width: NowHero.readingWidth, alignment: .leading)
                    .frame(maxHeight: .infinity, alignment: .top)
                    tiles
                }
                .opacity(dim)
            } else {
                if age.state != .fresh {
                    staleHeader(age: age, showsControls: !dynamicTypeSize.isAccessibilitySize)
                }
                narrowTemperatureBlock(age: age, dim: dim)
                if dynamicTypeSize.isAccessibilitySize {
                    topControls(age: age)
                        .padding(.horizontal, 4)
                }
                Group {
                    pointStationNote
                    summaryLine
                    tiles
                }
                .opacity(dim)
            }
        }
        .padding(EdgeInsets(top: 16, leading: 16, bottom: hero ? 16 : 10, trailing: 16))
        .frame(maxWidth: .infinity, alignment: .leading)
        .foregroundStyle(.white)
        .background {
            CardFillShape(cornerRadius: 28)
                .overlay(alignment: .topLeading) {
                    // Decoration at a fixed height (canvas), so left out when larger text moves the content.
                    if age.state != .hidden && !dynamicTypeSize.isAccessibilitySize {
                        Ridges().allowsHitTesting(false).accessibilityHidden(true)
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 28, style: .continuous))
        }
        .overlay(RoundedRectangle(cornerRadius: 28, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
        .shadow(color: Color(Palette.ink).opacity(0.22), radius: 12, y: 10)
        .onChange(of: scenePhase) { _, phase in
            tilesState.handle(phase)
        }
    }

    // MARK: Parts

    /// Wide layout top bar: no "LATEST OBSERVATION" heading (owner, 10 Dec 2026); the Beta pill and info button
    /// sit at the top right, with the stale age lines on the left when over 3 h old.
    private func topBar(age: ObservationAge) -> some View {
        HStack(alignment: .top, spacing: 8) {
            if age.state != .fresh {
                staleLabel(age: age)
            }
            Spacer(minLength: 0)
            topControls(age: age)
        }
        .padding(.horizontal, 4)
    }

    /// Over 3 h old, the age lines show on the card so old values are never passed off as fresh.
    @ViewBuilder
    private func staleHeader(age: ObservationAge, showsControls: Bool) -> some View {
        if dynamicTypeSize.isAccessibilitySize {
            VStack(alignment: .leading, spacing: 6) {
                staleLabel(age: age)
                if showsControls { topControls(age: age) }
            }
            .padding(.horizontal, 4)
        } else {
            HStack(alignment: .top, spacing: 8) {
                staleLabel(age: age)
                Spacer(minLength: 0)
                if showsControls { topControls(age: age) }
            }
            .padding(.horizontal, 4)
        }
    }

    private func staleLabel(age: ObservationAge) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            ForEach(NowText.label(observation, age: age), id: \.self) { line in
                Text(verbatim: line)
                    .font(.inter(13.5, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }

    /// The card's Beta pill just to the left of the info button on one line (owner, 10 Dec 2026).
    private func topControls(age: ObservationAge) -> some View {
        HStack(spacing: 8) {
            headerBeta
            infoButton(age: age)
        }
        .frame(minHeight: dynamicTypeSize.isAccessibilitySize ? 44 : 20)
    }

    private func infoButton(age: ObservationAge) -> some View {
        let compact = !dynamicTypeSize.isAccessibilitySize
        return Button { showsInfo = true } label: {
            Image(systemName: "info.circle")
                .font(.system(size: 15, weight: .semibold))
                .foregroundStyle(Color(Palette.textSecondary))
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text("About this observation"))
        .popover(isPresented: $showsInfo) { infoPopup(age: age) }
        .padding(.horizontal, compact ? -12 : 0)
        .padding(.vertical, compact ? -12 : 0)
    }

    /// "Fog" from Environment Canada's forecast for this part of the day; tap for ECCC's own sentence, when it was
    /// issued and the credit. Not measured and not ours: no accuracy claim.
    private func fogChip(_ mentions: [FogForecast.Mention], fog: FogForecast) -> some View {
        Button { showsFog = true } label: {
            HStack(spacing: 4) {
                Image(systemName: "cloud.fog.fill").font(.system(size: 11, weight: .bold))
                Text(verbatim: FogText.short(mentions)).font(.inter(12, .extraBold, relativeTo: .caption))
            }
            .foregroundStyle(.white)
            .padding(.horizontal, 9).padding(.vertical, 4)
            .background(Capsule().fill(Color.white.opacity(0.18)))
            .padding(.vertical, 8)
            .contentShape(Rectangle())
            .padding(.vertical, -8)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(verbatim: FogText.spoken(mentions)))
        .accessibilityHint(Text("Shows Environment Canada's fog forecast", comment: "VoiceOver hint, Now card Fog chip"))
        .popover(isPresented: $showsFog) {
            VStack(alignment: .leading, spacing: 8) {
                ForEach(mentions) { m in
                    Text(verbatim: FogText.sentence(m))
                        .font(.inter(15, .semibold, relativeTo: .body))
                        .fixedSize(horizontal: false, vertical: true)
                }
                VStack(alignment: .leading, spacing: 1) {
                    Text(verbatim: FogText.issued(fog, timeZone: placeTimeZone))
                    Text(verbatim: fog.credit)
                }
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
            }
            .foregroundStyle(.white)
            .padding(16)
            .frame(idealWidth: 300, maxWidth: 340, alignment: .leading)
            .presentationBackground(Color(Palette.card))
            .presentationCompactAdaptation(.popover)
        }
    }

    private var isPointPlace: Bool {
        place.id == PlaceForecast.pointID || place.id.hasPrefix("\(PlaceForecast.pointID)-")
    }

    @ViewBuilder private var pointStationNote: some View {
        let lines = isPointPlace ? NowText.pointStationLines(observation) : []
        if !lines.isEmpty {
            VStack(alignment: .leading, spacing: 2) {
                ForEach(lines, id: \.self) { line in
                    Text(verbatim: line)
                        .font(.inter(13, .medium, relativeTo: .footnote))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .padding(.horizontal, 4)
        }
    }

    private func infoPopup(age: ObservationAge) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(verbatim: NowText.infoTitle)
                .font(.inter(17, .extraBold, relativeTo: .headline))
                .accessibilityAddTraits(.isHeader)
            ForEach(NowText.infoLines(observation, now: now, age: age, hasTodayForecast: NowText.today(today, unit: units.temperature) != nil,
                                      timeZone: placeTimeZone, includeDistance: isPointPlace), id: \.self) { line in
                Text(verbatim: line)
                    .font(.inter(15, .regular, relativeTo: .body))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .foregroundStyle(.white)
        .padding(16)
        .frame(idealWidth: 300, maxWidth: 340, alignment: .leading)
        .presentationBackground(Color(Palette.card))
        .presentationCompactAdaptation(.popover)
    }

    /// One Beta mark for the card's modelled values (to-do #92): the condition, feels like, and the day's high and
    /// low, and the temperature too when it is a blend of stations. The measured station values carry none.
    @ViewBuilder private var headerBeta: some View {
        if observation.condition?.condition != nil || betaMarks.blend || betaMarks.feelsLike || betaMarks.today {
            BetaPill().zIndex(1)
        }
    }

    private var summaryLine: some View { summaryLine(centered: false) }

    @ViewBuilder private func summaryLine(centered: Bool) -> some View {
        if let summary { DaySummaryLine(forecast: summary, now: now) }
    }

    @ViewBuilder private var temperatureBlock: some View {
        if hero, let condition = observation.condition?.condition {
            // Wide: temperature with the icon and word to its right, then one info line (to-do #92).
            VStack(alignment: .leading, spacing: 2) {
                HStack(alignment: .center, spacing: 14) {
                    bigTemperature
                    VStack(spacing: 6) {
                        ConditionIcon(condition: condition, night: Daylight.isNight(now, place: place), size: 64,
                                      cloudPct: observation.condition?.cloudPct, rate: observation.precip1hMM)
                        conditionWord(condition)
                    }
                }
                temperatureDetails
            }
            .padding(.horizontal, 4)
        } else {
            stackedTemperatureBlock
        }
    }

    private func narrowTemperatureBlock(age: ObservationAge, dim: Double) -> some View {
        HStack(alignment: .top, spacing: 8) {
            temperatureColumn
                .opacity(dim)
            Spacer(minLength: 0)
            if !dynamicTypeSize.isAccessibilitySize {
                VStack(alignment: .trailing, spacing: 6) {
                    if age.state == .fresh {
                        topControls(age: age)
                    }
                    if let condition = observation.condition?.condition {
                        // The condition word sits under its icon (owner, 5 Dec 2026, to-do #87).
                        VStack(spacing: 6) {
                            ConditionIcon(condition: condition, night: Daylight.isNight(now, place: place), size: 72,
                                          cloudPct: observation.condition?.cloudPct, rate: observation.precip1hMM)
                            conditionWord(condition)
                        }
                        .padding(.top, age.state == .fresh ? 2 : 6)
                        .opacity(dim)
                    }
                }
            }
        }
    }

    private var stackedTemperatureBlock: some View {
        HStack(alignment: .top, spacing: 8) {
            temperatureColumn
            Spacer(minLength: 0)
            if let condition = observation.condition?.condition, !dynamicTypeSize.isAccessibilitySize {
                // The condition word sits under its icon (owner, 5 Dec 2026, to-do #87).
                VStack(spacing: 6) {
                    ConditionIcon(condition: condition, night: Daylight.isNight(now, place: place), size: 72,
                                  cloudPct: observation.condition?.cloudPct, rate: observation.precip1hMM)
                    conditionWord(condition)
                }
                .padding(.top, 6)
            }
        }
    }

    /// "Rain" and its Beta mark; the word is one VoiceOver element, the Beta button another.
    private func conditionWord(_ condition: WeatherCondition) -> some View {
        let word = ConditionText.now(condition, night: Daylight.isNight(now, place: place))
        return HStack(spacing: 8) {
            HStack(spacing: 8) {
                if dynamicTypeSize.isAccessibilitySize {
                    ConditionIcon(condition: condition, night: Daylight.isNight(now, place: place),
                                  cloudPct: observation.condition?.cloudPct, rate: observation.precip1hMM)
                }
                Text(verbatim: word).font(.inter(19, .extraBold, relativeTo: .title3))
                    .fixedSize(horizontal: false, vertical: true)
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: String(localized: "Now: \(word)",
                                                     comment: "VoiceOver, Now card: the current condition (the Beta button follows)")))
        }
    }

    private var betaMarks: NowText.BetaMarks { NowText.betaMarks(observation, today: today) }

    /// The wide layout's card: reading and tiles side by side, all six tiles shown, no "More".
    private var hero: Bool { wide && !dynamicTypeSize.isAccessibilitySize }

    private var temperatureColumn: some View {
        VStack(alignment: .leading, spacing: 6) {
            bigTemperature
            temperatureDetails
        }
        .padding(.horizontal, 4)
    }

    private var bigTemperature: some View {
            HStack(alignment: .top, spacing: 8) {
                HStack(alignment: .top, spacing: 2) {
                    Text(verbatim: NowText.bigTemperature(observation.temp, unit: units.temperature))
                        .font(.inter(hero ? NowHero.bigSize : 84, .bold, relativeTo: .largeTitle))
                        .tracking(hero ? -4.4 : -3.4)
                        .lineLimit(1)
                        .minimumScaleFactor(hero ? 1 : 0.5)
                        .fixedSize(horizontal: hero, vertical: false)
                    Text(verbatim: units.temperature == .celsius ? "°C" : "°F")
                        .font(.inter(hero ? 34 : 28, .semibold, relativeTo: .title))
                        .padding(.top, hero ? 12 : 8)
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(Text(verbatim: NowText.spokenTemperature(observation.temp, unit: units.temperature)))
                // A blend of nearby stations is not one station's reading (to-do #58). Its own element for VoiceOver.
            }
    }

    @ViewBuilder private var temperatureDetails: some View {
        // Wide: feels like, high and low on one line with generous spacing (to-do #92); narrow keeps the rows.
        let line = AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
        line {
            // Feels like sits under the big number (owner, 28 Nov 2026), no longer a tile.
            let feels = FeelsLike.from(temp: observation.temp, windKMH: observation.windKMH, dewPoint: observation.dewPoint)
            HStack(spacing: 8) {
                Text(verbatim: NowText.feelsLine(feels, unit: units.temperature))
                    .font(.inter(hero ? 17 : 15, .medium, relativeTo: .subheadline))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let condition = observation.condition?.condition {
                // Larger text has no room on the right: the word stays here with a small icon.
                let fogNow = self.fogNow
                HStack(spacing: 8) {
                    if dynamicTypeSize.isAccessibilitySize { conditionWord(condition) }
                    if !fogNow.isEmpty, let fog { fogChip(fogNow, fog: fog) }
                }
            }
            if let today = NowText.today(today, unit: units.temperature) {
                let layout = AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
                HStack(spacing: 8) {
                    VStack(alignment: .leading, spacing: 2) {
                        layout {
                            arrowValue("arrow.up", Palette.warm, today.high)
                            arrowValue("arrow.down", Palette.link, today.low)
                        }
                        // No caption here (owner, 28 Nov 2026); the info popup explains the high and low.
                    }
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel(Text(verbatim: today.spoken))
                }
            } else if let soFar = NowText.soFar(observation, unit: units.temperature, now: now, timeZone: placeTimeZone) {
                let layout = AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
                VStack(alignment: .leading, spacing: 2) {
                    layout {
                        arrowValue("arrow.up", Palette.warm, soFar.high)
                        arrowValue("arrow.down", Palette.link, soFar.low)
                    }
                    // No caption here (owner, 28 Nov 2026); the info popup explains the high and low.
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(Text(verbatim: soFar.spoken))
            }
        }
    }

    private func arrowValue(_ symbol: String, _ tint: RGB, _ text: String) -> some View {
        HStack(spacing: 4) {
            Image(systemName: symbol).font(.system(size: 12, weight: .heavy)).foregroundStyle(Color(tint))
            Text(verbatim: text)
        }
        .font(.inter(14, .bold, relativeTo: .subheadline))
    }

    private var tiles: some View {
        let showTiles = !tilesState.visibleTiles(wide: hero).isEmpty
        return VStack(spacing: 8) {
            if showTiles {
                tileGrid
            }
            if !hero {
                Button {
                    withAnimation(.snappy) { tilesState.toggle() }
                } label: {
                    HStack(spacing: 6) {
                        Text(tilesState.expanded ? "Show less" : "More")
                        Image(systemName: "chevron.down")
                            .font(.system(size: 12, weight: .bold))
                            .rotationEffect(.degrees(tilesState.expanded ? 180 : 0))
                            .accessibilityHidden(true)
                    }
                    .font(.inter(14, .bold, relativeTo: .subheadline))
                    .foregroundStyle(Color(Palette.link))
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityHint(Text(tilesState.expanded
                                        ? "Hides precipitation, wind, sun, humidity, pressure and the moon"
                                        : "Shows precipitation, wind, sun, humidity, pressure and the moon"))
            }
        }
    }

    @ViewBuilder
    private var tileGrid: some View {
        let sun = SolarTimes(date: now, latitude: place.lat, longitude: place.lon, timeZone: placeTimeZone)
        let rain = Tile(title: String(localized: "Last hour"), icon: "cloud.rain", tint: Palette.rain,
                        value: ValueText.precipitation(observation.precip1hMM, in: units.rain),
                        note: NowText.precipSoFarNote(observation, unit: units.rain, now: now, timeZone: placeTimeZone),
                        spoken: NowText.spokenPrecip(observation, unit: units.rain, now: now, timeZone: placeTimeZone))
        let wind = Tile(title: String(localized: "Wind"), icon: "wind", tint: Palette.windTint,
                        value: NowText.windValue(observation, unit: units.wind),
                        note: NowText.windNote(observation, unit: units.wind),
                        spoken: NowText.spokenWind(observation, unit: units.wind),
                        graphic: AnyView(WindCompass(degrees: NowText.arrowDegrees(observation, unit: units.wind))))
        let humidity = Tile(title: String(localized: "Humidity"), icon: "drop.fill", tint: Palette.rain,
                            value: ValueText.percent(observation.humidity.map { Int($0.rounded()) }),
                            note: NowText.dewNote(observation.dewPoint, unit: units.temperature),
                            graphic: observation.humidity.map { AnyView(HumidityBar(percent: $0)) })
        // Rising or falling as a red arrow inside the dial (owner, 5 Dec 2026); "Steady" stays a word. VoiceOver
        // still hears the tendency.
        let trend = PressureTrend(observation.pressureTendency)
        let pressureValue = ValueText.pressure(observation.pressureKPA, in: units.pressure)
        let pressure = Tile(title: String(localized: "Pressure"), icon: "gauge.with.dots.needle.50percent", tint: Palette.textBody,
                            value: pressureValue,
                            note: trend?.clockwise == nil ? NowText.tendency(observation.pressureTendency) : nil,
                            spoken: [String(localized: "Pressure"), pressureValue, NowText.tendency(observation.pressureTendency)]
                                .compactMap { $0 }.joined(separator: ", "),
                            graphic: observation.pressureKPA.map { AnyView(PressureDial(kPa: $0, trend: trend).padding(.top, 10)) })
        let sunTile = SunTile(lines: NowText.sun(sun, timeZone: placeTimeZone), arc: SunArc.progress(sun, now: now))
        let moonTile = MoonTile(moon: MoonPhase(date: now))
        // All six tiles open together behind "More" on the narrow layout (owner, 10 Dec 2026); all six stay visible
        // on the wide layout. Grid, not LazyVGrid, so the tiles in a row share one height. One column at accessibility sizes.
        if dynamicTypeSize.isAccessibilitySize {
            VStack(spacing: 8) {
                rain; wind; sunTile; humidity; pressure; moonTile
            }
        } else {
            // Rows size to their content (tiles in a row share the tallest one's height), so the
            // tiles never stretch to fill a container that offers more height.
            Grid(horizontalSpacing: 8, verticalSpacing: 8) {
                GridRow { rain; wind; sunTile }
            }
            .fixedSize(horizontal: false, vertical: true)
            .environment(\.tileCompact, true)
            Grid(horizontalSpacing: 8, verticalSpacing: 8) {
                GridRow { humidity; pressure; moonTile }
            }
            .fixedSize(horizontal: false, vertical: true)
            .environment(\.tileCompact, true)
        }
    }
}

/// Expand and collapse state for the Now card's detail tiles (owner, 10 Dec 2026).
/// Starts collapsed on a cold start, expands on "More", hides on "Show less", and resets to collapsed
/// whenever the scene returns to `.active` after moving to `.background`.
nonisolated struct NowTilesState: Equatable, Sendable {
    nonisolated enum Tile: Equatable, CaseIterable, Sendable {
        case lastHour, wind, sun, humidity, pressure, moon
    }

    private(set) var expanded = false
    private var leftToBackground = false

    init() {}

    /// Tiles visible on the card: none while collapsed in the narrow layout, all six after "More" or in the wide layout.
    func visibleTiles(wide: Bool) -> [Tile] {
        (wide || expanded) ? Tile.allCases : []
    }

    mutating func toggle() {
        expanded.toggle()
    }

    mutating func handle(_ phase: ScenePhase) {
        switch phase {
        case .background:
            leftToBackground = true
        case .active:
            if leftToBackground {
                expanded = false
                leftToBackground = false
            }
        case .inactive:
            break
        @unknown default:
            break
        }
    }
}

/// Sizes of the wide layout's top card (Mac redesign, 4 Dec 2026), shared by the Now card and the model card.
enum NowHero {
    static let readingWidth: CGFloat = 400
    static let bigSize: CGFloat = 108
}

/// The top card at a place with no station observation (to-do #70, lead audit): the same card, ridges and tiles as
/// the Now card, built only from model data and astronomy, never from a station.
/// - With the file's hour-by-hour data (a beta): "MODEL ESTIMATE", the blended models' temperature, feels like and
///   condition for the current hour, today's high and low, then This hour, Wind and Sun tiles.
/// - Without it (catalogue places with no station publish daily values only): "TOMORROW, MODEL AVERAGE" (or "MODEL AVERAGE" when the first upcoming date is later) with the first upcoming date's
///   high, low, precipitation and chance, then Precipitation, Sun and Moon tiles.
/// Sun and moon are worked out on the phone (`SolarTimes`, `MoonPhase`). Nothing here is observed.
struct ModelNowCard: View {
    let forecast: PlaceForecast
    let now: Date
    /// Show the plain-language summary under the reading (to-do #91).
    var summary: PlaceForecast? = nil

    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.scenePhase) private var scenePhase
    @ForecastColumns private var wide
    /// Tiles behind "More" in the narrow layout, as on the Now card (owner, 10 Dec 2026).
    @State private var tilesState = NowTilesState()
    @State private var showsInfo = false

    private var place: PlaceForecast.Place { forecast.place }
    /// The wide layout's card: the reading on the left, the tiles beside it (Mac redesign, 4 Dec 2026).
    private var hero: Bool { wide && !dynamicTypeSize.isAccessibilitySize }

    var body: some View {
        let current = ModelNowText.current(forecast.hourlyStrip, now: now)
        // When tomorrow is unavailable, the model summary can still show the next dated outlook.
        let day = current == nil ? forecast.upcomingDays(at: now).first { $0.day != 0 || $0.hasDailyValues } : nil
        VStack(alignment: .leading, spacing: 14) {
            // Owner, 10 Dec 2026: the same top as the station card (Kitimat): no heading over the reading, the Beta
            // pill and the i at the top right. The i says plainly that this is the models' value, not a reading.
            if current == nil {
                header(estimate: false, day: day)
            } else if hero {
                HStack { Spacer(minLength: 0); estimateControls }.padding(.horizontal, 4)
            }
            if let current {
                if hero {
                    HStack(alignment: .top, spacing: 18) {
                        VStack(spacing: 14) { estimate(current); modelSummary(centered: true) }.frame(width: NowHero.readingWidth)
                        tiles(current: current)
                    }
                } else {
                    estimate(current)
                    modelSummary
                    collapsible { tiles(current: current) }
                }
            } else if let day {
                if hero {
                    HStack(alignment: .top, spacing: 18) {
                        outlook(day).frame(width: NowHero.readingWidth, alignment: .leading)
                        tiles(day: day)
                    }
                } else {
                    outlook(day)
                    collapsible { tiles(day: day) }
                }
            }
        }
        .padding(EdgeInsets(top: 18, leading: 16, bottom: 16, trailing: 16))
        .frame(maxWidth: .infinity, alignment: .leading)
        .foregroundStyle(.white)
        .background {
            CardFillShape(cornerRadius: 28)
                .overlay(alignment: .topLeading) {
                    if !dynamicTypeSize.isAccessibilitySize {
                        Ridges().allowsHitTesting(false).accessibilityHidden(true)
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 28, style: .continuous))
        }
        .overlay(RoundedRectangle(cornerRadius: 28, style: .continuous).strokeBorder(Color.white.opacity(0.12)))
        .shadow(color: Color(Palette.ink).opacity(0.22), radius: 12, y: 10)
        .onChange(of: scenePhase) { _, phase in
            tilesState.handle(phase)
        }
    }

    /// The tiles, shown only after "More" (narrow layout); collapsed again whenever the app comes back.
    private func collapsible<Tiles: View>(@ViewBuilder _ tiles: () -> Tiles) -> some View {
        VStack(spacing: 8) {
            if tilesState.expanded { tiles() }
            Button {
                withAnimation(.snappy) { tilesState.toggle() }
            } label: {
                HStack(spacing: 6) {
                    Text(tilesState.expanded ? "Show less" : "More")
                    Image(systemName: "chevron.down")
                        .font(.system(size: 12, weight: .bold))
                        .rotationEffect(.degrees(tilesState.expanded ? 180 : 0))
                        .accessibilityHidden(true)
                }
                .font(.inter(14, .bold, relativeTo: .subheadline))
                .foregroundStyle(Color(Palette.link))
                .frame(maxWidth: .infinity, minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint(Text(tilesState.expanded ? "Hides the detail tiles" : "Shows the detail tiles"))
        }
    }

    private var modelSummary: some View { modelSummary(centered: false) }

    @ViewBuilder private func modelSummary(centered: Bool) -> some View {
        if let summary { DaySummaryLine(forecast: summary, now: now) }
    }

    private func header(estimate: Bool, day: PlaceForecast.Day?) -> some View {
        HStack(spacing: 8) {
            Text(verbatim: estimate ? ModelNowText.estimateTitle
                 : ModelNowText.outlookTitle(day, now: now, timeZone: place.timeZone))
                .font(.inter(12.5, .extraBold, relativeTo: .caption))
                .tracking(0.9)
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
            // The hour-by-hour blend is a beta (28 Nov 2026); the daily model average is the forecast itself.
            if estimate || (day?.day == 0 && day?.hasDailyValues == true && forecast.today?.verified != true) { BetaPill() }
        }
        .frame(minHeight: 20)
        .padding(.horizontal, 4)
    }

    private func bigNumber(_ celsius: Double?, spoken: String) -> some View {
        HStack(alignment: .top, spacing: 2) {
            Text(verbatim: NowText.bigTemperature(celsius, unit: units.temperature))
                .font(.inter(hero ? NowHero.bigSize : 84, .bold, relativeTo: .largeTitle))
                .tracking(hero ? -4.4 : -3.4)
                .lineLimit(1)
                .minimumScaleFactor(0.5)
            Text(verbatim: units.temperature == .celsius ? "°C" : "°F")
                .font(.inter(hero ? 34 : 28, .semibold, relativeTo: .title))
                .padding(.top, hero ? 12 : 8)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }

    private func line(_ text: String) -> some View {
        Text(verbatim: text)
            .font(.inter(15, .semibold, relativeTo: .subheadline))
            .foregroundStyle(Color(Palette.textBody))
            .fixedSize(horizontal: false, vertical: true)
    }

    private func arrows(high: Double?, low: Double?, spoken: String) -> some View {
        // "High 5°" over "Low 2°", as on the station card (owner, 10 Dec 2026).
        VStack(alignment: .leading, spacing: 6) {
            arrowValue("arrow.up", Palette.warm,
                       String(localized: "High \(ValueText.shortTemperature(high, in: units.temperature))", comment: "Now card: today's high"))
            arrowValue("arrow.down", Palette.link,
                       String(localized: "Low \(ValueText.shortTemperature(low, in: units.temperature))", comment: "Now card: today's low"))
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }

    private func arrowValue(_ symbol: String, _ tint: RGB, _ text: String) -> some View {
        HStack(spacing: 4) {
            Image(systemName: symbol).font(.system(size: 12, weight: .heavy)).foregroundStyle(Color(tint))
            Text(verbatim: text)
        }
        .font(.inter(14, .bold, relativeTo: .subheadline))
    }

    /// The current hour from the blended models.
    private func estimate(_ hour: ForecastHour) -> some View {
        let night = Daylight.isNight(now, place: place)
        return HStack(alignment: .top, spacing: 8) {
            VStack(alignment: .leading, spacing: 6) {
                if dynamicTypeSize.isAccessibilitySize { estimateControls }
                bigNumber(hour.temp, spoken: ModelNowText.spokenEstimate(hour.temp, unit: units.temperature))
                if let feels = hour.feelsLike {
                    line(String(localized: "Feels like \(ValueText.shortTemperature(feels, in: units.temperature))"))
                }
                if let condition = hour.condition, dynamicTypeSize.isAccessibilitySize {
                    HStack(spacing: 8) {
                        ConditionIcon(condition: condition, night: night, cloudPct: hour.cloudPct, rate: HourlyText.rate(hour))
                        Text(verbatim: ConditionText.now(condition, night: night))
                            .font(.inter(19, .extraBold, relativeTo: .title3))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .accessibilityElement(children: .combine)
                }
                if let today = forecast.localToday(at: now), today.high != nil || today.low != nil {
                    arrows(high: today.high, low: today.low,
                           spoken: ModelNowText.spokenToday(high: today.high, low: today.low, unit: units.temperature))
                }
            }
            .padding(.horizontal, 4)
            Spacer(minLength: 0)
            if !dynamicTypeSize.isAccessibilitySize {
                VStack(alignment: .trailing, spacing: 6) {
                    if !hero { estimateControls }
                    if let condition = hour.condition {
                        // The condition word under its icon (owner, 5 Dec 2026, to-do #87).
                        VStack(spacing: 6) {
                            ConditionIcon(condition: condition, night: night, size: 72, cloudPct: hour.cloudPct, rate: HourlyText.rate(hour))
                            Text(verbatim: ConditionText.now(condition, night: night))
                                .font(.inter(19, .extraBold, relativeTo: .title3))
                                .multilineTextAlignment(.center)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        .padding(.top, hero ? 6 : 2)
                    }
                }
            }
        }
    }

    /// The Beta pill and the i, top right, as on the station card. The i opens what this card is.
    private var estimateControls: some View {
        HStack(spacing: 8) {
            BetaPill().zIndex(1)
            Button { showsInfo = true } label: {
                Image(systemName: "info.circle")
                    .font(.system(size: 15, weight: .semibold))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(Text(verbatim: ModelNowText.infoTitle))
            .popover(isPresented: $showsInfo) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(verbatim: ModelNowText.infoTitle)
                        .font(.inter(17, .extraBold, relativeTo: .headline))
                        .accessibilityAddTraits(.isHeader)
                    ForEach(ModelNowText.infoLines, id: \.self) { line in
                        Text(verbatim: line)
                            .font(.inter(15, .regular, relativeTo: .body))
                            .foregroundStyle(Color(Palette.textBody))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
                .foregroundStyle(.white)
                .padding(16)
                .frame(idealWidth: 300, maxWidth: 340, alignment: .leading)
                .presentationBackground(Color(Palette.card))
                .presentationCompactAdaptation(.popover)
            }
            .padding(.horizontal, dynamicTypeSize.isAccessibilitySize ? 0 : -12)
            .padding(.vertical, dynamicTypeSize.isAccessibilitySize ? 0 : -12)
        }
        .frame(minHeight: dynamicTypeSize.isAccessibilitySize ? 44 : 20)
    }

    /// The next dated outlook when there is no hour-by-hour data.
    private func outlook(_ day: PlaceForecast.Day) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(verbatim: ModelNowText.highOf(day))
                .font(.inter(19, .extraBold, relativeTo: .title3))
            bigNumber(day.high, spoken: ModelNowText.spokenOutlook(day, unit: units.temperature))
            arrows(high: day.high, low: day.low,
                   spoken: ModelNowText.spokenToday(high: day.high, low: day.low, unit: units.temperature))
        }
        .padding(.horizontal, 4)
    }

    private var sunTile: SunTile {
        let sun = SolarTimes(date: now, latitude: place.lat, longitude: place.lon, timeZone: place.timeZone)
        return SunTile(lines: NowText.sun(sun, timeZone: place.timeZone), arc: SunArc.progress(sun, now: now))
    }

    private func tiles(current hour: ForecastHour) -> some View {
        row(Tile(title: ModelNowText.thisHour, icon: "cloud.rain", tint: Palette.rain,
                 value: ValueText.precipitation(hour.precipMM, in: units.rain),
                 note: hour.precipChance.map { ModelNowText.chance($0) }),
            Tile(title: String(localized: "Wind"), icon: "wind", tint: Palette.windTint,
                 value: ValueText.wind(hour.windKMH, in: units.wind), note: nil),
            sunTile)
    }

    private func tiles(day: PlaceForecast.Day) -> some View {
        row(Tile(title: String(localized: "Precipitation"), icon: "cloud.rain", tint: Palette.rain,
                 value: ValueText.precipitation(day.precipMM, in: units.rain),
                 note: day.precipChance.map { ModelNowText.chance($0) }),
            sunTile,
            MoonTile(moon: MoonPhase(date: now)))
    }

    @ViewBuilder
    private func row(_ a: some View, _ b: some View, _ c: some View) -> some View {
        if dynamicTypeSize.isAccessibilitySize {
            VStack(spacing: 8) { a; b; c }
        } else {
            Grid(horizontalSpacing: 8, verticalSpacing: 8) {
                GridRow { a; b; c }
            }
            .fixedSize(horizontal: false, vertical: true)
            .environment(\.tileCompact, true)
        }
    }
}

/// Words for the model top card.
nonisolated enum ModelNowText {
    /// The i on the model top card (owner, 10 Dec 2026: no heading, explain behind an i).
    static let infoTitle = String(localized: "Model estimate", comment: "Model top card: title of its i popover")
    static let infoLines = [
        String(localized: "No station reading is shown here right now. The temperature, feels like and sky are the forecast models' values for this hour, not a measurement.",
               comment: "Model top card i popover, line 1"),
        String(localized: "High and low are today's forecast.", comment: "Model top card i popover, line 2"),
    ]
    static let estimateTitle = String(localized: "MODEL ESTIMATE", comment: "Top card heading at a place with no station, in capitals: the models' value for this hour")
    static let tomorrowTitle = String(localized: "TOMORROW, MODEL AVERAGE", comment: "Top card heading at a place with no station and no hourly data, in capitals")
    static let averageTitle = String(localized: "MODEL AVERAGE", comment: "Top card heading at a place with no station and no hourly data, when day 1 is not tomorrow, in capitals")

    /// "TOMORROW" only when day 1 really is tomorrow at the place. Files written late in the evening can start a
    /// day later, and the day's name ("Saturday's high") already says which day it is.
    static func outlookTitle(_ day: PlaceForecast.Day?, now: Date, timeZone: TimeZone) -> String {
        guard let day else { return averageTitle }
        return day.date == .tomorrow(at: now, in: timeZone) ? tomorrowTitle : averageTitle
    }
    static let thisHour = String(localized: "This hour", comment: "Model top card tile: precipitation forecast for the current hour")

    /// The hour that covers `now`, or nil.
    static func current(_ strip: [ForecastHour], now: Date) -> ForecastHour? {
        strip.first { $0.time <= now && now < $0.time.addingTimeInterval(Double($0.hours) * 3600) && $0.temp != nil }
    }

    /// "Friday's high", over the big number, so it never reads as the temperature now.
    static func highOf(_ day: PlaceForecast.Day) -> String {
        String(localized: "\(ValueText.fullWeekday(day.date))'s high", comment: "Model top card with no hourly data, over the big number. Value: a weekday name")
    }

    static func chance(_ percent: Int) -> String {
        String(localized: "\(percent)% chance", comment: "Model top card tile note: chance of precipitation")
    }

    static func spokenEstimate(_ celsius: Double?, unit: TemperatureUnit) -> String {
        String(localized: "Model estimate: \(NowText.spokenTemperature(celsius, unit: unit))",
               comment: "VoiceOver, model top card: the models' temperature for this hour (not measured)")
    }

    static func spokenOutlook(_ day: PlaceForecast.Day, unit: TemperatureUnit) -> String {
        String(localized: "\(ValueText.spokenDate(day.date)), model average: high \(ValueText.shortTemperature(day.high, in: unit))",
               comment: "VoiceOver, model top card with no hourly data: tomorrow's date and high")
    }

    static func spokenToday(high: Double?, low: Double?, unit: TemperatureUnit) -> String {
        String(localized: "High \(ValueText.shortTemperature(high, in: unit)), low \(ValueText.shortTemperature(low, in: unit))",
               comment: "VoiceOver, model top card: high and low")
    }
}

extension EnvironmentValues {
    /// Three tiles in a row: smaller value, chip and padding.
    @Entry var tileCompact = false
}

/// One canvas tile: icon chip and title, big value, small note.
private struct Tile: View {
    let title: String
    let icon: String
    let tint: RGB
    let value: String
    let note: String?
    var arrowDegrees: Double? = nil
    var spoken: String? = nil
    /// A small picture under the title (owner, 28 Nov 2026): compass, dial or bar.
    var graphic: AnyView? = nil

    @Environment(\.tileCompact) private var compact

    var body: some View {
        VStack(spacing: 5) {
            TileTitle(title: title, icon: icon, tint: tint)
            // The picture, value and note centred in the room under the title (owner, 5 Dec 2026, to-do #87).
            Spacer(minLength: 0)
            VStack(spacing: 5) {
            if let graphic { graphic.padding(.vertical, 2) }
            Text(verbatim: value)
                .font(.inter(compact ? 20 : 24, .extraBold, relativeTo: .title2))
                .tracking(-0.24)
                .lineLimit(1)
                .minimumScaleFactor(0.6)
            HStack(spacing: 4) {
                if let arrowDegrees {
                    Image(systemName: "location.north.fill")
                        .font(.system(size: 11))
                        .foregroundStyle(Color(Palette.windTint))
                        .rotationEffect(.degrees(arrowDegrees))
                }
                Text(verbatim: note ?? " ")
                    .font(.inter(compact ? 11.5 : 12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
                    .multilineTextAlignment(.center)
                    .fixedSize(horizontal: false, vertical: true)
            }
            }
            .frame(maxWidth: .infinity)
            Spacer(minLength: 0)
        }
        .padding(compact ? EdgeInsets(top: 10, leading: 10, bottom: 10, trailing: 8)
                         : EdgeInsets(top: 11, leading: 12, bottom: 11, trailing: 12))
        .frame(maxWidth: .infinity, minHeight: compact ? 0 : 88, maxHeight: .infinity, alignment: .top)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(CardFill.tileColor))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken ?? [title, value, note].compactMap { $0 }.joined(separator: ", ")))
    }
}

private struct TileTitle: View {
    let title: String
    let icon: String
    let tint: RGB

    @Environment(\.tileCompact) private var compact

    var body: some View {
        HStack(spacing: compact ? 6 : 8) {
            Image(systemName: icon)
                .font(.system(size: compact ? 11 : 13, weight: .semibold))
                .foregroundStyle(Color(tint))
                .frame(width: compact ? 22 : 28, height: compact ? 22 : 28)
                .background(Circle().fill(Color(tint).opacity(0.18)))
            Text(verbatim: title)
                .font(.inter(compact ? 11.5 : 12.5, .bold, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .lineLimit(1)
                .minimumScaleFactor(0.8)
        }
    }
}

/// The Moon's phase and how much of it is lit, worked out on the phone (`MoonPhase`).
private struct MoonTile: View {
    let moon: MoonPhase

    @Environment(\.tileCompact) private var compact

    var body: some View {
        VStack(spacing: 5) {
            TileTitle(title: String(localized: "Moon", comment: "Now card tile title: moon phase"),
                      icon: "moon.fill", tint: ConditionIcon.moon)
            Spacer(minLength: 0)
            VStack(spacing: 5) {
            HStack(spacing: 6) {
                Image(systemName: moon.symbol)
                    .font(.system(size: compact ? 30 : 38))
                    .foregroundStyle(Color(ConditionIcon.moon))
                Text(verbatim: moon.name)
                    .font(.inter(compact ? 13 : 15, .extraBold, relativeTo: .subheadline))
                    .lineLimit(2)
                    .minimumScaleFactor(0.8)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Text(verbatim: moon.litText)
                .font(.inter(compact ? 11.5 : 12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
            }
            .frame(maxWidth: .infinity)
            Spacer(minLength: 0)
        }
        .padding(compact ? EdgeInsets(top: 10, leading: 10, bottom: 10, trailing: 8)
                         : EdgeInsets(top: 11, leading: 12, bottom: 11, trailing: 12))
        .frame(maxWidth: .infinity, minHeight: compact ? 0 : 88, maxHeight: .infinity, alignment: .top)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(CardFill.tileColor))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: String(localized: "Moon: \(moon.name), \(moon.litText).",
                                                 comment: "VoiceOver, moon tile")))
    }
}

/// Sunrise and sunset at the place, on the phone's clock (canvas tile).
private struct SunTile: View {
    let lines: [NowText.SunLine]
    /// Where the sun is between sunrise and sunset (0 to 1), and whether it is up; nil in polar day or night.
    var arc: (progress: Double, up: Bool)? = nil

    @Environment(\.tileCompact) private var compact

    var body: some View {
        VStack(spacing: 5) {
            // "Sun" when three share a row; "Sunrise/Sunset" does not fit there.
            TileTitle(title: compact ? String(localized: "Sun", comment: "Now card tile title, narrow tile: sunrise and sunset")
                                     : String(localized: "Sunrise/Sunset", comment: "Now card tile title, as on the canvas"),
                      icon: "sun.max.fill", tint: Palette.tierMedium)
            Spacer(minLength: 0)
            VStack(alignment: .center, spacing: 5) {
            if let arc { SunArc(progress: arc.progress, up: arc.up).frame(height: compact ? 30 : 38).padding(.vertical, 2) }
            ForEach(lines, id: \.text) { line in
                HStack(spacing: compact ? 4 : 7) {
                    if let symbol = line.symbol {
                        Image(systemName: symbol)
                            .font(.system(size: compact ? 12 : 15))
                            .symbolRenderingMode(.multicolor)
                            .foregroundStyle(Color(Palette.tierMedium))
                    }
                    Text(verbatim: line.text)
                        .font(.inter(compact ? 14 : 17, .extraBold, relativeTo: .headline))
                        .lineLimit(1)
                        .minimumScaleFactor(0.7)
                }
            }
            }
            .frame(maxWidth: .infinity)
            Spacer(minLength: 0)
        }
        .padding(compact ? EdgeInsets(top: 10, leading: 10, bottom: 10, trailing: 8)
                         : EdgeInsets(top: 11, leading: 12, bottom: 11, trailing: 12))
        .frame(maxWidth: .infinity, minHeight: compact ? 0 : 88, maxHeight: .infinity, alignment: .top)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(CardFill.tileColor))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: lines.map(\.spoken).joined(separator: ", ")))
    }
}

/// The canvas's two ridges inside the top card (`Main.dc.html`: an SVG 390 x 90 at left −16, top 150).
private struct Ridges: View {
    var body: some View {
        GeometryReader { proxy in
            let width = proxy.size.width + 32
            Canvas { context, _ in
                let scale = width / 390
                func path(_ points: [(Double, Double)]) -> Path {
                    var p = Path()
                    p.addLines(points.map { CGPoint(x: $0.0 * scale - 16, y: 150 + $0.1) })
                    p.closeSubpath()
                    return p
                }
                context.fill(path([(0, 90), (0, 52), (38, 26), (68, 44), (114, 6), (154, 36), (180, 22), (232, 56),
                                   (266, 34), (314, 64), (350, 44), (390, 70), (390, 90)]), with: .color(Color(RGB(0x1F4479))))
                context.fill(path([(0, 90), (0, 70), (52, 48), (88, 62), (146, 32), (190, 58), (230, 46), (280, 68),
                                   (326, 50), (390, 72), (390, 90)]), with: .color(Color(RGB(0x244D86))))
            }
        }
    }
}

// MARK: - Text

/// Every Now card string, built here so the tests can read them.
nonisolated enum NowText {
    /// Values over 3 h old are drawn at this opacity. Kept high enough that secondary text still has
    /// 4.5:1 on the card and the tiles (tested).
    static let dimOpacity = 0.72

    static let infoTitle = String(localized: "About this observation", comment: "Title of the Now card info popup")

    /// The info popup: where and when the values were measured, the nearby-station blend when there is one,
    /// and what the high and low are made of.
    static func infoLines(_ observation: StationObservation, now: Date, age: ObservationAge, hasTodayForecast: Bool,
                          timeZone: TimeZone, locale: Locale = .autoupdatingCurrent,
                          includeDistance: Bool = false) -> [String] {
        var lines = label(observation, age: age)
        if includeDistance, let km = observation.station?.distanceKM, km > NearestStation.maxKM {
            lines.append(farStationLine(distanceKM: km))
        }
        lines += blendLine(observation, now: now, age: age)
        // The station's day starts at 06 UTC (`soFarSince`), so say the time, not "midnight".
        let since = observation.soFarSince.map { sinceTime($0, now: now, timeZone: timeZone, locale: locale) }
        if hasTodayForecast {
            lines.append(since.map {
                String(localized: "Today's high and low mix what the station has measured since \($0) with the forecast for the rest of the day.",
                       comment: "Now card info popup: today's high and low, a beta. Value: start of the station's day")
            } ?? String(localized: "Today's high and low mix what the station has measured so far with the forecast for the rest of the day.",
                        comment: "Now card info popup: today's high and low, a beta"))
        } else if let since, observation.highSoFar != nil || observation.lowSoFar != nil {
            lines.append(String(localized: "The high and low are what the station has measured since \(since).",
                                comment: "Now card info popup: observed high and low so far. Value: start of the station's day"))
        }
        return lines
    }

    /// "Observed at Kitimat Forest Ave, 40 min ago"; over 3 h old a second line, "Last observation 5 h ago".
    static func label(_ observation: StationObservation, age: ObservationAge) -> [String] {
        let name = observation.station?.name ?? String(localized: "the station", comment: "Now card: station with no name in the file")
        switch age.state {
        case .fresh:
            if age.minutes < 1 {
                return [String(localized: "Observed at \(name), just now", comment: "Now card label. Value: station name")]
            }
            if age.minutes < 60 {
                return [String(localized: "Observed at \(name), \(age.minutes)\u{00A0}min ago",
                               comment: "Now card label. Values: station name, minutes since the observation")]
            }
            return [String(localized: "Observed at \(name), \(age.hours)\u{00A0}h ago",
                           comment: "Now card label. Values: station name, whole hours since the observation (1 or 2)")]
        case .dimmed, .hidden:
            return [String(localized: "Observed at \(name)", comment: "Now card label for an old observation. Value: station name"),
                    String(localized: "Last observation \(age.hours)\u{00A0}h ago",
                           comment: "Now card, observation over 3 hours old. Value: whole hours")]
        }
    }

    /// Distance formatting for station lines: 1 decimal under 10 km, whole numbers at 10 km and above.
    static func formatDistance(_ km: Double) -> (km: String, miles: String) {
        let miles = km * 0.621371
        let locale = Locale(identifier: "en_US_POSIX")
        if km < NearestStation.maxKM {
            return (
                String(format: "%.1f", locale: locale, km),
                String(format: "%.1f", locale: locale, miles)
            )
        }
        return (
            String(Int(km.rounded())),
            String(Int(miles.rounded()))
        )
    }

    /// Plain over-10-km line for a searched place whose nearest station is more than 10 km away.
    static func farStationLine(distanceKM: Double) -> String {
        let (kmText, miText) = formatDistance(distanceKM)
        return String(localized: "Nearest station, \(kmText) km (\(miText) mi) away",
                      comment: "Now card for a searched place whose nearest station is over 10 km away. Values: distance in km and miles")
    }

    /// Station name and distance lines shown on the Now card for searched places (owner rule, 11 Dec 2026).
    /// Within 10 km: one line with station name and distance (km and mi).
    /// Over 10 km: station name line plus the plain "Nearest station, X km (Y mi) away" line.
    static func pointStationLines(_ observation: StationObservation) -> [String] {
        guard let station = observation.station else { return [] }
        let name = station.name ?? String(localized: "the station", comment: "Now card: station with no name in the file")
        guard let km = station.distanceKM else {
            return [String(localized: "Observed at \(name)", comment: "Now card label for an old observation. Value: station name")]
        }
        if km > NearestStation.maxKM {
            return [
                String(localized: "Observed at \(name)", comment: "Now card label for an old observation. Value: station name"),
                farStationLine(distanceKM: km),
            ]
        }
        let (kmText, miText) = formatDistance(km)
        return [
            String(localized: "Observed at \(name), \(kmText) km (\(miText) mi) away",
                   comment: "Now card for a searched place with a station within 10 km. Values: station name, distance in km and miles"),
        ]
    }

    /// "Temperature from 7 nearby stations, 2 to 72 min old": the blend's station count and the ages of its newest and
    /// oldest readings. Empty when the values are the station's own, or hidden.
    static func blendLine(_ observation: StationObservation, now: Date, age: ObservationAge) -> [String] {
        guard age.state != .hidden, observation.isBlended, let blend = observation.blend,
              let count = blend.stationCount else { return [] }
        let newest = ObservationAge(observedAt: blend.newestAt ?? observation.observedAt, now: now).minutes
        let oldest = ObservationAge(observedAt: blend.oldestAt ?? observation.observedAt, now: now).minutes
        let ages: String
        if oldest < 1 {
            ages = String(localized: "just now", comment: "Now card, ages of the blended readings: all under a minute")
        } else if newest == oldest {
            ages = String(localized: "\(oldest)\u{00A0}min old", comment: "Now card, ages of the blended readings: all the same. Value: minutes")
        } else if oldest < 120 {
            ages = String(localized: "\(newest) to \(oldest)\u{00A0}min old",
                          comment: "Now card, ages of the blended readings. Values: newest and oldest, minutes")
        } else {
            ages = String(localized: "\(newest)\u{00A0}min to \(oldest / 60)\u{00A0}h old",
                          comment: "Now card, ages of the blended readings. Values: newest in minutes, oldest in whole hours")
        }
        if count == 1 {
            return [String(localized: "Temperature from 1 nearby station, \(ages)",
                           comment: "Now card: temperature blended from one station. Value: ages, e.g. 2 min old")]
        }
        return [String(localized: "Temperature from \(count) nearby stations, \(ages)",
                       comment: "Now card: temperature, dew point and humidity blended from nearby stations. Values: count, ages, e.g. 2 to 72 min old")]
    }

    /// "Newer: temperature and humidity, 2 min ago": the values from a minute record newer than the oldest
    /// value on the card. Empty when every value is as old as the label says, or the values are hidden.
    static func newerLine(_ observation: StationObservation, now: Date, age: ObservationAge) -> [String] {
        guard age.state != .hidden, let newer = observation.newerValues else { return [] }
        let newerAge = ObservationAge(observedAt: newer.at, now: now)
        guard newerAge.minutes != age.minutes else { return [] }
        let fields = newer.values.map(name).formatted(.list(type: .and))
        if newerAge.minutes < 1 {
            return [String(localized: "Newer: \(fields), just now", comment: "Now card, values from a newer record. Value: list of values, e.g. temperature and humidity")]
        }
        if newerAge.minutes < 60 {
            return [String(localized: "Newer: \(fields), \(newerAge.minutes)\u{00A0}min ago",
                           comment: "Now card, values from a newer record. Values: list of values, minutes since that record")]
        }
        return [String(localized: "Newer: \(fields), \(newerAge.hours)\u{00A0}h ago",
                       comment: "Now card, values from a newer record. Values: list of values, whole hours since that record")]
    }

    static func name(_ value: StationObservation.CurrentValue) -> String {
        switch value {
        case .temp: String(localized: "temperature", comment: "Now card, in the list of newer values")
        case .dewPoint: String(localized: "dew point", comment: "Now card, in the list of newer values")
        case .humidity: String(localized: "humidity", comment: "Now card, in the list of newer values")
        case .wind: String(localized: "wind", comment: "Now card, in the list of newer values")
        case .gust: String(localized: "gusts", comment: "Now card, in the list of newer values")
        }
    }

    /// "4" or "−2": whole degrees, as the canvas draws the big number. The unit is drawn beside it.
    static func bigTemperature(_ celsius: Double?, unit: TemperatureUnit) -> String {
        let short = ValueText.shortTemperature(celsius, in: unit)
        return short.hasSuffix("°") ? String(short.dropLast()) : short
    }

    static func spokenTemperature(_ celsius: Double?, unit: TemperatureUnit) -> String {
        guard celsius != nil else { return String(localized: "Temperature not available") }
        return String(localized: "Temperature \(ValueText.shortTemperature(celsius, in: unit))\(unit == .celsius ? "C" : "F")",
                      comment: "VoiceOver: observed temperature, e.g. Temperature 4°C")
    }

    struct SoFar: Equatable {
        let high: String
        let low: String
        let since: String
        let spoken: String
    }

    /// "High 4°", "Low 2°", "So far since 11 PM last night". Nil before the first hour of the climate day is in.
    static func soFar(_ observation: StationObservation, unit: TemperatureUnit, now: Date = .now,
                      timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> SoFar? {
        guard observation.highSoFar != nil || observation.lowSoFar != nil, let since = observation.soFarSince else { return nil }
        let high = String(localized: "High \(ValueText.shortTemperature(observation.highSoFar, in: unit))", comment: "Now card: observed high so far")
        let low = String(localized: "Low \(ValueText.shortTemperature(observation.lowSoFar, in: unit))", comment: "Now card: observed low so far")
        let time = sinceTime(since, now: now, timeZone: timeZone, locale: locale)
        let sinceText = String(localized: "So far since \(time)", comment: "Now card: start of the climate day on the phone's clock")
        return SoFar(high: high, low: low, since: sinceText,
                     spoken: String(localized: "Observed so far since \(time): high \(ValueText.shortTemperature(observation.highSoFar, in: unit)), low \(ValueText.shortTemperature(observation.lowSoFar, in: unit))",
                                    comment: "VoiceOver: observed high and low so far"))
    }

    /// Which unverified values on the card carry a Beta pill (to-do #58): a nearby-station blend, the feels-like value
    /// worked out on the phone, and today's high and low mixed with the forecast (unless the file marks them verified).
    struct BetaMarks: Equatable {
        let blend: Bool
        let feelsLike: Bool
        let today: Bool
    }

    static func betaMarks(_ observation: StationObservation, today: TodayForecast?) -> BetaMarks {
        BetaMarks(blend: observation.isBlended,
                  feelsLike: FeelsLike.from(temp: observation.temp, windKMH: observation.windKMH, dewPoint: observation.dewPoint) != nil,
                  today: Self.today(today, unit: .celsius) != nil && today?.verified != true)
    }

    /// Today's high and low (beta): the station so far and the forecast for the rest of the day.
    static func today(_ today: TodayForecast?, unit: TemperatureUnit) -> SoFar? {
        guard let today, today.high != nil || today.low != nil else { return nil }
        let high = String(localized: "High \(ValueText.shortTemperature(today.high, in: unit))", comment: "Now card: today's high")
        let low = String(localized: "Low \(ValueText.shortTemperature(today.low, in: unit))", comment: "Now card: today's low")
        return SoFar(high: high, low: low,
                     since: String(localized: "Today, observed so far and forecast", comment: "Now card: today's high and low, a beta"),
                     spoken: String(localized: "Today: high \(ValueText.shortTemperature(today.high, in: unit)), low \(ValueText.shortTemperature(today.low, in: unit)), observed so far and forecast. Beta.",
                                    comment: "VoiceOver: today's high and low, a beta"))
    }

    /// The start of the station's day as people say it (owner, 29 Nov 2026): "11 PM last night" when it was
    /// yesterday evening, "11 PM" once it is the same day (the hour before midnight), whole hours without ":00"
    /// on a 12-hour clock ("23:00" on a 24-hour one).
    static func sinceTime(_ since: Date, now: Date, timeZone: TimeZone,
                          locale: Locale = .autoupdatingCurrent) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let time: String
        let twelveHour = DateFormatter.dateFormat(fromTemplate: "j", options: 0, locale: locale)?.contains("a") ?? false
        if twelveHour && calendar.component(.minute, from: since) == 0 {
            var style = Date.FormatStyle(locale: locale).hour(.defaultDigits(amPM: .abbreviated))
            style.timeZone = timeZone
            time = since.formatted(style)
        } else {
            time = clock(since, timeZone: timeZone, locale: locale)
        }
        let yesterday = calendar.date(byAdding: .day, value: -1, to: now).map { calendar.isDate(since, inSameDayAs: $0) } ?? false
        if yesterday && calendar.component(.hour, from: since) >= 18 {
            return String(localized: "\(time) last night", comment: "Now card: the station's day began yesterday evening. Value: '11 PM'")
        }
        return time
    }

    /// A clock time on the phone's clock ("11:00 PM" or "23:00", as the phone is set).
    static func clock(_ date: Date, timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> String {
        var style = Date.FormatStyle(date: .omitted, time: .shortened, locale: locale)
        style.timeZone = timeZone
        return date.formatted(style)
    }

    // Feels like

    static func feelsValue(_ feels: FeelsLike?, unit: TemperatureUnit) -> String {
        ValueText.shortTemperature(feels?.value, in: unit)
    }

    static func feelsNote(_ feels: FeelsLike?) -> String? {
        switch feels {
        case .windChill: String(localized: "Wind chill")
        case .humidex: String(localized: "Humidex")
        case .air: String(localized: "Air temperature", comment: "Feels like: no wind chill or humidex, so the air temperature")
        case nil: nil
        }
    }

    /// The line under the big number: "Feels like 4°", or with its source when it is not the air temperature,
    /// "Feels like −6° · wind chill".
    static func feelsLine(_ feels: FeelsLike?, unit: TemperatureUnit) -> String {
        let value = feelsValue(feels, unit: unit)
        switch feels {
        case .windChill:
            return String(localized: "Feels like \(value) · wind chill", comment: "Now card, under the temperature. Value: temperature")
        case .humidex:
            return String(localized: "Feels like \(value) · humidex", comment: "Now card, under the temperature. Value: temperature")
        case .air, nil:
            return String(localized: "Feels like \(value)", comment: "Now card, under the temperature. Value: temperature")
        }
    }

    // Wind

    /// The wind in the chosen unit, whole numbers, or "Calm" when it rounds to 0.
    static func windValue(_ observation: StationObservation, unit: WindUnit) -> String {
        guard let kmh = observation.windKMH else { return ValueText.missing }
        if ValueText.windWhole(kmh, in: unit) == 0 { return String(localized: "Calm", comment: "Now card: wind rounds to 0") }
        return ValueText.wind(kmh, in: unit)
    }

    /// "From NNE · gusts 50" (canvas). Gusts only when they show higher than the wind.
    static func windNote(_ observation: StationObservation, unit: WindUnit) -> String? {
        let calm = observation.windKMH.map { ValueText.windWhole($0, in: unit) == 0 } ?? true
        let from = calm ? nil : observation.windDirDeg.map { String(localized: "From \(ValueText.compass($0))", comment: "Wind direction, e.g. From NNE") }
        let gust = gustWhole(observation, unit: unit).map { String(localized: "gusts \($0)", comment: "Now card: wind gust, number only, as on the canvas") }
        switch (from, gust) {
        case let (from?, gust?): return "\(from) · \(gust)"
        case let (from?, nil): return from
        case let (nil, gust?): return gust.prefix(1).uppercased() + gust.dropFirst()
        case (nil, nil): return nil
        }
    }

    /// The gust in whole units, when it is higher than the wind as shown.
    static func gustWhole(_ observation: StationObservation, unit: WindUnit) -> Int? {
        guard let gust = observation.gustKMH else { return nil }
        let g = ValueText.windWhole(gust, in: unit)
        let w = observation.windKMH.map { ValueText.windWhole($0, in: unit) } ?? 0
        return g > w ? g : nil
    }

    /// Arrow pointing where the wind blows to (the canvas rotates its arrow by direction + 180).
    static func arrowDegrees(_ observation: StationObservation, unit: WindUnit) -> Double? {
        guard let dir = observation.windDirDeg, let kmh = observation.windKMH, ValueText.windWhole(kmh, in: unit) > 0 else { return nil }
        return (dir + 180).truncatingRemainder(dividingBy: 360)
    }

    static func spokenWind(_ observation: StationObservation, unit: WindUnit) -> String {
        var parts = [String(localized: "Wind"), windValue(observation, unit: unit)]
        if let dir = observation.windDirDeg, arrowDegrees(observation, unit: unit) != nil {
            parts.append(String(localized: "from the \(ValueText.spokenCompass(dir))", comment: "VoiceOver: wind direction"))
        }
        if let g = gustWhole(observation, unit: unit) {
            parts.append(String(localized: "gusts \(ValueText.windNumber(g, in: unit))",
                                comment: "VoiceOver: wind gust with unit"))
        }
        return parts.joined(separator: ", ")
    }

    // Humidity, pressure, precipitation

    static func dewNote(_ dewPoint: Double?, unit: TemperatureUnit) -> String? {
        guard dewPoint != nil else { return nil }
        return String(localized: "Dew point \(ValueText.shortTemperature(dewPoint, in: unit))", comment: "Now card, under humidity")
    }

    /// "Rising", "Falling", "Steady"; nothing for a value the app does not know.
    static func tendency(_ value: String?) -> String? {
        switch value {
        case "rising": String(localized: "Rising", comment: "Pressure tendency over 3 hours")
        case "falling": String(localized: "Falling", comment: "Pressure tendency over 3 hours")
        case "steady": String(localized: "Steady", comment: "Pressure tendency over 3 hours")
        default: nil
        }
    }

    /// "8.2 mm since 11 PM last night".
    static func precipSoFarNote(_ observation: StationObservation, unit: RainUnit, now: Date = .now,
                                timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> String? {
        guard let total = observation.precipSoFarMM, let since = observation.soFarSince else { return nil }
        return String(localized: "\(ValueText.precipitation(total, in: unit)) since \(sinceTime(since, now: now, timeZone: timeZone, locale: locale))",
                      comment: "Now card: precipitation so far today. Values: amount, start of the climate day")
    }

    static func spokenPrecip(_ observation: StationObservation, unit: RainUnit, now: Date = .now, timeZone: TimeZone) -> String {
        var text = String(localized: "Precipitation in the last hour: \(ValueText.precipitation(observation.precip1hMM, in: unit))",
                          comment: "VoiceOver: precipitation in the last hour")
        if let note = precipSoFarNote(observation, unit: unit, now: now, timeZone: timeZone) { text += ", " + note }
        return text
    }

    // Sun

    struct SunLine: Equatable {
        let symbol: String?
        let text: String
        let spoken: String
    }

    static func sun(_ solar: SolarTimes, timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> [SunLine] {
        switch solar.kind {
        case let .normal(sunrise, sunset):
            let rise = clock(sunrise, timeZone: timeZone, locale: locale)
            let set = clock(sunset, timeZone: timeZone, locale: locale)
            return [SunLine(symbol: "sunrise.fill", text: rise, spoken: String(localized: "Sunrise \(rise)")),
                    SunLine(symbol: "sunset.fill", text: set, spoken: String(localized: "Sunset \(set)"))]
        case .alwaysUp:
            let text = String(localized: "Sun up all day")
            return [SunLine(symbol: nil, text: text, spoken: text)]
        case .alwaysDown:
            let text = String(localized: "Sun down all day")
            return [SunLine(symbol: nil, text: text, spoken: text)]
        }
    }
}

#if DEBUG
#Preview("Now card") {
    let model = ForecastScreenModel.previewFixture(withNow: true)
    ScrollView {
        if let forecast = model.forecast, let now = forecast.now {
            NowCard(observation: now, place: forecast.place, now: now.observedAt.addingTimeInterval(40 * 60))
                .padding(16)
        }
    }
    .background(SkyView(style: SkyStyle(time: .day, weather: nil)))
}

/// Temperature, dew point and humidity blended from Kitimat Forest Ave and 6 BC air stations: a real file published
/// by the backend at 28 Nov 2026 20:10 UTC (`PreviewContent/preview-blend-kitimat-2026-11-28T2010Z.json`), seen 5 min later.
#Preview("Now card, blended from nearby stations") {
    let url = Bundle.main.url(forResource: "preview-blend-kitimat-2026-11-28T2010Z", withExtension: "json")!
    let forecast = try! ForecastDecoder.decode(Data(contentsOf: url))
    ScrollView {
        if let now = forecast.now {
            NowCard(observation: now, place: forecast.place, now: forecast.issuedAt.addingTimeInterval(5 * 60),
                    today: forecast.today)
                .padding(16)
        }
    }
    .background(SkyView(style: SkyStyle(time: .day, weather: nil)))
}

/// Temperature and humidity from a minute record, the rest from the hourly record before it: the real Kitimat
/// Forest Ave block of 26 Nov 2026 01:07 UTC (docs/JSON_SCHEMA.md), seen at 01:40 UTC.
#Preview("Now card, values from two records") {
    let model = ForecastScreenModel.previewFixture()
    let iso = ISO8601DateFormatter()
    let observation = StationObservation(
        observedAt: iso.date(from: "2026-11-26T01:07:00Z")!,
        station: .init(network: "ECCC", id: "1064324", name: "Kitimat Forest Ave", distanceKM: 2.0),
        temp: 3.7, dewPoint: 3.7, humidity: 100, windKMH: 0.3, windDirDeg: 190, gustKMH: 2.6, pressureKPA: 99.98,
        precip1hMM: 0.0, highSoFar: 4.0, lowSoFar: 1.9, soFarSince: iso.date(from: "2026-11-25T06:00:00Z")!, soFarHours: 18,
        valuesFrom: .init(minuteAt: iso.date(from: "2026-11-26T01:07:00Z")!, hourlyAt: iso.date(from: "2026-11-26T01:00:00Z")!,
                          temp: "minute", dewPoint: "hourly", humidity: "minute", wind: "hourly", gust: "hourly"))
    ScrollView {
        if let forecast = model.forecast {
            NowCard(observation: observation, place: forecast.place, now: iso.date(from: "2026-11-26T01:40:00Z")!)
                .padding(16)
        }
    }
    .background(SkyView(style: SkyStyle(time: .night, weather: nil)))
}
#endif


// MARK: - Tile pictures (owner, 28 Nov 2026)

/// Half a ring, flat side down, drawn inside its own frame (nothing clipped).
private struct HalfArc: Shape {
    var to: Double = 1
    func path(in rect: CGRect) -> Path {
        let r = min(rect.width / 2, rect.height)
        var p = Path()
        p.addArc(center: CGPoint(x: rect.midX, y: rect.maxY), radius: r,
                 startAngle: .degrees(180), endAngle: .degrees(180 + 180 * to), clockwise: false)
        return p
    }
}

/// The sun's path from sunrise to sunset, filled up to where it is now, with the sun on it (grey after sunset).
private struct SunArc: View {
    let progress: Double
    let up: Bool

    static func progress(_ sun: SolarTimes, now: Date) -> (progress: Double, up: Bool)? {
        guard case let .normal(rise, set) = sun.kind else { return nil }
        let p = min(max(now.timeIntervalSince(rise) / set.timeIntervalSince(rise), 0), 1)
        return (p, now >= rise && now < set)
    }

    var body: some View {
        ZStack(alignment: .bottom) {
            HalfArc().stroke(Color.white.opacity(0.35), style: StrokeStyle(lineWidth: 1.5, dash: [3, 4]))
            HalfArc(to: progress).stroke(Color(ConditionIcon.sun).opacity(up ? 0.9 : 0.25), style: StrokeStyle(lineWidth: 2.5, lineCap: .round))
            Rectangle().fill(Color.white.opacity(0.3)).frame(height: 1)
            GeometryReader { g in
                let r = min(g.size.width / 2, g.size.height)
                let a = Double.pi * (1 - progress)
                Circle().fill(up ? Color(ConditionIcon.sun) : Color.white.opacity(0.4))
                    .frame(width: 10, height: 10)
                    .shadow(color: Color(ConditionIcon.sun).opacity(up ? 0.8 : 0), radius: 4)
                    .position(x: g.size.width / 2 + r * cos(a), y: g.size.height - r * sin(a))
            }
        }
        .padding(.horizontal, 6)
        .accessibilityHidden(true)
    }
}

/// A small compass: upright N, E, S, W and an arrow showing where the wind is blowing.
private struct WindCompass: View {
    let degrees: Double?

    var body: some View {
        ZStack {
            Circle().stroke(Color.white.opacity(0.25), lineWidth: 1.5)
            Group {
                Text(verbatim: "N").offset(y: -16)
                Text(verbatim: "E").offset(x: 16)
                Text(verbatim: "S").offset(y: 16)
                Text(verbatim: "W").offset(x: -16)
            }
            .font(.inter(7.5, .bold, relativeTo: .caption2))
            .foregroundStyle(Color(Palette.textSecondary))
            if let degrees {
                Image(systemName: "location.north.fill").font(.system(size: 12))
                    .foregroundStyle(Color(Palette.windTint))
                    .rotationEffect(.degrees(degrees))
            }
        }
        .frame(width: 42, height: 42)
        .accessibilityHidden(true) // the tile's label says the direction
    }
}

/// The 3-hour pressure tendency. Rising moves the needle clockwise (towards high, on the right), falling
/// counter-clockwise; steady has no direction.
enum PressureTrend: Equatable {
    case rising, falling, steady

    init?(_ value: String?) {
        switch value {
        case "rising": self = .rising
        case "falling": self = .falling
        case "steady": self = .steady
        default: return nil
        }
    }

    /// The arrow's direction on the dial: true clockwise, false counter-clockwise, nil no arrow.
    var clockwise: Bool? {
        switch self {
        case .rising: true
        case .falling: false
        case .steady: nil
        }
    }
}

/// A red arrow on a smaller arc inside the dial, pointing the way the pressure is moving.
private struct TrendArrow: Shape {
    let clockwise: Bool

    func path(in rect: CGRect) -> Path {
        let centre = CGPoint(x: rect.midX, y: rect.maxY)
        let r = min(rect.width / 2, rect.height) - 11
        // From 140 to 40 degrees (screen angles, the top of the half circle), drawn in the trend's direction.
        let (start, end) = clockwise ? (220.0, 320.0) : (320.0, 220.0)
        var p = Path()
        p.addArc(center: centre, radius: r, startAngle: .degrees(start), endAngle: .degrees(end), clockwise: !clockwise)
        // Arrowhead at the end, along the arc's tangent.
        let a = end * .pi / 180
        let tip = CGPoint(x: centre.x + r * cos(a), y: centre.y + r * sin(a))
        let along = clockwise ? a + .pi / 2 : a - .pi / 2
        for side in [-1.0, 1.0] {
            let back = along + .pi + side * 0.55
            p.move(to: tip)
            p.addLine(to: CGPoint(x: tip.x + 5 * cos(back), y: tip.y + 5 * sin(back)))
        }
        return p
    }
}

/// A half dial with a needle, low on the left to high on the right (98 to 104 kPa, the usual sea-level range).
private struct PressureDial: View {
    let kPa: Double
    var trend: PressureTrend? = nil

    var body: some View {
        let frac = min(max((kPa - 98) / 6, 0), 1)
        ZStack(alignment: .bottom) {
            HalfArc().stroke(Color.white.opacity(0.18), style: StrokeStyle(lineWidth: 6, lineCap: .round))
            HalfArc(to: frac).stroke(LinearGradient(colors: [Color(Palette.link), Color(Palette.tierHigh)], startPoint: .leading, endPoint: .trailing),
                                     style: StrokeStyle(lineWidth: 6, lineCap: .round))
            GeometryReader { g in
                let r = min(g.size.width / 2, g.size.height) - 8
                let a = Double.pi * (1 - frac)
                Path { p in
                    p.move(to: CGPoint(x: g.size.width / 2, y: g.size.height))
                    p.addLine(to: CGPoint(x: g.size.width / 2 + r * cos(a), y: g.size.height - r * sin(a)))
                }
                .stroke(.white, style: StrokeStyle(lineWidth: 2, lineCap: .round))
                Circle().fill(.white).frame(width: 6, height: 6).position(x: g.size.width / 2, y: g.size.height)
            }
            if let clockwise = trend?.clockwise {
                // A dark halo under the red keeps the arrow at 3:1 on glass over a bright sky.
                TrendArrow(clockwise: clockwise)
                    .stroke(Color(Palette.ink), style: StrokeStyle(lineWidth: 4.5, lineCap: .round, lineJoin: .round))
                TrendArrow(clockwise: clockwise)
                    .stroke(Color(Palette.pressureArrow), style: StrokeStyle(lineWidth: 2.5, lineCap: .round, lineJoin: .round))
            }
        }
        .frame(width: 60, height: 30)
        .padding(.leading, 3)
        .accessibilityHidden(true)
    }
}

/// Relative humidity on a 0 to 100% bar, with a marker at the value. No comfort words: those would need a
/// cited scale.
private struct HumidityBar: View {
    let percent: Double

    var body: some View {
        GeometryReader { g in
            let f = CGFloat(min(max(percent / 100, 0), 1))
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.14))
                Capsule().fill(LinearGradient(colors: [Color(Palette.rain).opacity(0.5), Color(Palette.rain)], startPoint: .leading, endPoint: .trailing))
                    .frame(width: max(g.size.width * f, 6))
                Circle().fill(.white).frame(width: 9, height: 9)
                    .overlay(Circle().stroke(Color(Palette.card), lineWidth: 1.5))
                    .offset(x: max(min(g.size.width * f - 4.5, g.size.width - 9), 0))
            }
        }
        .frame(height: 9)
        .accessibilityHidden(true)
    }
}
