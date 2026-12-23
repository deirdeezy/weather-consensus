import Foundation

/// Normalised chart coordinates. Temperature always increases upwards.
nonisolated struct WaveLayout {
    static let tolerance = 2.0
    let sources: [PlaceForecast.SourceHigh]
    let high: Double
    let top: Double
    let span: Double
    var meeting: Double { y(high) }
    var bandHeight: Double { 2 * Self.tolerance / span }

    init?(_ day: PlaceForecast.Day) {
        guard let high = day.high, let rows = day.highBySource, rows.count > 1 else { return nil }
        self.high = high
        sources = day.certainty == nil ? rows.map {
            .init(id: $0.id, high: $0.high, weight: 1 / Double(rows.count))
        } : rows
        let bottom = min(high - Self.tolerance, rows.map(\.high).min() ?? high)
        let ceiling = max(high + Self.tolerance, rows.map(\.high).max() ?? high)
        let padding = (ceiling - bottom) * 0.12
        top = ceiling + padding
        span = ceiling - bottom + 2 * padding
    }

    func y(_ value: Double) -> Double { (top - value) / span }

    static func width(_ weight: Double) -> Double {
        1 + 4 * min(1, max(0, (weight - 0.02) / (0.35 - 0.02)))
    }

    /// Where each line starts beside the thinking mind, as a distance before the globe with `room` to its left. On a wide
    /// page the lines take about half the room, and no two neighbours start together (owner, 23 Dec 2026).
    /// Same rule as `waveLengths` in web/js/waves.js.
    func lengths(room: Double) -> [Double] {
        let longest = min(room, max(0.55 * room, 240))
        let order = sources.indices.sorted { (y(sources[$0].high), $0) < (y(sources[$1].high), $1) } // top to bottom
        var lengths = [Double](repeating: longest, count: sources.count)
        for (place, i) in order.enumerated() {
            lengths[i] = longest * (1 - 0.2 * (0.5 + Double(place) * 0.618034).truncatingRemainder(dividingBy: 1))
        }
        return lengths
    }

    func curve(_ row: PlaceForecast.SourceHigh) -> (start: CGPoint, end: CGPoint) {
        (CGPoint(x: 0, y: y(row.high)), CGPoint(x: 1, y: meeting))
    }
}

nonisolated enum WaveText {
    static func range(_ day: PlaceForecast.Day, unit: TemperatureUnit) -> String? {
        guard let high = day.high, let certainty = day.certainty else { return nil }
        let low = ValueText.shortTemperature(high - WaveLayout.tolerance, in: unit)
        let upper = ValueText.shortTemperature(high + WaveLayout.tolerance, in: unit)
        return String(localized: "\(ValueText.percent(certainty)) chance the high is \(low) to \(upper)",
                      comment: "Chance the daily high falls within the two degree Celsius tolerance")
    }

    static func spoken(_ title: String, day: PlaceForecast.Day, unit: TemperatureUnit, noStation: Bool) -> String {
        let value = ValueText.shortTemperature(day.high, in: unit)
        var parts = [title + " " + value]
        if let layout = WaveLayout(day) {
            let values = layout.sources.map(\.high)
            let lower = ValueText.shortTemperature(values.min(), in: unit)
            let upper = ValueText.shortTemperature(values.max(), in: unit)
            parts.append(String(localized: "\(values.count) sources, from \(lower) to \(upper)",
                                comment: "VoiceOver source count and lowest and highest corrected forecasts"))
        }
        parts.append(CertaintyText.ringLabel(day, noStation: noStation))
        return parts.joined(separator: ". ")
    }
}
