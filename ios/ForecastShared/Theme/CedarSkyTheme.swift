import SwiftUI

#if os(macOS)
import AppKit
#else
import UIKit
#endif

nonisolated struct CedarSkyTheme: Equatable, Sendable {
    let night: Bool
    static let navy = RGB(0x081A3A)
    static let navyDeep = RGB(0x050E24)
    static let blue = RGB(0x3D8BFF)
    static let hairline = Color.white.opacity(0.15)
    static let secondary = Color.white.opacity(0.72)
    static let glass = navy.color.opacity(0.76)
    static let agedReadingOpacity = 0.94
    var surface: RGB { night ? Self.navyDeep : Self.navy }
    var ink: RGB { Palette.white }
    var accent: RGB { Self.blue }

    init(night: Bool) { self.night = night }
    init(place: PlaceForecast.Place?, now: Date) {
        night = place.map { SkyTime.at(now, place: $0).usesNightArt } ?? false
    }

    func ring(_ tier: CertaintyTier?) -> RGB {
        switch tier {
        case .high: RGB(0x2BD3E0)
        case .medium: RGB(0xF5C242)
        case .low: RGB(0xF26B5B)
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
            .environment(\.colorScheme, .dark)
            .environment(\.cedarTheme, theme)
            .environment(\.forecastSky, sky)
    }
}

nonisolated extension SkyTime {
    var usesNightArt: Bool { self == .night || self == .dusk }
}

nonisolated extension SkyStyle {
    var theme: CedarSkyTheme { CedarSkyTheme(night: time.usesNightArt) }

    func painting(wide: Bool) -> String? {
        weather.map { "blue-\(time.usesNightArt ? "night" : "day")-\($0.rawValue)-\(wide ? "wide" : "tall")" }
    }
}

/// Only the app requests this artwork. Widgets keep their existing SkyView.
struct BlueSky: View {
    let style: SkyStyle
    #if os(iOS)
    @Environment(\.horizontalSizeClass) private var horizontal
    private var wide: Bool { horizontal == .regular }
    #else
    private var wide: Bool { true }
    #endif

    private var painting: Image? {
        guard let name = style.painting(wide: wide) else { return nil }
        #if os(macOS)
        return NSImage(named: name).map { Image(nsImage: $0) }
        #else
        return UIImage(named: name).map { Image(uiImage: $0) }
        #endif
    }

    var body: some View {
        let theme = style.theme
        ZStack {
            if let painting {
                theme.surface.color.overlay {
                    GeometryReader { proxy in
                        painting.resizable().scaledToFill()
                            .frame(width: proxy.size.width, height: proxy.size.height, alignment: .top)
                            .clipped()
                    }
                    // The page colour laid over the picture's foot. A mask looks the same but can be worked out again for
                    // every frame of anything moving on the sky.
                    .overlay {
                        LinearGradient(stops: [.init(color: theme.surface.color.opacity(0), location: 0.53),
                                               .init(color: theme.surface.color, location: 1)],
                                       startPoint: .top, endPoint: .bottom)
                    }
                }
            } else {
                LinearGradient(stops: [
                    .init(color: RGB(theme.night ? 0x14295A : 0x3B7BD6).color, location: 0),
                    .init(color: RGB(theme.night ? 0x0A1736 : 0x1C4E9F).color, location: 0.55),
                    .init(color: theme.surface.color, location: 1)
                ], startPoint: .top, endPoint: .bottom)
                if theme.night {
                    SkyLayer(time: .night, weather: .clear, phase: 0, maxScale: 1.6)
                        .padding(.top, wide ? 44 : 92)
                        .mask(LinearGradient(stops: [.init(color: .black, location: 0.55),
                                                     .init(color: .clear, location: 1)],
                                              startPoint: .top, endPoint: .bottom))
                }
            }
        }
        .transaction { $0.animation = nil }
        .accessibilityHidden(true)
        .allowsHitTesting(false)
    }
}

/// Fixed depth for pages without the Weather hero, including short sheets.
struct PageSky: View {
    let style: SkyStyle
    var body: some View {
        style.theme.surface.color.overlay {
            GeometryReader { proxy in
                BlueSky(style: style).frame(height: min(proxy.size.height, 500))
            }
        }
        .ignoresSafeArea()
    }
}

extension View {
    func skyPresentation() -> some View {
        modifier(SkyPresentation())
    }
}

private struct SkyPresentation: ViewModifier {
    @Environment(\.forecastSky) private var sky

    func body(content: Content) -> some View {
        content.presentationBackground { PageSky(style: sky) }
            .foregroundStyle(.white)
            .tint(CedarSkyTheme.blue.color)
            .environment(\.colorScheme, .dark)
    }
}
