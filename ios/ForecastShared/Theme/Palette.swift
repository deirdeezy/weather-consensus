import SwiftUI

/// An sRGB colour as hex, so the same value can drive SwiftUI and the contrast checks in tests.
nonisolated struct RGB: Hashable, Sendable {
    let red: Double
    let green: Double
    let blue: Double

    init(_ hex: UInt32) {
        red = Double((hex >> 16) & 0xFF) / 255
        green = Double((hex >> 8) & 0xFF) / 255
        blue = Double(hex & 0xFF) / 255
    }

    init(red: Double, green: Double, blue: Double) {
        self.red = red
        self.green = green
        self.blue = blue
    }

    var color: Color { Color(.sRGB, red: red, green: green, blue: blue) }

    /// Straight line between two colours in sRGB, as a gradient draws it.
    func mixed(with other: RGB, _ amount: Double) -> RGB {
        RGB(red: red + (other.red - red) * amount,
            green: green + (other.green - green) * amount,
            blue: blue + (other.blue - blue) * amount)
    }

    /// `self` at `alpha` opacity laid over `background`.
    func over(_ background: RGB, alpha: Double) -> RGB {
        background.mixed(with: self, alpha)
    }

    /// WCAG 2.x relative luminance.
    var luminance: Double {
        func channel(_ c: Double) -> Double { c <= 0.03928 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4) }
        return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)
    }

    /// WCAG 2.x contrast ratio, 1 to 21.
    func contrast(with other: RGB) -> Double {
        let (a, b) = (luminance, other.luminance)
        return (max(a, b) + 0.05) / (min(a, b) + 0.05)
    }
}

/// Colours from the design canvas (v8).
nonisolated enum Palette {
    // Cards
    // Look H navy (owner, 20 Dec 2026), the same values as the website's --card-solid etc.
    static let card = RGB(0x0D244C)          // navy card
    static let cardInner = RGB(0x081A3A)     // inset panels, ring badge
    static let rowOpen = RGB(0x16335F)       // expanded day row
    static let detail = RGB(0x0B2147)        // detail panel inside an open row
    static let ink = RGB(0x081A3A)           // navy text on light skies
    static let white = RGB(0xFFFFFF)
    // White text on glass (owner, option 1, 5 Dec 2026): near-white so cards can let more sky through.
    static let textSecondary = RGB(0xEEF2F8) // labels on cedar green (was 0xC3D3EA)
    static let textBody = RGB(0xF2F6FB)      // body copy on cedar green (was 0xDCE7F6)
    static let link = RGB(0xFFFFFF)          // links (underlined or with an icon), chance of precipitation (was 0x8CC8FF)
    static let rain = RGB(0x8CC8FF)
    /// Hour by hour: the stem that marks now (owner, 29 Nov 2026). Its own yellow, apart from the Certainty tiers.
    static let nowMarker = RGB(0xFFD166)
    /// Now card (canvas top card): feels-like chip and the high arrow, wind chip and arrow.
    static let warm = RGB(0xFFB37A)
    static let windTint = RGB(0xBFE3FF)
    /// Pressure tile: the arrow for a rising or falling tendency (owner, 5 Dec 2026).
    static let pressureArrow = RGB(0xFF5C5C)
    /// Consensus tab hero panel: canvas rgba(7,32,33,0.5) over the cedar green card.
    static let heroPanel = RGB(0x072021).over(card, alpha: 0.5)
    /// Tested card, the one-model tile (canvas rgba(7,32,33,0.25) over the card).
    static let testedBaseline = RGB(0x072021).over(card, alpha: 0.25)

    /// The no-station info button (to-do #70, owner, 3 Dec 2026): a soft rose red with a cedar green "i", so it never reads
    /// as an Environment Canada warning (those are a deep red, #B3261E, with white text).
    static let noStationInfo = RGB(0xF2737B)

    // Certainty tiers (canvas dot colours)
    static let tierHigh = RGB(0x3DD68C)
    static let tierMedium = RGB(0xFFC531)
    static let tierLow = RGB(0xFF8A5B)

    /// Tier names written in the tier colour. Low uses a lighter orange so the word keeps 4.5:1
    /// on an open (lighter cedar green) row; the canvas orange stays for the ring and dots (graphics need 3:1).
    static let tierLowText = RGB(0xFFA07A)

    static func tierText(_ tier: CertaintyTier?) -> RGB {
        tier == .low ? tierLowText : self.tier(tier)
    }

    /// Tier pill in the opened day (canvas breakdown sheet): light fill, dark ink.
    static func tierPill(_ tier: CertaintyTier?) -> (fill: RGB, ink: RGB) {
        switch tier {
        case .high: (RGB(0xE3F6EC), RGB(0x155F39))
        case .medium: (RGB(0xFFF3CC), RGB(0x6B4A00))
        case .low: (RGB(0xFFE8DC), RGB(0x8A3510))
        case nil: (RGB(0xEEF3FA), ink)
        }
    }

    static func tier(_ tier: CertaintyTier?) -> RGB {
        switch tier {
        case .high: tierHigh
        case .medium: tierMedium
        case .low: tierLow
        case nil: textSecondary
        }
    }

    /// Source bar colours, chosen by source `id` (docs/JSON_SCHEMA.md). Colours follow the canvas.
    static let sourceColors: [String: RGB] = [
        "gem_seamless": RGB(0xFF5A5F),          // Environment Canada
        "ecmwf_ifs": RGB(0x4C8DFF),
        "ukmo_seamless": RGB(0x3DD68C),
        "icon_seamless": RGB(0xFFC531),
        "ecmwf_aifs025_single": RGB(0x9B7BFF),
        "gfs_seamless": RGB(0x2EC4B6),
        "jma_seamless": RGB(0xFF8AC8),
        "cma_grapes_global": RGB(0xFF9F45),
        "meteofrance_seamless": RGB(0x8FA3BF),
        "normal": RGB(0xB8C4D4),
        // Ensembles: stored and scored, no weight yet (CLAUDE.md). Colours ready for when they join.
        "ecmwf_ifs025_ensemble": RGB(0x9CC2FF),
        "ncep_gefs05": RGB(0x8FE3D9),
        "gem_global_ensemble": RGB(0xFFA3A6),
    ]

    /// Extra colours for a source id the app does not know yet; picked by a stable hash of the id.
    private static let spare: [RGB] = [RGB(0xE7A6FF), RGB(0xA6E36F), RGB(0xFFD08A), RGB(0x7FD3FF)]

    static func source(_ id: String) -> RGB {
        if let known = sourceColors[id] { return known }
        let hash = id.unicodeScalars.reduce(UInt32(5381)) { ($0 &* 33) &+ $1.value }
        return spare[Int(hash % UInt32(spare.count))]
    }
}

extension Color {
    init(_ rgb: RGB) { self = rgb.color }
}

/// How the cedar green cards sit on the living sky (to-do #85, owner: "a bit more transparency with the tiles so I can see
/// the live sky more"). Cards are solid cedar green away from the sky. Over the sky, a deeper glass tint uses the brightest
/// possible background to set opacity. Text keeps 4.5:1 contrast and graphics keep 3:1 (`CardFillTests`).
/// Inner tiles use a dark shade on solid cards and a light frost on glass.
nonisolated enum CardFill: Equatable, Sendable {
    case solid
    case glass(Double)

    /// The glass tint: deeper than `Palette.card`, so over a mid-blue sky the card still reads as the canvas cedar green.
    static let tint = RGB(0x06383C)
    /// Day, dawn and dusk skies end near white (base 0xEAF3FC to 0xFFF3EA, white clouds): checked over white.
    static let brightSkyOpacity = 0.76
    /// Night skies: checked over the brightest night mix (glow and two cloud layers on the fog sky's middle).
    static let nightSkyOpacity = 0.5
    /// Inner tiles: the canvas shade (rgba(7,32,33,0.5)) over whatever card they sit on.
    static let tileShade = RGB(0x072021)
    static let tileOpacity = 0.5
    /// Inner tiles on glass: a light frost instead of a darker fill (to-do #86).
    static let glassTileWhite = 0.05

    static func on(_ style: SkyStyle) -> CardFill {
        .glass(style.time == .night ? nightSkyOpacity : brightSkyOpacity)
    }

    /// The colour seen where the card covers `background`.
    func seen(over background: RGB) -> RGB {
        switch self {
        case .solid: Palette.card
        case .glass(let alpha): Self.tint.over(background, alpha: alpha)
        }
    }
}

/// The widgets' glass (to-do #85, owner: "Same for the widgets"). A cedar green scrim over the widget's sky, set by how
/// bright that sky can get (not by light or dark mode), and lighter panels on it, so more sky shows while body text
/// keeps 4.5:1 over the brightest day, dawn and dusk sky (`CardFillTests`).
nonisolated enum WidgetGlass {
    static let scrim = Palette.cardInner
    /// The Hourly and Daily panel titles and icons (to-do #87): the app's warm yellow, 4.5:1 on scrim and panels.
    static let accent = Palette.nowMarker
    static let brightSkyScrim = 0.82
    static let nightSkyScrim = 0.57
    /// Hourly and daily panels on the scrim.
    static let panelOpacity = 0.5
    /// Each day's own tile in the daily panel, so days read apart from the hourly row (owner, 5 Dec 2026).
    static let dayTileWhite = 0.06

    static func scrimOpacity(_ time: SkyTime) -> Double { time == .night ? nightSkyScrim : brightSkyScrim }
}
