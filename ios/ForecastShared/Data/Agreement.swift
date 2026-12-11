import Foundation

/// Model agreement for an hour, a 3-hour block or a part of the day (to-do #93, #94, owner decision 5 Dec 2026).
///
/// Agreement is the share of the models present whose temperature is within 2 deg C of the published temperature, as a
/// whole percent. It says how closely the models match EACH OTHER, never how right they are: it is not Certainty, it is
/// not scored against any station, and the app never writes it as an accuracy. Same rule as the backend
/// (`agreement()` in `backend/wxc/hourly.py`, `docs/ALGORITHM.md`, "Agreement"): fewer than 3 models gives none.
/// Hours and 3-hour blocks carry the backend's number; a part of the day (Next 24 hours) is counted here from the same
/// hourly values by the same rule, each model's mean over the part's hours.
nonisolated enum Agreement {
    static let withinC = 2.0
    static let minModels = 3

    /// Tiers reuse Certainty's thresholds (High 75% and up, Medium 50 to 74%, Low under 50%).
    static func tier(_ percent: Int) -> CertaintyTier { CertaintyTier(certainty: percent) }

    /// Normalized spread for the 3-circle Consensus strength glyph:
    /// `0` (fully overlapped) at 99% or above, `1` (clearly apart) at 50% or below, linear in between.
    static func circleSpread(percent: Int) -> Double {
        let clamped = min(max(percent, 50), 99)
        return Double(99 - clamped) / Double(99 - 50)
    }

    /// Rounded to 1 decimal like the published values, so the app recounts what the backend counted.
    static func tenth(_ x: Double) -> Double { (x * 10).rounded() / 10 }

    /// Within 2 deg C, with the rounding noise of decimals taken out (20.0 and 18.0 are within; so are 19.1 and 21.1).
    static func isWithin(_ temp: Double, of published: Double) -> Bool {
        ((abs(temp - published)) * 1_000_000).rounded() / 1_000_000 <= withinC
    }

    /// Whole percent of the temperatures within 2 deg C of `published`, capped at 99; nil under 3 models or with no published value.
    static func percent(published: Double?, temps: [Double]) -> Int? {
        guard let published, temps.count >= minModels else { return nil }
        let near = temps.filter { isWithin($0, of: published) }.count
        return PercentCap.cap(Int((100 * Double(near) / Double(temps.count) + 0.5).rounded(.down)))
    }

    /// One model in the list: its values and whether it sits within 2 deg C of the published temperature.
    struct Model: Equatable, Identifiable {
        let id: String
        let label: String
        let temp: Double?
        let precipMM: Double?
        let within: Bool?
    }

    /// What the popup shows.
    struct Detail: Equatable {
        /// "3 PM", "Afternoon": the hour, block or part this is for.
        let title: String
        let percent: Int
        let published: Double?
        /// Our precipitation for the hour, block or part, mm.
        let publishedPrecipMM: Double?
        let models: [Model]

        var tier: CertaintyTier { Agreement.tier(percent) }
        var counted: Int { models.filter { $0.temp != nil }.count }
        var within: Int { models.filter { $0.within == true }.count }
    }

    /// An hour or a block of the strip: the file's own number, with the models' values for the list. Nil without a number.
    static func detail(_ entry: ForecastHour, title: String, sources: [PlaceForecast.Source]) -> Detail? {
        guard let percent = entry.agreement else { return nil }
        let published = entry.temp.map(tenth)
        return Detail(title: title, percent: PercentCap.cap(percent), published: published, publishedPrecipMM: entry.precipMM,
                      models: models(entry.bySource, published: published, sources: sources))
    }

    /// A part of the day (up to 6 hours): each model's mean temperature and total rain over the part, only for a model
    /// with a value in every hour, against the part's published temperature (the mean of its hours).
    static func detail(_ hours: [ForecastHour], title: String, sources: [PlaceForecast.Source]) -> Detail? {
        guard !hours.isEmpty else { return nil }
        let temps = hours.compactMap(\.temp)
        let published = temps.isEmpty ? nil : tenth(temps.reduce(0, +) / Double(temps.count))
        var merged: [String: SourceValue] = [:]
        for id in Set(hours.flatMap { $0.bySource.keys }) {
            let values = hours.compactMap { $0.bySource[id] }
            guard values.count == hours.count else { continue }
            let t = values.compactMap(\.temp)
            let p = values.compactMap(\.precipMM)
            merged[id] = SourceValue(temp: t.count == hours.count ? tenth(t.reduce(0, +) / Double(t.count)) : nil,
                                     precipMM: p.count == hours.count ? tenth(p.reduce(0, +)) : nil)
        }
        let list = models(merged, published: published, sources: sources)
        guard let percent = percent(published: published, temps: list.compactMap(\.temp)) else { return nil }
        let rain = hours.compactMap(\.precipMM)
        return Detail(title: title, percent: percent, published: published,
                      publishedPrecipMM: rain.count == hours.count ? tenth(rain.reduce(0, +)) : nil, models: list)
    }

    /// The listed models in the file's source order (then by id), with the within-2-degree mark.
    static func models(_ values: [String: SourceValue], published: Double?, sources: [PlaceForecast.Source]) -> [Model] {
        let order = Dictionary(uniqueKeysWithValues: sources.enumerated().map { ($1.id, $0) })
        return values.keys
            .sorted { (order[$0] ?? Int.max, $0) < (order[$1] ?? Int.max, $1) }
            .map { id in
                let v = values[id]
                let within = v?.temp.flatMap { t in published.map { isWithin(t, of: $0) } }
                return Model(id: id, label: shortName(sources.first { $0.id == id }?.label ?? id),
                             temp: v?.temp, precipMM: v?.precipMM, within: within)
            }
    }

    /// The name without a bracketed note ("ECCC GEM (HRDPS near term)" is "ECCC GEM"), so it fits one line in the list.
    static func shortName(_ label: String) -> String {
        label.components(separatedBy: " (").first.map { $0.trimmingCharacters(in: .whitespaces) } ?? label
    }

    /// Which plain line goes under the title: the tier decides how it reads.
    enum Verdict: Equatable { case close, partly, disagree }

    static func verdict(_ percent: Int) -> Verdict {
        switch tier(percent) {
        case .high: .close
        case .medium: .partly
        case .low: .disagree
        }
    }

    /// "7 of 9 sources within 2° of our number. Sources agree closely." The count is left out when the list is empty.
    static func line(_ detail: Detail, unit: TemperatureUnit) -> String {
        let verdict: String = switch Agreement.verdict(detail.percent) {
        case .close: String(localized: "Sources agree closely.", comment: "Consensus strength popup: 75% or more of the sources are within 2 degrees")
        case .partly: String(localized: "Sources agree in part, so some change is possible.", comment: "Consensus strength popup: 50 to 74% of the sources are within 2 degrees")
        case .disagree: String(localized: "Sources disagree, so expect changes.", comment: "Consensus strength popup: under 50% of the sources are within 2 degrees")
        }
        guard detail.counted >= minModels else { return verdict }
        return String(localized: "\(detail.within) of \(detail.counted) sources within \(threshold(unit)) of our number. \(verdict)",
                      comment: "Consensus strength popup: how many sources are within the distance, then a plain verdict. Values: count, total, '2°C' or '3.6°F', verdict sentence")
    }

    /// 2 deg C, or 3.6 deg F (the same distance), derived from `withinC`.
    static func threshold(_ unit: TemperatureUnit) -> String {
        let value = unit == .celsius ? withinC : tenth(withinC * 9 / 5)
        let symbol = unit == .celsius ? "°C" : "°F"
        return "\(value.formatted(.number.precision(.fractionLength(0...1))))\(ValueText.nbsp)\(symbol)"
    }

    /// VoiceOver for the badge: "Consensus strength 78 percent, high".
    static func spoken(_ percent: Int) -> String {
        String(localized: "Consensus strength \(percent) percent, \(ValueText.tier(tier(percent)).lowercased())",
               comment: "VoiceOver, hour or day-part badge: Consensus strength percent and its tier (high, medium, low)")
    }
}
