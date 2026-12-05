import Testing
@testable import WeatherConsensus

/// Glass cards on the living sky (to-do #85): more sky shows through, and every text colour on a card still keeps
/// 4.5:1 (Certainty ring and dot colours 3:1) over the brightest thing that sky can put behind a card.
struct CardFillTests {
    /// Brightest colour behind a card. Day, dawn and dusk skies end near white and carry white clouds: white.
    /// Night: the glow (0xD2D7F0 at 0.22) and two cloud layers (0xB9C6EE at 0.22 and 0.18) over the fog sky's middle.
    static func brightest(_ time: SkyTime) -> RGB {
        guard time == .night else { return Palette.white }
        let glow = RGB(0xD2D7F0).over(RGB(0x353D66), alpha: 0.22)
        return RGB(0xB9C6EE).over(RGB(0xB9C6EE).over(glow, alpha: 0.22), alpha: 0.18)
    }

    /// Small text on glass is white or near-white (owner, option 1, 5 Dec 2026); the Certainty colour stays on the
    /// ring, which sits on its own solid badge.
    static let text = [Palette.white, Palette.textSecondary, Palette.textBody, Palette.link]
    /// Icons and graphics drawn straight on glass: 3:1.
    static let graphics = [Palette.rain, Palette.warm]

    static func tile(_ card: RGB) -> RGB { Palette.white.over(card, alpha: CardFill.glassTileWhite) }

    @Test func textKeepsContrastOverTheBrightestSky() {
        for time in [SkyTime.dawn, .day, .dusk, .night] {
            let fill = CardFill.on(SkyStyle(time: time, weather: nil))
            let card = fill.seen(over: Self.brightest(time))
            for background in [card, Self.tile(card)] {
                for colour in Self.text {
                    #expect(colour.contrast(with: background) >= 4.5, "\(time): \(colour) on \(background)")
                }
                for colour in Self.graphics {
                    #expect(colour.contrast(with: background) >= 3, "\(time): \(colour) on \(background)")
                }
            }
        }
        // The Certainty ring keeps its colour on its solid badge.
        for tier in [Palette.tierHigh, Palette.tierMedium, Palette.tierLow] { #expect(tier.contrast(with: Palette.cardInner) >= 3) }
    }

    @Test func moreSkyShowsAtNightThanByDayAndSomeAlways() {
        guard case .glass(let day) = CardFill.on(.calm), case .glass(let night) = CardFill.on(SkyStyle(time: .night, weather: .cloudy))
        else { Issue.record("cards on a sky are glass"); return }
        #expect(day < 1 && night < day)
    }

    /// Frosted tiles stay lighter than their card on every sky, so they read as separate.
    @Test func tilesReadApartFromTheirCard() {
        let pairs: [(CardFill, RGB)] = [(.glass(CardFill.brightSkyOpacity), Palette.white), (.glass(CardFill.brightSkyOpacity), RGB(0x58A6F0)),
                                        (.glass(CardFill.nightSkyOpacity), RGB(0x11245C)), (.glass(CardFill.nightSkyOpacity), Self.brightest(.night))]
        for (fill, background) in pairs {
            do {
                let card = fill.seen(over: background)
                #expect(card.contrast(with: Self.tile(card)) >= 1.1, "\(fill) over \(background)")
            }
        }
    }

    @Test func solidCardsAreUnchanged() {
        #expect(CardFill.solid.seen(over: Palette.white) == Palette.card)
        #expect(CardFill.tileShade.over(Palette.card, alpha: CardFill.tileOpacity) == Palette.heroPanel)
    }

    /// Widgets: text on the scrim, in a panel and in a day's tile keeps 4.5:1 over the brightest sky; the scrim is
    /// clearer at night than by day; panels stay darker than the scrim around them.
    @Test func widgetGlassKeepsContrast() {
        for time in [SkyTime.dawn, .day, .dusk, .night] {
            let onSky = WidgetGlass.scrim.over(Self.brightest(time), alpha: WidgetGlass.scrimOpacity(time))
            let panel = Palette.cardInner.over(onSky, alpha: WidgetGlass.panelOpacity)
            let dayTile = Palette.white.over(panel, alpha: WidgetGlass.dayTileWhite)
            for colour in [Palette.white, Palette.textBody, Palette.link, Palette.textSecondary, WidgetGlass.accent] {
                #expect(colour.contrast(with: onSky) >= 4.5, "\(time): \(colour) on the scrim")
            }
            for background in [panel, dayTile] {
                #expect(WidgetGlass.accent.contrast(with: background) >= 4.5, "\(time): accent on \(background)")
                for colour in Self.text + CertaintyTier.allCases.map(Palette.tierText) {
                    #expect(colour.contrast(with: background) >= 4.5, "\(time): \(colour) on \(background)")
                }
                for colour in Self.graphics { #expect(colour.contrast(with: background) >= 3, "\(time): \(colour)") }
            }
            #expect(panel.luminance < onSky.luminance)
        }
        #expect(WidgetGlass.nightSkyScrim < WidgetGlass.brightSkyScrim)
    }
}
