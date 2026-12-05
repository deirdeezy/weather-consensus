import Testing
@testable import WeatherConsensus

/// The sky's shapes on a wide window (Mac redesign, 4 Dec 2026): they grow with the width up to a cap, then repeat,
/// so the window gets more clouds instead of giant ones. A phone keeps one frame scaled to its width, as before.
struct SkyTilingTests {
    @Test func phoneKeepsOneFrameScaledToItsWidth() {
        let phone = SkyTiling(width: 402)
        #expect(phone.tiles == 1)
        #expect(abs(phone.scale - 402.0 / 390) < 1e-9)
        #expect(abs(phone.sunShift) < 1e-9)
    }

    @Test func wideWindowRepeatsAtTheCap() {
        let window = SkyTiling(width: 1120, maxScale: 1.5)
        #expect(window.scale == 1.5)
        #expect(window.tiles == 2) // 1120 / (390 x 1.5) = 1.9
        // The sun stays at the same fraction of the width as on the phone, where the glow is.
        #expect(abs((262 * window.scale + window.sunShift) - 1120 * 262 / 390) < 1e-9)
    }

    @Test func narrowSkyUnderTheCapIsUnchanged() {
        let narrow = SkyTiling(width: 300, maxScale: 1.5)
        #expect(narrow.tiles == 1)
        #expect(abs(narrow.scale - 300.0 / 390) < 1e-9)
        #expect(abs(narrow.sunShift) < 1e-9)
    }

    @Test func exactMultipleNeedsNoExtraTile() {
        #expect(SkyTiling(width: 390 * 1.5 * 2, maxScale: 1.5).tiles == 2)
        #expect(SkyTiling(width: 0, maxScale: 1.5).tiles == 1)
    }
}
