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

    @Test func surfaceChangesAtSunriseAndSunset() throws {
        let place = PlaceForecast.Place(id: "sample", name: "Sample", lat: 54, lon: -128, elevationM: nil,
                                        timezone: "America/Vancouver", truthStation: nil, consensusOnly: true)
        let sun = SolarTimes(date: Date(timeIntervalSince1970: 1_798_000_000), latitude: place.lat,
                             longitude: place.lon, timeZone: place.timeZone)
        guard case let .normal(rise, set) = sun.kind else { Issue.record("Expected sunrise"); return }
        #expect(CedarSkyTheme(place: place, now: rise - 1).night)
        #expect(!CedarSkyTheme(place: place, now: rise).night)
        #expect(!CedarSkyTheme(place: place, now: set - 1).night)
        #expect(CedarSkyTheme(place: place, now: set).night)
    }

    @Test func everySkyMeetsAA() {
        let styles = SkyTime.allCases.flatMap { time in
            [SkyStyle(time: time, weather: nil)] + SkyWeather.allCases.map { SkyStyle(time: time, weather: $0) }
        }
        #expect(CedarSkyTheme.warning.contrast(with: Palette.white) >= 4.5)
        for sky in styles {
            for night in [false, true] {
                let theme = CedarSkyTheme(night: night)
                for wave in [false, true] {
                    let ink = theme.text(wave)
                    for stop in theme.skyStops(sky, wave: wave) + [RGB(0), RGB(0xFFFFFF)] {
                        let background = theme.scrim(wave).over(stop, alpha: theme.opacity(wave))
                        #expect(ink.contrast(with: background) >= 4.5)
                        if !wave {
                            let aged = ink.over(background, alpha: CedarSkyTheme.agedReadingOpacity)
                            #expect(aged.contrast(with: background) >= 4.5)
                        }
                    }
                }
            }
        }
    }
}
