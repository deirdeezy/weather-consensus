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

    static let text = [Palette.white, Palette.textSecondary, Palette.textBody, Palette.link]
        + CertaintyTier.allCases.map(Palette.tierText)
    static let graphics = [Palette.tierHigh, Palette.tierMedium, Palette.tierLow]

    @Test func textKeepsContrastOverTheBrightestSky() {
        for time in [SkyTime.dawn, .day, .dusk, .night] {
            let fill = CardFill.on(SkyStyle(time: time, weather: nil))
            let card = fill.seen(over: Self.brightest(time))
            let tile = CardFill.tileShade.over(card, alpha: CardFill.tileOpacity)
            for background in [card, tile] {
                for colour in Self.text {
                    #expect(colour.contrast(with: background) >= 4.5, "\(time): \(colour) on \(background)")
                }
                for colour in Self.graphics {
                    #expect(colour.contrast(with: background) >= 3, "\(time): \(colour) on \(background)")
                }
            }
        }
    }

    @Test func moreSkyShowsAtNightThanByDayAndSomeAlways() {
        guard case .glass(let day) = CardFill.on(.calm), case .glass(let night) = CardFill.on(SkyStyle(time: .night, weather: .cloudy))
        else { Issue.record("cards on a sky are glass"); return }
        #expect(day < 1 && night < day)
    }

    /// Tiles stay darker than their card, so they read as separate on every sky: at least 90% of the solid card's
    /// separation (1.25:1).
    @Test func tilesStayDarkerThanTheirCard() {
        let solid = Palette.card.contrast(with: Palette.heroPanel)
        for background in [Palette.white, RGB(0x58A6F0), RGB(0x11245C), Self.brightest(.night)] {
            for fill in [CardFill.glass(CardFill.brightSkyOpacity), .glass(CardFill.nightSkyOpacity), .solid] {
                let card = fill.seen(over: background)
                let tile = CardFill.tileShade.over(card, alpha: CardFill.tileOpacity)
                #expect(tile.luminance < card.luminance)
                #expect(card.contrast(with: tile) >= 0.9 * solid, "\(fill) over \(background)")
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
            for colour in [Palette.white, Palette.textBody, Palette.link] {
                #expect(colour.contrast(with: onSky) >= 4.5, "\(time): \(colour) on the scrim")
            }
            for background in [panel, dayTile] {
                for colour in Self.text { #expect(colour.contrast(with: background) >= 4.5, "\(time): \(colour) on \(background)") }
                for colour in Self.graphics { #expect(colour.contrast(with: background) >= 3, "\(time): \(colour)") }
            }
            #expect(panel.luminance < onSky.luminance)
        }
        #expect(WidgetGlass.nightSkyScrim < WidgetGlass.brightSkyScrim)
    }
}
