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

    @MainActor func testRenderNextDayCard() throws {
        for (name, mm, snow) in [("light", 0.15, false), ("heavy", 1.2, false), ("snow", 0.5, true)] {
            let forecast = try sample(mmPerHour: mm, snow: snow)
            for scheme in [ColorScheme.light, .dark] {
                try render(forecast, scheme, "next24-\(name)-\(scheme == .dark ? "dark" : "light")")
            }
        }
    }

    /// Amount scale strip (owner, 3 Dec 2026): SAMPLE totals per window, rain in mm and snow in cm.
    @MainActor func testRenderAmountStrip() throws {
        let rain: [[Double]] = [[0.2, 1, 2.5, 5], [6.5, 8.2, 10, 20], [30, 5.3, 0.5, 15]]
        for (i, totals) in rain.enumerated() {
            try render(sample(totals: totals, snow: false), .light, "next24-scale-rain-\(i + 1)")
        }
        for (i, totals) in [[0.2, 1, 2.5, 5], [10, 20, 30, 8.2]].enumerated() {
            try render(sample(totals: totals, snow: true), .light, "next24-scale-snow-\(i + 1)")
        }
    }

    /// The beta preview file with each of the four windows given its total, spread evenly over its hours.
    private func sample(totals: [Double], snow: Bool) throws -> PlaceForecast {
        let base = try sample(mmPerHour: 0, snow: snow)
        let tz = base.place.timeZone
        let parts = DayPart.split(HourlyText.upcoming(base.hourlyStrip, now: now), timeZone: tz)
        let url = try XCTUnwrap(Bundle.main.url(forResource: "preview-beta-kitimat-2026-11-28T0557Z", withExtension: "json"))
        var object = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        var hourly = try XCTUnwrap(object["hourly"] as? [String: Any])
        let times = try XCTUnwrap(hourly["time"] as? [String]).map { ISO8601DateFormatter().date(from: $0)! }
        hourly["precip_mm"] = times.map { t -> Double in
            guard let k = parts.firstIndex(where: { $0.hours.contains { $0.time == t } }), k < totals.count else { return 0 }
            return totals[k] / Double(parts[k].hours.count)
        }
        hourly["precip_chance"] = Array(repeating: 89, count: times.count)
        hourly["condition"] = Array(repeating: snow ? "snow" : "rain", count: times.count)
        object["hourly"] = hourly
        return try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
    }

    /// The beta preview file with every hour from now on wet: SAMPLE amounts, 89% chance.
    private func sample(mmPerHour: Double, snow: Bool) throws -> PlaceForecast {
        let url = try XCTUnwrap(Bundle.main.url(forResource: "preview-beta-kitimat-2026-11-28T0557Z", withExtension: "json"))
        var object = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        var hourly = try XCTUnwrap(object["hourly"] as? [String: Any])
        let n = try XCTUnwrap(hourly["time"] as? [String]).count
        // Vary the amount by part so the four fills sit at different heights (x0.6 to x1.4).
        hourly["precip_mm"] = (0..<n).map { i in (mmPerHour * (0.6 + 0.8 * Double((i / 6) % 3) / 2) * 100).rounded() / 100 }
        hourly["precip_chance"] = Array(repeating: 89, count: n)
        hourly["condition"] = Array(repeating: snow ? "snow" : "rain", count: n)
        object["hourly"] = hourly
        return try ForecastDecoder.decode(JSONSerialization.data(withJSONObject: object))
    }

    @MainActor private func render(_ f: PlaceForecast, _ scheme: ColorScheme, _ name: String) throws {
        let view = NextDayCard(forecast: f, now: now)
            .padding(16)
            .frame(width: 402)
            .background { SkyView(style: SkyStyle(time: .day, weather: .cloudy)) }
            .environment(\.colorScheme, scheme)
            .environment(\.locale, Locale(identifier: "en_CA"))
            .environment(\.dynamicTypeSize, .medium)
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
