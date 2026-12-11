import Foundation
import Testing
@testable import WeatherConsensus

/// The condition word under the icon in each Next 24 hours window (to-do #98): the summary line's kinds for wet parts,
/// the app's sky words for dry parts, nothing with no condition, and always the icon's own condition.
struct DayPartWordTests {
    private let utc = TimeZone(identifier: "UTC")!
    private let start = ISO8601DateFormatter().date(from: "2026-12-01T00:00:00Z")!

    /// Six one-hour entries (one part): `mm` per hour, the given condition on wet hours, `dry` on the others.
    private func part(_ mm: [Double], condition: WeatherCondition = .rain, conditions: [WeatherCondition]? = nil,
                      dry: WeatherCondition? = .cloudy, cloud: Int? = 90) -> DayPart {
        let entries = mm.enumerated().map { i, v in
            ForecastHour(time: start.addingTimeInterval(Double(i) * 3600), hours: 1,
                         condition: conditions?[i] ?? (v >= 0.05 ? condition : dry), temp: 3,
                         feelsLike: nil, precipChance: 80, precipMM: v, windKMH: nil, cloudPct: cloud)
        }
        return DayPart(id: "p", slot: 1, hours: entries)
    }

    @Test(arguments: [(2.5, "Light rain"), (2.6, "Rain"), (7.5, "Rain"), (7.6, "Heavy rain at times")])
    func rainWordFollowsThePeakRateBand(peak: Double, word: String) {
        let p = part([0.4, peak, 1.0, 0, 0, 0])
        #expect(p.word == word)
        #expect(p.peakRate == peak)
    }

    @Test func snowAndMixedWords() {
        #expect(part([0.5, 1.0, 0, 0, 0, 0], condition: .snow).word == "Snow")
        #expect(part([0.5, 1.0, 0, 0, 0, 0], condition: .mixed).word == "Rain and snow")
        // Snow hours and rain hours in one part: rain and snow, and the icon shows the same.
        let both = part([0.5, 1.0, 0, 0, 0, 0], conditions: [.snow, .rain, .cloudy, .cloudy, .cloudy, .cloudy])
        #expect(both.word == "Rain and snow")
        #expect(both.condition == .mixed)
    }

    @Test(arguments: [(WeatherCondition.clear, "Clear"), (.partly, "Partly cloudy"), (.cloudy, "Cloudy")])
    func dryPartsUseTheSkyWords(condition: WeatherCondition, word: String) {
        #expect(part(Array(repeating: 0, count: 6), dry: condition).word == word)
    }

    @Test func noConditionShowsNoWord() {
        let p = part(Array(repeating: 0, count: 6), dry: nil)
        #expect(p.condition == nil)
        #expect(p.word == nil)
    }

    /// Rain as the most common condition but every hour under 0.1 mm: still a rain word, never "Snow".
    @Test func traceRainIsLightRain() {
        let p = part([0.06, 0.06, 0.06, 0.06, 0, 0])
        #expect(p.condition == .rain)
        #expect(p.word == "Light rain")
    }

    /// The word names the icon's condition: the same SkyLook class the icon draws, for every case above.
    @Test func wordNeverContradictsTheIcon() throws {
        let parts = [part([0.4, 8, 0, 0, 0, 0]), part([0.4, 3, 0, 0, 0, 0]), part([0.4, 1, 0, 0, 0, 0]),
                     part([1, 1, 0, 0, 0, 0], condition: .snow), part([1, 1, 0, 0, 0, 0], condition: .mixed),
                     part(Array(repeating: 0, count: 6), dry: .clear, cloud: 5), part(Array(repeating: 0, count: 6), dry: .partly, cloud: 50),
                     part(Array(repeating: 0, count: 6))]
        func expected(_ look: SkyLook) -> String {
            switch look {
            case .heavyRain: "Heavy rain at times"
            case .rain: "Rain"
            case .lightRain: "Light rain"
            case .snow: "Snow"
            case .mixed: "Rain and snow"
            case .sunny, .mostlySunny: "Clear"
            case .partly: "Partly cloudy"
            case .overcast: "Cloudy"
            case .cloudyBreaks: "Cloudy with sunny breaks"
            }
        }
        for p in parts {
            let c = try #require(p.condition)
            let look = SkyLook.from(c, cloudPct: p.hours.compactMap(\.cloudPct).max(), rate: p.peakRate)
            #expect(p.word == expected(look), "\(look) vs \(p.word ?? "nil")")
        }
    }

    /// The tile and the summary line read the same hours the same way.
    @Test func tileAndSummaryLineAgree() throws {
        for mm in [[0.4, 2.5, 0, 0, 0, 0], [0.4, 2.6, 0, 0, 0, 0], [0.4, 7.6, 1, 0, 0, 0]] {
            let p = part(mm)
            #expect(p.word == DaySummary.kindWords(p.wetHours))
            // The summary sentence over the same 6 hours plus 6 dry ones starts with the same kind.
            let line = try #require(DaySummary.sentence(p.hours + part(Array(repeating: 0, count: 6)).hours.enumerated().map { i, h in
                ForecastHour(time: start.addingTimeInterval(Double(6 + i) * 3600), hours: 1, condition: h.condition, temp: h.temp,
                             feelsLike: nil, precipChance: 10, precipMM: 0, windKMH: nil, cloudPct: h.cloudPct)
            }, unit: .millimetres, timeZone: utc))
            #expect(line.hasPrefix(try #require(p.word) + " "), "\(line)")
        }
    }

    @Test func voiceOverLabelIncludesTheWord() {
        let p = part([0.4, 8, 0, 0, 0, 0])
        let label = NextDayCard.spoken(p, temperature: .celsius, amount: "8.4 mm", fog: [])
        #expect(label.hasPrefix("Morning, Heavy rain at times: "), "\(label)")
        let none = NextDayCard.spoken(part(Array(repeating: 0, count: 6), dry: nil), temperature: .celsius, amount: "Dry", fog: [])
        #expect(none.hasPrefix("Morning: "), "\(none)")
    }
}
