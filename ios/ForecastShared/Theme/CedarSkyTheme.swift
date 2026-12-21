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
        night = place.map { Daylight.isNight(now, place: $0) } ?? false
    }

    func text(_ wave: Bool) -> RGB { wave ? Self.paper : ink }
    func scrim(_ wave: Bool) -> RGB { wave && !night ? RGB(0x04384C) : surface }
    // Keep even pure white moonlight and pure black shadows inside the contrast bounds.
    func opacity(_ wave: Bool) -> Double { wave ? 0.76 : 0.71 }

    func ring(_ tier: CertaintyTier?) -> RGB {
        switch tier {
        case .high: RGB(night ? 0x47E596 : 0x008555)
        case .medium: RGB(night ? 0xFFC44A : 0xB46500)
        case .low: RGB(night ? 0xFF646E : 0xCC313F)
        case nil: ink
        }
    }

    func skyStops(_ sky: SkyStyle, wave: Bool) -> [RGB] {
        let twilight = sky.time == .dawn || sky.time == .dusk
        let wet = sky.weather == .rain || sky.weather == .storm
        let depth = night ? RGB(0x391637) : RGB(wet ? 0x143E64 : 0x04536A)
        let air = night ? RGB(0x743C75) : RGB(wet ? 0x367899 : 0x55ABBB)
        let light = twilight ? sky.glow : RGB(night ? 0xCAA3D9 : 0xFFFAED)
        return [air.mixed(with: sky.top, 0.18), depth, light, wave ? air : surface]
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

extension SkyView {
    /// Static, layered cloud banks. The open centre of the second sky belongs to the curves.
    func illustration(_ theme: CedarSkyTheme, wave: Bool) -> some View {
        let stops = theme.skyStops(style, wave: wave).map(\.color)
        return Canvas { context, size in
            let w = size.width, h = size.height
            let bounds = CGRect(origin: .zero, size: size)
            let wet = style.weather == .rain || style.weather == .storm
            context.fill(Path(bounds), with: .linearGradient(Gradient(colors: [stops[0], stops[1], stops[3]]),
                                                            startPoint: .zero, endPoint: CGPoint(x: 0, y: h)))
            let orb = CGPoint(x: w * 0.79, y: h * 0.21)
            func light(_ centre: CGPoint, _ radius: CGFloat, _ colors: [Color]) {
                context.fill(Path(bounds), with: .radialGradient(Gradient(colors: colors), center: centre,
                                                                 startRadius: 0, endRadius: radius))
            }
            light(orb, h * 0.72, [stops[2].opacity(0.85), .clear])
            if !wet && !wave && style.weather != nil && style.weather != .fog {
                let r = min(30, h * 0.105)
                light(orb, 2 * r, [.white, .clear])
                let disk = CGRect(x: orb.x - r, y: orb.y - r, width: 2 * r, height: 2 * r)
                context.fill(Path(ellipseIn: disk), with: .color(stops[2]))
            }
            if let weather = style.weather, weather != .clear {
                for layer in 0..<5 {
                    let base = wave ? [0.04, 0.13, 0.88, 0.98, 1.06][layer] : 0.23 + Double(layer) * 0.16
                    let radius = min(h * 0.23, 78)
                    let count = Int(w / max(radius * 0.46, 1)) + 4
                    for index in 0..<count {
                        let t = CGFloat(index) / CGFloat(count - 1)
                        let seed = Double(index * 17 + layer * 41)
                        let r = radius * (0.78 + 0.24 * cos(seed))
                        let x = t * (w + radius) - radius / 2
                        let slope = (wave ? 0.05 : 0.35) * (1 - t)
                        let y = h * (base + slope + 0.08 * sin(seed * 0.6) + 0.04 * cos(14 * t))
                        let rect = CGRect(x: x - r, y: y - r, width: 2 * r, height: 2.3 * r)
                        let tint = wet ? stops[0] : stops[2]
                        let edge = Gradient(stops: [
                            .init(color: tint.opacity(0.93), location: 0),
                            .init(color: stops[0].opacity(0.78), location: 0.46),
                            .init(color: stops[1].opacity(0.43), location: 0.8),
                            .init(color: stops[1].opacity(0), location: 1)
                        ])
                        context.fill(Path(ellipseIn: rect), with: .radialGradient(
                            edge,
                            center: CGPoint(x: x - 0.12 * r, y: y - 0.75 * r), startRadius: 0, endRadius: 1.6 * r))
                    }
                }
            }
            if wet || style.weather == .snow {
                for i in 0..<Int(w * h / 460) {
                    let x = (CGFloat(i) * 53.87).truncatingRemainder(dividingBy: max(w, 1))
                    let y = h * (0.5 + 0.5 * sin(Double(i) * 31.7))
                    let length = wet ? 12 + 9 * cos(Double(i)) : 1
                    var drop = Path()
                    drop.move(to: CGPoint(x: x, y: y))
                    drop.addLine(to: CGPoint(x: x - length * 0.24, y: y + length))
                    context.stroke(drop, with: .color(.white.opacity(0.54)), lineWidth: wet ? 1 : 3)
                }
            }
        }
        .overlay {
            if !wave {
                LinearGradient(colors: [theme.surface.color, .clear, .clear, theme.surface.color],
                               startPoint: .top, endPoint: .bottom)
                LinearGradient(colors: [theme.surface.color, .clear, .clear],
                               startPoint: .leading, endPoint: .trailing)
            }
        }
        .accessibilityHidden(true)
    }
}
