import Foundation
import SwiftUI
import CoreGraphics
#if os(macOS)
import AppKit
#else
import UIKit
#endif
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

    @Test func surfaceChangesAtDawnAndAfterDusk() throws {
        let place = PlaceForecast.Place(id: "sample", name: "Sample", lat: 54, lon: -128, elevationM: nil,
                                        timezone: "America/Vancouver", truthStation: nil, consensusOnly: true)
        let sun = SolarTimes(date: Date(timeIntervalSince1970: 1_798_000_000), latitude: place.lat,
                             longitude: place.lon, timeZone: place.timeZone)
        guard case let .normal(rise, set) = sun.kind else { Issue.record("Expected sunrise"); return }
        #expect(CedarSkyTheme(place: place, now: rise - 2701).night)
        for date in [rise - 2700, rise, set, set + 3599] {
            #expect(!CedarSkyTheme(place: place, now: date).night)
        }
        #expect(CedarSkyTheme(place: place, now: set + 3600).night)
    }

    @Test func paintingNames() {
        let names = SkyTime.allCases.flatMap { time in
            SkyWeather.allCases.compactMap { SkyStyle(time: time, weather: $0).painting }
        }
        #expect(Set(names).count == 28)
        #expect(SkyStyle(time: .night, weather: .partly).painting == "sky-night-partly-cloudy")
        #expect(SkyStyle.calm.painting == nil)
    }

    @MainActor @Test func everySkyMeetsAA() throws {
        #expect(CedarSkyTheme.warning.contrast(with: Palette.white) >= 4.5)
        for time in SkyTime.allCases {
            let theme = CedarSkyTheme(night: time == .night)
            #expect(theme.ink.contrast(with: theme.surface) >= 4.5)
            for weather in SkyWeather.allCases {
                let sky = SkyStyle(time: time, weather: weather)
                let name = try #require(sky.painting)
                #if os(macOS)
                #expect(NSImage(named: name) != nil)
                #else
                #expect(UIImage(named: name) != nil)
                #endif
                // Include the trailing controls and the full summary width on compact screens.
                for (width, height, textWidth, wave) in [(390, 310, 358, false), (1065, 310, 410, false),
                                                        (390, 190, 358, true)] {
                    let ink = theme.text(wave)
                    let sample = Color.clear.frame(width: CGFloat(textWidth), height: CGFloat(height - 32))
                        .skyLabel()
                        .skyTextBackdrop(theme, wave: wave)
                        .padding(16)
                        .frame(width: CGFloat(width), alignment: .leading)
                        .background { SkyView(style: sky).illustration(theme, wave: wave) }
                    let image = try #require(ImageRenderer(content: sample).cgImage)
                    let space = try #require(CGColorSpace(name: CGColorSpace.sRGB))
                    let context = try #require(CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                        bytesPerRow: width * 4, space: space, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue))
                    context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
                    let pixels = try #require(context.data).assumingMemoryBound(to: UInt8.self)
                    var minimum = 21.0
                    for y in 16..<(height - 16) {
                        for x in 16..<(16 + textWidth) {
                            let i = (y * width + x) * 4
                            let bg = RGB(red: Double(pixels[i]) / 255, green: Double(pixels[i + 1]) / 255,
                                         blue: Double(pixels[i + 2]) / 255)
                            let aged = ink.over(bg, alpha: wave ? 1 : CedarSkyTheme.agedReadingOpacity)
                            minimum = min(minimum, ink.contrast(with: bg), aged.contrast(with: bg))
                        }
                    }
                    #expect(minimum >= 4.5, "\(name) width \(width) wave \(wave): \(minimum)")
                }
            }
        }
    }
}
