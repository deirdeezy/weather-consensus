import SwiftUI

// Condition words and icons (beta, 28 Nov 2026), from the design canvas `Main.dc.html`: sun, moon, sun and
// cloud, moon and cloud, cloud, rain, snow, rain and snow, in the canvas colours (sun #FFC531, moon #FFE08A,
// cloud #E3ECF7, drops #6FB8FF, flakes white). Drawn with SF Symbols in those colours, not the canvas's own
// paths, so they scale with Dynamic Type and stay crisp. No accuracy claim anywhere: conditions are a beta.

nonisolated enum ConditionText {
    /// The word for a day row and the opened day: "Sunny", "Sun and cloud", "Cloudy", "Rain", "Snow", "Rain and snow".
    static func day(_ c: WeatherCondition) -> String {
        switch c {
        case .clear: String(localized: "Sunny", comment: "Day condition: clear sky")
        case .partly: String(localized: "Sun and cloud", comment: "Day condition: partly cloudy")
        case .cloudy: String(localized: "Cloudy", comment: "Condition: cloudy")
        case .rain: String(localized: "Rain", comment: "Condition: rain")
        case .snow: String(localized: "Snow", comment: "Condition: snow")
        case .mixed: String(localized: "Rain and snow", comment: "Condition: rain and snow mixed")
        }
    }

    /// The word for a moment (now, one hour): at night "Clear" and "Partly cloudy" instead of sun words.
    static func moment(_ c: WeatherCondition, night: Bool) -> String {
        switch c {
        case .clear: night ? String(localized: "Clear", comment: "Condition at night: clear sky") : day(.clear)
        case .partly: night ? String(localized: "Partly cloudy", comment: "Condition at night: partly cloudy") : day(.partly)
        default: day(c)
        }
    }

    /// Precipitation falling now, measured: "Raining", "Snowing", "Rain and snow".
    static func now(_ c: WeatherCondition, night: Bool) -> String {
        switch c {
        case .rain: String(localized: "Raining", comment: "Now: rain is falling at the station")
        case .snow: String(localized: "Snowing", comment: "Now: snow is falling at the station")
        default: moment(c, night: night)
        }
    }
}

/// Day or night at the place, from the sun (SolarTimes): night before sunrise and after sunset.
nonisolated enum Daylight {
    static func isNight(_ date: Date, place: PlaceForecast.Place) -> Bool {
        let zone = place.timezone.flatMap(TimeZone.init(identifier:)) ?? .current
        let sun = SolarTimes(date: date, latitude: place.lat, longitude: place.lon, timeZone: zone)
        switch sun.kind {
        case .alwaysUp: return false
        case .alwaysDown: return true
        case let .normal(sunrise, sunset): return date < sunrise || date >= sunset
        }
    }
}

/// How the icon looks (owner, 28 Nov 2026: show how much cloud and how hard it rains). The condition from the
/// file stays the word and the class; the cloud cover and the rain rate only pick a look inside that class, so
/// the icon never disagrees with the word.
/// - Cloud (hours only, `cloud_pct`): clear under 10% sunny, else mostly sunny; partly stays partly; cloudy
///   under 90% mostly cloudy, else overcast. The backend's classes: clear under 30%, partly 30 to 70%,
///   cloudy over 70% (docs/JSON_SCHEMA.md, `now.condition`).
/// - Rain rate, mm in an hour: light 2.5 or less, moderate 2.6 to 7.5, heavy 7.6 or more, as ECCC defines
///   rain intensity by rate of fall (MANOBS 8th ed., amendment 3, section 6.6.2.5.2, checked 28 Nov 2026:
///   https://www.canada.ca/en/environment-climate-change/services/weather-manuals-documentation/manobs-surface-observations.html).
///   Rain with under 70% cloud reads as showers (sun or moon behind).
nonisolated enum SkyLook: Equatable, Sendable {
    case sunny, mostlySunny, partly, mostlyCloudy, overcast
    case lightRain, rain, heavyRain, showers
    case snow, mixed

    static let lightRainMax = 2.5   // mm/h, MANOBS 6.6.2.5.2
    static let heavyRainMin = 7.6   // mm/h, MANOBS 6.6.2.5.2

    /// `rate` is mm in an hour (a block's total divided by its hours); nil when unknown.
    static func from(_ condition: WeatherCondition, cloudPct: Int? = nil, rate: Double? = nil) -> SkyLook {
        switch condition {
        case .clear:
            guard let cloudPct else { return .sunny }
            return cloudPct < 10 ? .sunny : .mostlySunny
        case .partly:
            return .partly
        case .cloudy:
            guard let cloudPct else { return .mostlyCloudy }
            return cloudPct >= 90 ? .overcast : .mostlyCloudy
        case .rain:
            if let cloudPct, cloudPct < 70 { return .showers }
            guard let rate else { return .rain }
            if rate >= heavyRainMin { return .heavyRain }
            if rate <= lightRainMax { return .lightRain }
            return .rain
        case .snow:
            return .snow
        case .mixed:
            return .mixed
        }
    }
}

struct ConditionIcon: View {
    let condition: WeatherCondition?
    var night = false
    var size: CGFloat = 30
    /// Optional detail that picks a finer look (`SkyLook`): cloud cover in percent, rain in mm per hour.
    var cloudPct: Int? = nil
    var rate: Double? = nil

    @ScaledMetric(relativeTo: .body) private var scale: CGFloat = 1

    static let sun = RGB(0xFFC531)
    static let moon = RGB(0xFFE08A)
    static let cloud = RGB(0xE3ECF7)
    static let greyCloud = RGB(0xB9C6D8)
    static let drop = RGB(0x6FB8FF)

    var body: some View {
        Group {
            if let condition {
                symbol(SkyLook.from(condition, cloudPct: cloudPct, rate: rate))
                    .font(.system(size: size * 0.82 * scale))
                    .frame(width: size * scale, height: size * scale)
            } else {
                Color.clear.frame(width: size * scale, height: size * scale)
            }
        }
        .accessibilityHidden(true) // the row or tile names the condition in its own label
    }

    private var light: some View {
        Image(systemName: night ? "moon.fill" : "sun.max.fill")
            .foregroundStyle(Color(night ? Self.moon : Self.sun))
    }

    @ViewBuilder
    private func symbol(_ look: SkyLook) -> some View {
        switch look {
        case .sunny:
            Image(systemName: night ? "moon.stars.fill" : "sun.max.fill")
                .symbolRenderingMode(.palette)
                .foregroundStyle(Color(night ? Self.moon : Self.sun), Color(Self.moon))
        case .mostlySunny:
            // A big sun or moon with a small cloud in front.
            ZStack(alignment: .bottomTrailing) {
                light.scaleEffect(0.92)
                Image(systemName: "cloud.fill").foregroundStyle(Color(Self.cloud))
                    .scaleEffect(0.5, anchor: .bottomTrailing)
            }
        case .partly:
            Image(systemName: night ? "cloud.moon.fill" : "cloud.sun.fill")
                .symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.cloud), Color(night ? Self.moon : Self.sun))
        case .mostlyCloudy:
            // A big cloud with a small sun or moon peeking out behind.
            ZStack(alignment: .topTrailing) {
                light.scaleEffect(0.45, anchor: .topTrailing)
                Image(systemName: "cloud.fill").foregroundStyle(Color(Self.cloud))
                    .scaleEffect(0.95, anchor: .bottomLeading)
            }
        case .overcast:
            Image(systemName: "smoke.fill").foregroundStyle(Color(Self.greyCloud))
        case .lightRain:
            Image(systemName: "cloud.drizzle.fill").symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.cloud), Color(Self.drop))
        case .rain:
            Image(systemName: "cloud.rain.fill").symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.cloud), Color(Self.drop))
        case .heavyRain:
            Image(systemName: "cloud.heavyrain.fill").symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.greyCloud), Color(Self.drop))
        case .showers:
            Image(systemName: night ? "cloud.moon.rain.fill" : "cloud.sun.rain.fill")
                .symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.cloud), Color(night ? Self.moon : Self.sun), Color(Self.drop))
        case .snow:
            Image(systemName: "cloud.snow.fill").symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.cloud), .white)
        case .mixed:
            Image(systemName: "cloud.sleet.fill").symbolRenderingMode(.palette)
                .foregroundStyle(Color(Self.cloud), Color(Self.drop))
        }
    }
}

/// The small "Beta" pill on the beta parts: says they are new, makes no claim about accuracy.
/// Tapping it opens a short explanation (owner, 28 Nov 2026).
struct BetaPill: View {
    @State private var showsInfo = false

    var body: some View {
        Button { showsInfo = true } label: {
            Text("Beta", comment: "Pill on parts of the app that are new and not yet checked")
                .font(.inter(11, .extraBold, relativeTo: .caption2))
                .tracking(0.4)
                .foregroundStyle(Color(Palette.cardInner))
                .padding(.horizontal, 8)
                .padding(.vertical, 3)
                .background(Capsule().fill(Color(Palette.textSecondary)))
                // A comfortable tap target without making the pill bigger.
                .padding(.vertical, 10)
                .contentShape(Rectangle())
                .padding(.vertical, -10)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text("Beta"))
        .accessibilityHint(Text("Explains what Beta means"))
        .popover(isPresented: $showsInfo) {
            VStack(alignment: .leading, spacing: 8) {
                Text(verbatim: BetaText.title)
                    .font(.inter(17, .extraBold, relativeTo: .headline))
                    .accessibilityAddTraits(.isHeader)
                Text(verbatim: BetaText.body)
                    .font(.inter(15, .regular, relativeTo: .body))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
            }
            .foregroundStyle(.white)
            .padding(16)
            .frame(idealWidth: 300, maxWidth: 340, alignment: .leading)
            .presentationBackground(Color(Palette.card))
            .presentationCompactAdaptation(.popover)
        }
    }
}

/// The Beta explanation, kept here so the tests can read it (no accuracy claim, no promise of when it ends).
nonisolated enum BetaText {
    static let title = String(localized: "What Beta means", comment: "Title of the popup from the Beta pill")
    static let body = String(localized: "This part of the app is new. Sky conditions like Cloudy and the hour by hour forecast come from the same forecast sources as the rest of the app, but we have not scored them yet, so they have no Certainty %.",
                             comment: "Popup from the Beta pill")
}
