import SwiftUI

/// A place can be in the dawn or dusk light on either side of the solar boundary.
nonisolated struct CedarSkyTheme: Equatable, Sendable {
    let night: Bool
    static let paper = RGB(0xF6EEDF)
    static let plum = RGB(0x2E1730)
    static let cedar = RGB(0x0F3B2E)
    static let warning = RGB(0xC2410C)
    static let agedReadingOpacity = 0.94
    var surface: RGB { night ? Self.plum : Self.paper }
    var ink: RGB { night ? Self.paper : Self.cedar }
    var accent: RGB { night ? RGB(0xF2B79A) : Self.cedar }

    init(night: Bool) { self.night = night }
    init(place: PlaceForecast.Place?, now: Date) {
        night = place.map { SkyTime.at(now, place: $0) == .night } ?? false
    }

    func text(_ wave: Bool) -> RGB { wave ? Self.paper : ink }
    var waveTint: RGB { night ? Self.plum : RGB(0x12343B) }
    var waveOpacity: Double { night ? 0.35 : 0.30 }

    func ring(_ tier: CertaintyTier?) -> RGB {
        switch tier {
        case .high: RGB(night ? 0x47E596 : 0x008555)
        case .medium: RGB(night ? 0xFFC44A : 0xB46500)
        case .low: RGB(night ? 0xFF646E : 0xCC313F)
        case nil: ink
        }
    }
}

extension EnvironmentValues {
    /// Nil preserves the original colours for widgets and other screens.
    @Entry var cedarTheme: CedarSkyTheme? = nil
    @Entry var forecastSky = SkyStyle.calm
}

struct ForecastTier: ShapeStyle {
    let tier: CertaintyTier?

    func resolve(in environment: EnvironmentValues) -> Color {
        Color(environment.cedarTheme?.ring(tier) ?? Palette.tier(tier))
    }
}

struct ForecastInk: ShapeStyle {
    func resolve(in environment: EnvironmentValues) -> Color {
        Color(environment.cedarTheme?.ink ?? Palette.textBody)
    }
}

extension View {
    func forecastSurface(_ theme: CedarSkyTheme, sky: SkyStyle) -> some View {
        foregroundStyle(theme.ink.color)
            .tint(theme.accent.color)
            .background(theme.surface.color.ignoresSafeArea())
            .environment(\.colorScheme, theme.night ? .dark : .light)
            .environment(\.cedarTheme, theme)
            .environment(\.forecastSky, sky)
    }
}

nonisolated extension SkyStyle {
    var painting: String? { weather.map { "sky-\(time.rawValue)-\($0.rawValue)" } }
}

extension SkyView {
    /// `fadeFrom`: where the painting starts fading into the page colour (0 top, 1 bottom).
    func illustration(_ theme: CedarSkyTheme, wave: Bool, fadeFrom: Double = 0.75,
                      alignment: Alignment? = nil) -> some View {
        theme.surface.color.overlay {
            if let name = style.painting {
                GeometryReader { proxy in
                    let size = proxy.size
                    // Keep the cloudy right side even in a shallow, wide wave band.
                    let width = max(size.height * 1.5, size.width * (wave ? 1.5 : 1))
                    Image(name).resizable()
                        .frame(width: width, height: width / 1.5)
                        .frame(width: size.width, height: size.height,
                               alignment: alignment ?? (wave ? .trailing : .topLeading))
                        .clipped()
                        .overlay(theme.waveTint.color.opacity(wave ? theme.waveOpacity : 0))
                        .mask {
                            LinearGradient(stops: [.init(color: .black, location: fadeFrom),
                                                   .init(color: .clear, location: 1)],
                                           startPoint: .top, endPoint: .bottom)
                        }
                }
            }
        }
        .transaction { $0.animation = nil }
        .accessibilityHidden(true)
        .allowsHitTesting(false)
    }
}

private struct SkyLabels: PreferenceKey {
    static var defaultValue: [Anchor<CGRect>] { [] }
    static func reduce(value: inout [Anchor<CGRect>], nextValue: () -> [Anchor<CGRect>]) {
        value += nextValue()
    }
}

extension View {
    func skyLabel() -> some View {
        anchorPreference(key: SkyLabels.self, value: .bounds) { [$0] }
    }

    /// Draw the union behind all labels so feathered edges never obscure adjacent text.
    func skyTextBackdrop(_ theme: CedarSkyTheme, wave: Bool = false, enabled: Bool = true) -> some View {
        backgroundPreferenceValue(SkyLabels.self) { labels in
            GeometryReader { proxy in
                Path { path in
                    for label in labels where enabled {
                        path.addRoundedRect(in: proxy[label].insetBy(dx: -16, dy: -16),
                                            cornerSize: CGSize(width: 16, height: 16))
                    }
                }
                .fill((wave ? theme.waveTint : theme.surface).color.opacity(wave ? 0.78 : 0.74))
                .blur(radius: 6)
                .allowsHitTesting(false)
            }
        }
    }
}

#if DEBUG
#Preview("Painted skies", arguments: SkyPreviewCase.all) { item in
    let sky = SkyStyle(time: item.time, weather: item.weather)
    let theme = CedarSkyTheme(night: item.time == .night)
    VStack(spacing: 0) {
        SkyView(style: sky).illustration(theme, wave: false).frame(height: 310)
        SkyView(style: sky).illustration(theme, wave: true).frame(height: 190)
    }
    #if os(macOS)
    .frame(width: 1065)
    #else
    .frame(width: 390)
    #endif
}
#endif
