import Foundation
import Testing
@testable import WeatherConsensus

@Suite("Day consensus: what each source says")
struct DaySourceSpreadTests {
    private static func makeDay(
        precipMM: Double? = 10.3,
        bySource: [PlaceForecast.SourceValues]?
    ) -> PlaceForecast.Day {
        PlaceForecast.Day(
            day: 1,
            date: LocalDate("2026-12-11")!,
            high: 5.5,
            low: 1.5,
            precipMM: precipMM,
            precipChance: 80,
            certainty: 85,
            tier: "High",
            weights: [],
            bySource: bySource
        )
    }

    // MARK: Decoding

    @Test func decodesBySourceAndPreservesThroughWithoutCertainty() throws {
        var object = try Fixture.jsonObject()
        var days = object["days"] as! [[String: Any]]
        days[0]["by_source"] = [
            ["id": "ecmwf_ifs", "high": 6.2, "low": 1.8, "precip_mm": 12.4],
            ["id": "gem_seamless", "high": 5.1, "low": NSNull(), "precip_mm": NSNull()],
            ["id": "gfs_seamless", "high": NSNull(), "low": -0.5, "precip_mm": 0.0],
        ]
        object["days"] = days

        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        let list = try #require(forecast.days[0].bySource)
        #expect(list == [
            PlaceForecast.SourceValues(id: "ecmwf_ifs", high: 6.2, low: 1.8, precipMM: 12.4),
            PlaceForecast.SourceValues(id: "gem_seamless", high: 5.1, low: nil, precipMM: nil),
            PlaceForecast.SourceValues(id: "gfs_seamless", high: nil, low: -0.5, precipMM: 0.0),
        ])
        #expect(forecast.days[0].withoutCertainty.bySource == list)
        #expect(forecast.days[1].bySource == nil)
    }

    @Test func oldFilesWithoutBySourceStillDecode() throws {
        let forecast = try Fixture.forecast()
        #expect(forecast.days.count == 14)
        #expect(forecast.days.allSatisfy { $0.bySource == nil })
    }

    @Test func malformedBySourceIsDroppedLeniently() throws {
        var object = try Fixture.jsonObject()
        var days = object["days"] as! [[String: Any]]
        days[0]["by_source"] = "not a list"
        object["days"] = days

        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(forecast.days[0].bySource == nil)
        #expect(forecast.days[0].high == 6.3)
    }

    // MARK: Visibility threshold

    @Test func fewerThanTwoSourcesHidesCard() {
        #expect(DaySourceSpread(day: Self.makeDay(bySource: nil)) == nil)
        #expect(DaySourceSpread(day: Self.makeDay(bySource: [])) == nil)
        #expect(DaySourceSpread(day: Self.makeDay(bySource: [
            .init(id: "ecmwf_ifs", high: 5.0, low: 1.0, precipMM: 3.0),
        ])) == nil)

        let two = DaySourceSpread(day: Self.makeDay(bySource: [
            .init(id: "ecmwf_ifs", high: 5.0, low: 1.0, precipMM: 3.0),
            .init(id: "gfs_seamless", high: 6.0, low: 2.0, precipMM: 0.5),
        ]))
        #expect(two != nil)
    }

    // MARK: Wet count and strip scale

    @Test func wetCountUsesOneMillimetreInclusiveAndStripScaleFloor() throws {
        let sources: [PlaceForecast.SourceValues] = [
            .init(id: "s1", high: 5, low: 3, precipMM: 0.0),
            .init(id: "s2", high: 5, low: 3, precipMM: 0.9),
            .init(id: "s3", high: 5, low: 3, precipMM: 0.99),
            .init(id: "s4", high: 5, low: 3, precipMM: 1.0),
            .init(id: "s5", high: 5, low: 3, precipMM: 1.1),
            .init(id: "s6", high: 5, low: 3, precipMM: 18.0),
        ]
        let spread = try #require(DaySourceSpread(day: Self.makeDay(precipMM: 9.0, bySource: sources)))
        #expect(spread.rainTotal == 6)
        #expect(spread.wetCount == 3)
        #expect(spread.minRainMM == 0.0)
        #expect(spread.maxRainMM == 18.0)
        #expect(spread.rainScaleMaxMM == 18.0)
        #expect(spread.rainFraction(for: 0.0) == 0.0)
        #expect(spread.rainFraction(for: 9.0) == 0.5)
        #expect(spread.rainFraction(for: 18.0) == 1.0)

        let light = try #require(DaySourceSpread(day: Self.makeDay(precipMM: 1.2, bySource: [
            .init(id: "s1", high: 5, low: 3, precipMM: 0.2),
            .init(id: "s2", high: 5, low: 3, precipMM: 2.0),
        ])))
        #expect(light.rainScaleMaxMM == 5.0)
        #expect(light.rainFraction(for: 2.5) == 0.5)
        #expect(light.rainScaleMaxText(unit: .millimetres) == "5\u{00A0}mm")
        #expect(light.rainScaleMaxText(unit: .inches) == "0.20\u{00A0}in")
    }

    // MARK: Frost count

    @Test func frostCountThresholdIsTwoDegreesInclusive() throws {
        let frosty = try #require(DaySourceSpread(day: Self.makeDay(bySource: [
            .init(id: "s1", high: 6, low: 2.1, precipMM: 0),
            .init(id: "s2", high: 6, low: 2.0, precipMM: 0),
            .init(id: "s3", high: 6, low: 1.9, precipMM: 0),
            .init(id: "s4", high: 6, low: 0.0, precipMM: 0),
            .init(id: "s5", high: 6, low: -3.5, precipMM: 0),
        ])))
        #expect(frosty.lowTotal == 5)
        #expect(frosty.frostCount == 4)
        #expect(frosty.showsFrost)
        #expect(frosty.frostLine(unit: .celsius) == "Frost possible: 4 of 5 sources at or below 2\u{00A0}°C")
        #expect(frosty.frostLine(unit: .fahrenheit) == "Frost possible: 4 of 5 sources at or below 35.6\u{00A0}°F")

        let mild = try #require(DaySourceSpread(day: Self.makeDay(bySource: [
            .init(id: "s1", high: 9, low: 2.1, precipMM: 0),
            .init(id: "s2", high: 10, low: 3.5, precipMM: 0),
            .init(id: "s3", high: 11, low: 5.0, precipMM: 0),
        ])))
        #expect(mild.frostCount == 0)
        #expect(!mild.showsFrost)
        #expect(mild.frostLine(unit: .celsius) == nil)
        #expect(mild.frostLine(unit: .fahrenheit) == nil)
    }

    // MARK: Null handling

    @Test func nullValuesAreSkippedInRainAndFrostCounts() throws {
        let mixed = try #require(DaySourceSpread(day: Self.makeDay(precipMM: 4.0, bySource: [
            .init(id: "s1", high: 5, low: 1.0, precipMM: nil),
            .init(id: "s2", high: 6, low: nil, precipMM: 0.4),
            .init(id: "s3", high: nil, low: 2.0, precipMM: 6.0),
            .init(id: "s4", high: 7, low: 4.5, precipMM: nil),
        ])))
        #expect(mixed.rainTotal == 2)
        #expect(mixed.wetCount == 1)
        #expect(mixed.minRainMM == 0.4)
        #expect(mixed.maxRainMM == 6.0)
        #expect(mixed.lowTotal == 3)
        #expect(mixed.frostCount == 2)
        #expect(mixed.rainCountText(unit: .millimetres) == "1 of 2 sources say wet (1\u{00A0}mm or more)")
        #expect(mixed.frostLine(unit: .celsius) == "Frost possible: 2 of 3 sources at or below 2\u{00A0}°C")

        let noRainOrLow = try #require(DaySourceSpread(day: Self.makeDay(precipMM: nil, bySource: [
            .init(id: "s1", high: 5, low: nil, precipMM: nil),
            .init(id: "s2", high: 6, low: nil, precipMM: nil),
        ])))
        #expect(noRainOrLow.rainMarks.isEmpty)
        #expect(noRainOrLow.rainCountText(unit: .millimetres) == nil)
        #expect(noRainOrLow.rainRangeText(unit: .millimetres) == nil)
        #expect(!noRainOrLow.showsFrost)
        #expect(noRainOrLow.frostLine(unit: .celsius) == nil)
    }

    // MARK: Millimetre and inch formatting

    @Test func millimetreAndInchTextAndVoiceOverLabels() throws {
        let nineSources: [PlaceForecast.SourceValues] = [
            .init(id: "ukmo_seamless", high: 5.4, low: 1.2, precipMM: 12.4),
            .init(id: "ecmwf_ifs", high: 5.8, low: 0.6, precipMM: 9.8),
            .init(id: "gem_seamless", high: 4.9, low: -0.4, precipMM: 18.0),
            .init(id: "icon_seamless", high: 6.1, low: 2.0, precipMM: 7.5),
            .init(id: "ecmwf_aifs025_single", high: 5.5, low: 1.8, precipMM: 11.2),
            .init(id: "gfs_seamless", high: 6.4, low: 2.8, precipMM: 4.6),
            .init(id: "jma_seamless", high: 5.2, low: 2.4, precipMM: 2.1),
            .init(id: "cma_grapes_global", high: 6.0, low: 3.1, precipMM: 0.4),
            .init(id: "meteofrance_seamless", high: 5.7, low: 2.6, precipMM: 0.8),
        ]
        let spread = try #require(DaySourceSpread(day: Self.makeDay(precipMM: 10.3, bySource: nineSources)))

        // Metric
        #expect(spread.rainCountText(unit: .millimetres) == "7 of 9 sources say wet (1\u{00A0}mm or more)")
        #expect(spread.rainRangeText(unit: .millimetres) == "0.4 to 18\u{00A0}mm")
        #expect(spread.rainSummaryLine(unit: .millimetres) == "7 of 9 sources say wet (1\u{00A0}mm or more) · 0.4 to 18\u{00A0}mm")
        let mmLabel = spread.rainStripLabel(unit: .millimetres)
        #expect(mmLabel.contains("7 of 9 sources say wet (1\u{00A0}mm or more)"))
        #expect(mmLabel.contains("0.4 to 18\u{00A0}mm"))
        #expect(mmLabel.contains("10.3\u{00A0}mm"))
        #expect(spread.frostLine(unit: .celsius) == "Frost possible: 5 of 9 sources at or below 2\u{00A0}°C")
        #expect(DaySourceSpread.frostNote(unit: .celsius).contains("1.5\u{00A0}m"))
        #expect(DaySourceSpread.frostNote(unit: .celsius).contains("2 to 3\u{00A0}°C"))

        // Imperial
        #expect(spread.rainCountText(unit: .inches) == "7 of 9 sources say wet (0.04\u{00A0}in or more)")
        #expect(spread.rainRangeText(unit: .inches) == "0.02 to 0.71\u{00A0}in")
        #expect(spread.rainSummaryLine(unit: .inches) == "7 of 9 sources say wet (0.04\u{00A0}in or more) · 0.02 to 0.71\u{00A0}in")
        let inLabel = spread.rainStripLabel(unit: .inches)
        #expect(inLabel.contains("7 of 9 sources say wet (0.04\u{00A0}in or more)"))
        #expect(inLabel.contains("0.02 to 0.71\u{00A0}in"))
        #expect(inLabel.contains("0.41\u{00A0}in"))
        #expect(spread.frostLine(unit: .fahrenheit) == "Frost possible: 5 of 9 sources at or below 35.6\u{00A0}°F")
        #expect(DaySourceSpread.frostNote(unit: .fahrenheit).contains("5\u{00A0}ft"))
        #expect(DaySourceSpread.frostNote(unit: .fahrenheit).contains("3.6 to 5.4\u{00A0}°F"))

        // Equal min and max collapses cleanly
        let allDry = try #require(DaySourceSpread(day: Self.makeDay(precipMM: 0.0, bySource: [
            .init(id: "s1", high: 5, low: 3, precipMM: 0.0),
            .init(id: "s2", high: 6, low: 4, precipMM: 0.0),
        ])))
        #expect(allDry.rainRangeText(unit: .millimetres) == "0\u{00A0}mm")
        #expect(allDry.rainRangeText(unit: .inches) == "0\u{00A0}in")
    }

    // MARK: Wording rules, unit spacing and String Catalog

    @Test func wordingRulesUnitSpacingAndCatalogKeys() throws {
        let spread = try #require(DaySourceSpread(day: Self.makeDay(precipMM: 8.2, bySource: [
            .init(id: "ecmwf_ifs", high: 5.8, low: 0.6, precipMM: 0.4),
            .init(id: "gem_seamless", high: 4.9, low: 2.0, precipMM: 18.0),
        ])))
        let samples = [
            DaySourceSpread.rawNumbersNote,
            spread.rainCountText(unit: .millimetres) ?? "",
            spread.rainCountText(unit: .inches) ?? "",
            spread.rainRangeText(unit: .millimetres) ?? "",
            spread.rainRangeText(unit: .inches) ?? "",
            spread.rainScaleMaxText(unit: .millimetres),
            spread.rainScaleMaxText(unit: .inches),
            spread.rainStripLabel(unit: .millimetres),
            spread.rainStripLabel(unit: .inches),
            spread.frostLine(unit: .celsius) ?? "",
            spread.frostLine(unit: .fahrenheit) ?? "",
            DaySourceSpread.frostNote(unit: .celsius),
            DaySourceSpread.frostNote(unit: .fahrenheit),
            DaySourceSpread.sourceRowLabel(name: "ECMWF", item: spread.sources[0], units: .metric),
            DaySourceSpread.sourceRowLabel(name: "ECMWF", item: spread.sources[0], units: UnitChoice(temperature: .fahrenheit, rain: .inches)),
        ]
        for text in samples {
            #expect(UnitSpacingTests.offenders(in: text).isEmpty, "\(text)")
            #expect(!text.localizedCaseInsensitiveContains("beta"), "\(text)")
            #expect(!text.localizedCaseInsensitiveContains("published"), "\(text)")
            #expect(!text.contains("\u{2014}"), "\(text)")
            #expect(!text.contains("--"), "\(text)")
        }

        let catalogURL = URL(filePath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .appending(path: "WeatherConsensus/Localizable.xcstrings")
        let catalog = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: catalogURL)) as? [String: Any])
        let keys = Set(try #require(catalog["strings"] as? [String: Any]).keys)
        for required in [
            "What each source says",
            "These are each source's own numbers before our habit fix, so they can differ from the consensus.",
            "Consensus %@",
            "%lld of 1 source says wet (%@ or more)",
            "%lld of %lld sources say wet (%@ or more)",
            "%@ to %@\u{00A0}%@",
            "No source precipitation values",
            "%@. Range %@. Consensus %@.",
            "%@. Range %@.",
            "Frost possible: %lld of 1 source at or below %@",
            "Frost possible: %lld of %lld sources at or below %@",
            "Models give air temperature at about 1.5\u{00A0}m. On clear, calm nights the ground can be 2 to 3\u{00A0}°C colder, so 2\u{00A0}°C in the air can mean frost on the ground.",
            "Models give air temperature at about 5\u{00A0}ft. On clear, calm nights the ground can be 3.6 to 5.4\u{00A0}°F colder, so 35.6\u{00A0}°F in the air can mean frost on the ground.",
            "Source",
            "%@: high %@, low %@, precipitation %@",
            "High %@ · Low %@ · Precip. %@",
        ] {
            #expect(keys.contains(required), "Missing catalog key: \(required)")
        }
    }
}
