import Foundation
import Testing
@testable import WeatherConsensus

@Suite("Source waves and the local sky")
struct SourceWavesTests {
    private func day(high: Double? = 1, certainty: Int? = 86, values: [Double]? = [0, 2]) -> PlaceForecast.Day {
        let sources = values?.enumerated().map {
            PlaceForecast.SourceHigh(id: String($0.offset), high: $0.element, weight: $0.offset == 0 ? 0.2 : 0.8)
        }
        return .init(day: 1, date: LocalDate("2026-12-21")!, high: high, low: nil, precipMM: nil,
                     precipChance: nil, certainty: certainty, tier: nil, weights: [], highBySource: sources)
    }

    @Test func scaleIncludesOutliersAndFixedRange() throws {
        let tight = try #require(WaveLayout(day(high: 1, values: [1, 1])))
        #expect(tight.span >= 4)
        #expect(abs(tight.meeting - 0.5) < 1e-9)
        let wide = try #require(WaveLayout(day(certainty: 39, values: [-12, 0, 1, 7])))
        #expect(wide.y(7) > 0 && wide.y(-12) < 1)
        #expect(wide.y(7) < wide.y(1))
        #expect(wide.meeting == wide.y(1))
        #expect(abs(wide.bandHeight * wide.span - 4) < 1e-9)
        for source in wide.sources {
            #expect(abs(Double(wide.curve(source).end.y) - wide.meeting) < 1e-9)
            #expect(abs(Double(wide.curve(source).start.y) - wide.y(source.high)) < 1e-9)
        }
        #expect(WaveLayout.width(0.02) == 1)
        #expect(WaveLayout.width(0.35) == 5)
        #expect(abs(WaveLayout.width(0.185) - 3) < 0.001)
    }

    @Test func startsAreShorterAndStaggered() throws {
        let layout = try #require(WaveLayout(day(high: 1, values: [0, 2, 1, 1, 5])))
        // Shared with tests/web/webj.test.mjs, so the phone, the Mac and the website draw the same lines.
        #expect(layout.lengths(room: 900).map { ($0 * 10).rounded() / 10 } == [802.8, 888.2, 826.4, 864.6, 850.0])
        // A phone's lines stagger less.
        #expect(layout.lengths(room: 150).allSatisfy { $0 > 119 && $0 <= 150 })
    }

    /// The Certainty tile never says 100%, and shows no number where nothing was measured.
    @MainActor @Test func certaintyTileShare() {
        #expect(CertaintyTile.share(day(certainty: 86), noStation: false) == 86)
        #expect(CertaintyTile.share(day(certainty: 100), noStation: false) == 99)
        #expect(CertaintyTile.share(day(certainty: nil), noStation: false) == nil)
        #expect(CertaintyTile.share(day(certainty: 86), noStation: true) == nil)
    }
    /// Shared with tests/web/webj.test.mjs, so both platforms seat the sources the same way round the ring.
    @MainActor @Test func orbitSeats() {
        #expect((0..<9).map { Int((OrbitScene.seat($0, of: 9) * 9).rounded()) } == [0, 4, 8, 3, 7, 2, 6, 1, 5])
        #expect((0..<6).map { Int((OrbitScene.seat($0, of: 6) * 6).rounded()) } == [0, 1, 2, 3, 4, 5])
        for count in 1...14 { #expect(Set((0..<count).map { OrbitScene.seat($0, of: count) }).count == count) }
    }

    @Test func mindColoursFollowTheWeights() {
        let weights = [0.35, 0.3, 0.2, 0.1, 0.05]
        var counts = [Int](repeating: 0, count: 5)
        for i in 0..<1000 { counts[ThinkingMind.sourceShare(i, weights)] += 1 }
        for (count, weight) in zip(counts, weights) { #expect(abs(Double(count) / 1000 - weight) < 0.01) }
        // Shared with tests/web/mind.test.mjs, so both platforms colour the same links.
        #expect((0..<12).map { ThinkingMind.sourceShare($0, weights) } == [0, 3, 1, 0, 2, 1, 0, 1, 0, 3, 1, 0])
        #expect((0..<3).map { ThinkingMind.sourceShare($0, [0, 0]) } == [0, 1, 0])
    }

    @Test func rangeUsesOriginalCelsiusBeforeRounding() {
        #expect(WaveText.range(day(), unit: .celsius) == "86% chance the high is −1° to 3°")
        #expect(WaveText.range(day(high: -0.5), unit: .celsius) == "86% chance the high is −3° to 2°")
        #expect(WaveText.range(day(high: 0.4), unit: .fahrenheit) == "86% chance the high is 29° to 36°")
        #expect(WaveText.range(day(certainty: nil), unit: .celsius) == nil)
    }

    @Test func fallbacksAndDecoding() throws {
        #expect(WaveLayout(day(values: nil)) == nil)
        #expect(WaveLayout(day(values: [])) == nil)
        #expect(WaveLayout(day(values: [1])) == nil)
        #expect(WaveLayout(day(high: nil)) == nil)
        #expect(WaveLayout(day(certainty: nil))?.sources.map(\.weight) == [0.5, 0.5])
        for value in [day(), day(values: nil)] {
            let data = try JSONEncoder().encode(value)
            #expect(try JSONDecoder().decode(PlaceForecast.Day.self, from: data) == value)
            #expect(String(decoding: data, as: UTF8.self).contains("high_by_source") == (value.highBySource != nil))
        }
    }

    @Test func surfaceChangesAtDawnAndDusk() throws {
        let place = PlaceForecast.Place(id: "sample", name: "Sample", lat: 54, lon: -128, elevationM: nil,
                                        timezone: "America/Vancouver", truthStation: nil, consensusOnly: true)
        let sun = SolarTimes(date: Date(timeIntervalSince1970: 1_798_000_000), latitude: place.lat,
                             longitude: place.lon, timeZone: place.timeZone)
        guard case let .normal(rise, set) = sun.kind else { Issue.record("Expected sunrise"); return }
        #expect(CedarSkyTheme(place: place, now: rise - 2701).night)
        for date in [rise - 2700, rise, set - 2701] {
            #expect(!CedarSkyTheme(place: place, now: date).night)
        }
        #expect(CedarSkyTheme(place: place, now: set - 2700).night)
    }

    @Test func bluePaintingNames() {
        for time in SkyTime.allCases {
            let period = time == .day || time == .dawn ? "day" : "night"
            for weather in SkyWeather.allCases {
                let sky = SkyStyle(time: time, weather: weather)
                #expect(sky.painting(wide: true) == "blue-\(period)-\(weather.rawValue)-wide")
                #expect(sky.painting(wide: false) == "blue-\(period)-\(weather.rawValue)-tall")
            }
        }
        #expect(SkyStyle(time: .dusk, weather: .partly).painting(wide: false) == "blue-night-partly-cloudy-tall")
        #expect(SkyStyle.calm.painting(wide: true) == nil)
    }

    @Test func ringBoundariesAndPageContrast() {
        for night in [false, true] {
            let theme = CedarSkyTheme(night: night)
            #expect(theme.ink == Palette.white)
            #expect(theme.surface == RGB(night ? 0x050E24 : 0x081A3A))
            #expect(theme.ink.over(theme.surface, alpha: 0.72).contrast(with: theme.surface) >= 4.5)
            for (percent, colour) in [(49, RGB(0xF26B5B)), (50, RGB(0xF5C242)),
                                      (74, RGB(0xF5C242)), (75, RGB(0x2BD3E0))] {
                #expect(theme.ring(CertaintyTier(certainty: percent)) == colour)
                #expect(colour.contrast(with: theme.surface) >= 3)
            }
        }
    }
}
