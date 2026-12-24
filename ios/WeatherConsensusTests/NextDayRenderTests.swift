#if os(iOS)
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Next 24 hours card, rendered for review (to-do #69): light, heavy and snow amounts on every part of the day,
/// light and dark mode. Export the PNG attachments with `xcresulttool export attachments`.
/// The amounts are SAMPLE values written over the beta preview file; the sky and fill colours are the app's own.
final class NextDayRenderTests: XCTestCase {
    /// 2026-11-28 20:00 UTC: early afternoon in Kitimat, so the four windows run Afternoon, Evening, Night, Morning.
    private let now = PreviewClock.betaMidday

    /// Snow turning to rain and back, a storm, light rain, and a dry day (owner's design, 23 Dec 2026).
    @MainActor func testRenderNextDayCard() throws {
        typealias Hour = (mm: Double, snow: Double?, kind: String)
        let cases: [(String, (Int) -> Hour)] = [
            ("mixed", { i in
                let mm = max(0, 2.2 + 1.8 * sin(Double(i) / 3.2))
                let share = min(1, max(0, 1 - Double(i - 5) / 5)) + (i > 17 ? min(1, Double(i - 17) / 3) : 0)
                return (mm, mm * share, share > 0.8 ? "snow" : share > 0.2 ? "mixed" : "rain")
            }),
            ("snowstorm", { i in let mm = 1 + 3.5 * exp(-pow(Double(i - 12) / 5, 2)); return (mm, mm * 0.9, "snow") }),
            ("light-rain", { i in (7...13).contains(i) ? (0.4, nil, "rain") : (0, nil, "cloudy") }),
            ("dry", { _ in (0, nil, "clear") }),
        ]
        for (name, hour) in cases {
            let forecast = try sample(hour)
            for (size, width) in [(DynamicTypeSize.large, 402.0), (.large, 330)] + (name == "mixed" ? [(.accessibility1, 402)] : []) {
                try render(forecast, name: "next24-\(name)-\(Int(width))\(size == .large ? "" : "-big")", width: width, size: size)
            }
        }
    }

    /// The beta preview file with SAMPLE hours from now on.
    private func sample(_ hour: (Int) -> (mm: Double, snow: Double?, kind: String)) throws -> PlaceForecast {
        let url = try XCTUnwrap(Bundle(for: Self.self)
            .url(forResource: "fixture-sample-agreement-kitimat-2026-11-28T0557Z", withExtension: "json"))
        var object = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        var hourly = try XCTUnwrap(object["hourly"] as? [String: Any])
        let times = try XCTUnwrap(hourly["time"] as? [String]).map { ISO8601DateFormatter().date(from: $0)! }
        let hours = times.map { hour(Int(($0.timeIntervalSince(now) / 3600).rounded())) }
        hourly["precip_mm"] = hours.map(\.mm)
        hourly["snow_cm"] = hours.map { $0.snow.map { $0 as Any } ?? NSNull() }
        hourly["precip_chance"] = hours.map { $0.mm > 0 ? 90 : 0 }
        hourly["condition"] = hours.map(\.kind)
        object["hourly"] = hourly
        return try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
    }

    @MainActor private func render(_ f: PlaceForecast, name: String, width: Double, size: DynamicTypeSize) throws {
        let view = NextDayCard(forecast: f, now: now)
            .padding(16)
            .frame(width: width)
            .forecastSurface(CedarSkyTheme(night: false), sky: .calm)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, size)
        let renderer = ImageRenderer(content: view)
        renderer.scale = 3
        let png = try XCTUnwrap(renderer.uiImage?.pngData())
        let attachment = XCTAttachment(data: png, uniformTypeIdentifier: "public.png")
        attachment.name = name + ".png"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
#endif
