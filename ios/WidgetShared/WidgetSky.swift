import SwiftUI
import WidgetKit

#if os(macOS)
import AppKit
#else
import UIKit
#endif

/// Look H background, painting lookup, fallback gradient and scrim rules for Home Screen and desktop widgets.
nonisolated enum WidgetSkyLook {
    static let cardNavy = CedarSkyTheme.navy
    static let navyDeep = CedarSkyTheme.navyDeep
    static let accent = CedarSkyTheme.blue
    static let dayRainTop = CedarSkyTheme.blue
    static let dayRainBottom = RGB(0x1C4E9F)

    /// Vertical navy scrim stops (top, middle, bottom) so white text stays readable while the painted sky shines through.
    static let dayScrimTop = 0.42
    static let dayScrimMid = 0.54
    static let dayScrimBottom = 0.86
    static let nightScrimTop = 0.20
    static let nightScrimMid = 0.34
    static let nightScrimBottom = 0.80

    /// Extra navy veil in the top-trailing corner where the sun, bright clouds or moon sit behind text.
    static let dayHighlightVeil = 0.38
    static let nightHighlightVeil = 0.38

    /// Lock Screen accessory families stay system-tinted with no painting or gradient.
    static func drawsBackground(for layout: ForecastLayout) -> Bool {
        !layout.accessory
    }

    /// Sky painting asset name for a widget layout, delegating to `CedarSkyTheme`'s `SkyStyle.painting(wide:)`.
    static func paintingName(for style: SkyStyle, layout: ForecastLayout) -> String? {
        guard drawsBackground(for: layout) else { return nil }
        return style.painting(wide: layout.usesWidePainting)
    }

    /// True when the named sky painting exists in the current bundle's asset catalog.
    static func hasBundledPainting(named name: String) -> Bool {
        #if os(macOS)
        NSImage(named: name) != nil
        #else
        UIImage(named: name) != nil
        #endif
    }

    /// True when a Home Screen or desktop widget falls back to the Look H gradient (no weather or missing asset).
    static func usesFallback(for style: SkyStyle, layout: ForecastLayout,
                             imageExists: (String) -> Bool = hasBundledPainting(named:)) -> Bool {
        guard drawsBackground(for: layout) else { return false }
        guard let name = paintingName(for: style, layout: layout) else { return true }
        return !imageExists(name)
    }

    /// Look H fallback gradient stops (matching `BlueSky` and the Look H spec).
    static func fallbackStops(night: Bool) -> [(color: RGB, location: Double)] {
        if night {
            return [(RGB(0x14295A), 0), (RGB(0x0A1736), 0.55), (navyDeep, 1)]
        }
        return [(RGB(0x3B7BD6), 0), (RGB(0x1C4E9F), 0.55), (cardNavy, 1)]
    }

    /// Effective background colour under the navy readability scrim over `background`.
    static func scrimSeen(over background: RGB, night: Bool, inBrightHighlight: Bool) -> RGB {
        let surface = night ? navyDeep : cardNavy
        let base = surface.over(background, alpha: night ? nightScrimTop : dayScrimTop)
        guard inBrightHighlight else { return base }
        return surface.over(base, alpha: night ? nightHighlightVeil : dayHighlightVeil)
    }
}

/// Full-bleed Look H sky background for Home Screen and desktop widgets; empty on Lock Screen sizes.
struct WidgetSky: View {
    let entry: WidgetForecast

    private var painting: Image? {
        guard let name = WidgetSkyLook.paintingName(for: entry.sky, layout: entry.layout) else { return nil }
        #if os(macOS)
        return NSImage(named: name).map { Image(nsImage: $0) }
        #else
        return UIImage(named: name).map { Image(uiImage: $0) }
        #endif
    }

    var body: some View {
        if WidgetSkyLook.drawsBackground(for: entry.layout) {
            let theme = entry.sky.theme
            ZStack {
                if let painting {
                    WidgetPaintedSky(painting: painting, surface: theme.surface.color)
                } else {
                    WidgetFallbackSky(night: theme.night, wide: entry.layout.usesWidePainting)
                }
                WidgetSkyScrim(night: theme.night)
            }
            .transaction { $0.animation = nil }
            .accessibilityHidden(true)
        }
    }
}

private struct WidgetPaintedSky: View {
    let painting: Image
    let surface: Color

    var body: some View {
        surface.overlay {
            GeometryReader { proxy in
                painting
                    .resizable()
                    .scaledToFill()
                    .frame(width: proxy.size.width, height: proxy.size.height, alignment: .top)
                    .clipped()
                    .mask(
                        LinearGradient(
                            stops: [
                                .init(color: .black, location: 0.55),
                                .init(color: .clear, location: 1),
                            ],
                            startPoint: .top,
                            endPoint: .bottom
                        )
                    )
            }
        }
    }
}

private struct WidgetFallbackSky: View {
    let night: Bool
    let wide: Bool

    var body: some View {
        let stops = WidgetSkyLook.fallbackStops(night: night).map {
            Gradient.Stop(color: $0.color.color, location: $0.location)
        }
        ZStack {
            LinearGradient(stops: stops, startPoint: .top, endPoint: .bottom)
            if night {
                SkyLayer(time: .night, weather: .clear, phase: 0, maxScale: wide ? 1.4 : 1.0)
                    .mask(
                        LinearGradient(
                            stops: [
                                .init(color: .black, location: 0.55),
                                .init(color: .clear, location: 1),
                            ],
                            startPoint: .top,
                            endPoint: .bottom
                        )
                    )
            }
        }
    }
}

private struct WidgetSkyScrim: View {
    let night: Bool

    var body: some View {
        let surface = (night ? WidgetSkyLook.navyDeep : WidgetSkyLook.cardNavy).color
        let top = night ? WidgetSkyLook.nightScrimTop : WidgetSkyLook.dayScrimTop
        let mid = night ? WidgetSkyLook.nightScrimMid : WidgetSkyLook.dayScrimMid
        let bottom = night ? WidgetSkyLook.nightScrimBottom : WidgetSkyLook.dayScrimBottom
        let veil = night ? WidgetSkyLook.nightHighlightVeil : WidgetSkyLook.dayHighlightVeil
        ZStack {
            LinearGradient(
                stops: [
                    .init(color: surface.opacity(top), location: 0),
                    .init(color: surface.opacity(mid), location: 0.55),
                    .init(color: surface.opacity(bottom), location: 1),
                ],
                startPoint: .top,
                endPoint: .bottom
            )
            RadialGradient(
                stops: [
                    .init(color: surface.opacity(veil), location: 0),
                    .init(color: surface.opacity(veil * 0.55), location: 0.45),
                    .init(color: .clear, location: 1),
                ],
                center: UnitPoint(x: 0.85, y: 0.18),
                startRadius: 0,
                endRadius: 210
            )
        }
    }
}
