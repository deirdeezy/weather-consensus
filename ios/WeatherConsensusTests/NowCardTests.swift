import Foundation
import SwiftUI
import Testing
@testable import WeatherConsensus

private let nbsp = "\u{00A0}"

/// A `now` block with the values of a real observation: Kitimat Forest Ave, 25 Nov 2026 21:00 UTC,
/// as the backend published it from ECCC swob-realtime (docs/JSON_SCHEMA.md example). Real data.
enum NowFixture {
    static let block: [String: Any] = [
        "observed_at": "2026-11-25T21:00:00Z", "fetched_at": "2026-11-25T21:40:21Z",
        "source": "ECCC SWOB real-time (MSC GeoMet swob-realtime)",
        "station": ["network": "ECCC", "id": "1064324", "name": "Kitimat Forest Ave", "distance_km": 2.0],
        "temp": 3.5, "dew_point": 3.5, "humidity": 100, "wind_kmh": 0.5, "wind_dir_deg": 0, "gust_kmh": 2.0,
        "pressure_kpa": 100.22, "pressure_tendency": "rising", "pressure_change_3h_kpa": 0.02, "precip_1h_mm": 0.7,
        "high_so_far": 4.0, "low_so_far": 1.9, "precip_so_far_mm": 8.2, "so_far_since": "2026-11-25T06:00:00Z",
        "so_far_hours": 15,
    ]

    static let observedAt = ISO8601DateFormatter().date(from: "2026-11-25T21:00:00Z")!

    /// The saved real file with `now` set to `block` (or a variation of it).
    static func forecast(now: Any? = block) throws -> PlaceForecast {
        var object = try Fixture.jsonObject()
        object["now"] = now
        return try ForecastDecoder.decode(Fixture.encode(object))
    }

    static func observation(_ changes: [String: Any] = [:]) throws -> StationObservation {
        try #require(try forecast(now: block.merging(changes) { $1 }).now)
    }
}

@Suite("Now block in the file")
struct NowDecodingTests {
    @Test func decodesTheNowBlock() throws {
        let now = try #require(try NowFixture.forecast().now)
        #expect(now.observedAt == NowFixture.observedAt)
        #expect(now.station?.name == "Kitimat Forest Ave")
        #expect(now.station?.distanceKM == 2.0)
        #expect(now.temp == 3.5 && now.dewPoint == 3.5 && now.humidity == 100)
        #expect(now.windKMH == 0.5 && now.windDirDeg == 0 && now.gustKMH == 2.0)
        #expect(now.pressureKPA == 100.22 && now.pressureTendency == "rising")
        #expect(now.precip1hMM == 0.7 && now.precipSoFarMM == 8.2)
        #expect(now.highSoFar == 4.0 && now.lowSoFar == 1.9 && now.soFarHours == 15)
    }

    @Test func placeWithoutAStationHasNoNow() throws {
        #expect(try Fixture.forecast().now == nil)
        #expect(try NowFixture.forecast(now: nil).now == nil)
    }

    /// The reader rule: unknown fields are ignored, at the top, in `now` and in `now.station`.
    @Test func unknownFieldsAreIgnored() throws {
        var block = NowFixture.block
        block["visibility_km"] = 10
        block["station"] = (block["station"] as! [String: Any]).merging(["elevation_m": 106]) { $1 }
        var object = try Fixture.jsonObject()
        object["now"] = block
        object["today"] = ["high": 5]
        object["alerts"] = []
        let forecast = try ForecastDecoder.decode(Fixture.encode(object))
        #expect(forecast.now?.temp == 3.5)
        #expect(forecast.days.count == 14)
    }

    /// A `now` block the app cannot read never costs the forecast.
    @Test func unreadableNowIsDroppedNotFatal() throws {
        for bad: Any in ["warm", 42, [1, 2], ["temp": 3.5], ["observed_at": "yesterday"]] {
            let forecast = try NowFixture.forecast(now: bad)
            #expect(forecast.now == nil)
            #expect(forecast.days.count == 14)
        }
    }

    @Test func oddValuesBecomeDashesNotErrors() throws {
        let now = try NowFixture.observation(["temp": "warm", "humidity": NSNull(), "wind_kmh": [1],
                                              "station": "Kitimat", "pressure_tendency": 3])
        #expect(now.temp == nil && now.humidity == nil && now.windKMH == nil)
        #expect(now.station == nil && now.pressureTendency == nil)
        #expect(now.dewPoint == 3.5)
        #expect(NowText.bigTemperature(now.temp, unit: .celsius) == ValueText.missing)
    }

    @Test func decodesFogHintAndToleratesAbsenceOrBadShape() throws {
        let without = try NowFixture.observation()
        #expect(without.fogHint == nil)

        let obsAt = ISO8601DateFormatter().date(from: "2026-11-25T21:00:00Z")!
        let withHint = try NowFixture.observation([
            "fog_hint": [
                "basis": "station",
                "humidity": 98,
                "spread_c": 0.5,
                "wind_kmh": 2.0,
                "observed_at": "2026-11-25T21:00:00Z",
                "rule": "D2, docs/ALGORITHM.md",
            ]
        ])
        let hint = try #require(withHint.fogHint)
        #expect(hint == StationObservation.FogHint(basis: "station", humidity: 98, spreadC: 0.5, windKMH: 2.0,
                                                   observedAt: obsAt, rule: "D2, docs/ALGORITHM.md"))
        #expect(FogText.possibleFog == "Possible fog")
        #expect(FogText.stationReading(hint, units: .metric) ==
                "Humidity 98%, air and dew point 0.5\(nbsp)°C apart, wind 2\(nbsp)km/h.")
        #expect(FogText.stationReading(hint, units: UnitChoice(temperature: .fahrenheit, rain: .inches,
                                                               wind: .milesPerHour, pressure: .inchesOfMercury)) ==
                "Humidity 98%, air and dew point 0.9\(nbsp)°F apart, wind 1\(nbsp)mph.")
        #expect(UnitSpacingTests.offenders(in: FogText.stationReading(hint, units: .metric)).isEmpty)

        // Malformed fog_hint is ignored without dropping the observation.
        let malformed = try NowFixture.observation(["fog_hint": ["humidity": "high"]])
        #expect(malformed.fogHint == nil && malformed.temp == 3.5)

        // Rain, snow, or mixed condition with a while_falling fog_hint keeps the chip visible and adds the visibility note.
        for condClass in ["rain", "snow", "mixed"] {
            let wet = try NowFixture.observation([
                "condition": [
                    "class": condClass,
                    "falling": true,
                    "phase": condClass,
                    "cloud_pct": 100,
                    "method": "median_v0",
                ],
                "fog_hint": [
                    "basis": "station",
                    "humidity": 98,
                    "spread_c": 0.5,
                    "wind_kmh": 2.0,
                    "observed_at": "2026-11-25T21:00:00Z",
                    "rule": "D2, docs/ALGORITHM.md",
                    "while_falling": true,
                ],
            ])
            let wetHint = try #require(wet.fogHint)
            #expect(wetHint.whileFalling == true)
            #expect(NowCard.showsFogChip(observation: wet, mentions: []) == true)
            #expect(FogText.stationReading(wetHint, units: .metric) ==
                    "Humidity 98%, air and dew point 0.5\(nbsp)°C apart, wind 2\(nbsp)km/h. Rain or snow can also cut visibility.")
            #expect(FogText.spokenNow(hint: wetHint, mentions: [], units: .metric)
                    .contains("Rain or snow can also cut visibility."))
        }
    }
}

@Suite("Now card")
struct NowCardTests {
    private func age(minutes: Double) -> ObservationAge {
        ObservationAge(observedAt: NowFixture.observedAt, now: NowFixture.observedAt.addingTimeInterval(minutes * 60))
    }

    @Test func freshLabelsCountMinutesThenHours() throws {
        let obs = try NowFixture.observation()
        #expect(NowText.label(obs, age: age(minutes: 0.5)) == ["Observed at Kitimat Forest Ave, just now"])
        #expect(NowText.label(obs, age: age(minutes: 40)) == ["Observed at Kitimat Forest Ave, 40\(nbsp)min ago"])
        #expect(NowText.label(obs, age: age(minutes: 59)) == ["Observed at Kitimat Forest Ave, 59\(nbsp)min ago"])
        #expect(NowText.label(obs, age: age(minutes: 61)) == ["Observed at Kitimat Forest Ave, 1\(nbsp)h ago"])
        #expect(NowText.label(obs, age: age(minutes: 180)) == ["Observed at Kitimat Forest Ave, 3\(nbsp)h ago"])
        // A phone clock a little behind the station: never a negative age.
        #expect(NowText.label(obs, age: age(minutes: -5)) == ["Observed at Kitimat Forest Ave, just now"])
    }

    @Test func overThreeHoursDimsAndOverTwelveHides() throws {
        let obs = try NowFixture.observation()
        #expect(age(minutes: 180).state == .fresh)
        #expect(age(minutes: 181).state == .dimmed)
        #expect(age(minutes: 720).state == .dimmed)
        #expect(age(minutes: 721).state == .hidden)
        #expect(NowText.label(obs, age: age(minutes: 5 * 60 + 10)) ==
                ["Observed at Kitimat Forest Ave", "Last observation 5\(nbsp)h ago"])
        #expect(NowText.label(obs, age: age(minutes: 30 * 60)) ==
                ["Observed at Kitimat Forest Ave", "Last observation 30\(nbsp)h ago"])
    }

    @Test func bigTemperatureIsWholeDegreesInTheChosenUnit() {
        #expect(NowText.bigTemperature(3.5, unit: .celsius) == "4")
        #expect(NowText.bigTemperature(3.5, unit: .fahrenheit) == "38")   // 38.3
        #expect(NowText.bigTemperature(-2.4, unit: .celsius) == "\u{2212}2")
        #expect(NowText.bigTemperature(nil, unit: .celsius) == ValueText.missing)
    }

    /// The fixture's station day starts 25 Nov 2026 06:00 UTC: 10 PM on 24 Nov at UTC-8.
    private static let afternoon = ISO8601DateFormatter().date(from: "2026-11-25T21:00:00Z")!   // 1 PM next day
    private static let beforeMidnight = ISO8601DateFormatter().date(from: "2026-11-25T07:30:00Z")!  // 11:30 PM same day

    @Test func soFarUsesThePhonesClock() throws {
        let obs = try NowFixture.observation()
        let pst = try #require(TimeZone(secondsFromGMT: -8 * 3600))
        let us = NowText.soFar(obs, unit: .celsius, now: Self.afternoon, timeZone: pst, locale: Locale(identifier: "en_US"))
        #expect(us == NowText.SoFar(high: "High 4°", low: "Low 2°", since: "So far since 10\u{202F}PM last night",
                                    spoken: "Observed so far since 10\u{202F}PM last night: high 4°, low 2°"))
        let gb = NowText.soFar(obs, unit: .fahrenheit, now: Self.afternoon, timeZone: pst, locale: Locale(identifier: "en_GB"))
        #expect(gb?.since == "So far since 22:00 last night")
        #expect(gb?.high == "High 39°" && gb?.low == "Low 35°")
        // Before midnight the start is the same day: no "last night".
        #expect(NowText.soFar(obs, unit: .celsius, now: Self.beforeMidnight, timeZone: pst,
                              locale: Locale(identifier: "en_US"))?.since == "So far since 10\u{202F}PM")
        // Not an evening start (Tokyo: 3 PM the day before): the time alone.
        let tokyo = try #require(TimeZone(identifier: "Asia/Tokyo"))
        #expect(NowText.soFar(obs, unit: .celsius, now: Self.afternoon, timeZone: tokyo,
                              locale: Locale(identifier: "en_GB"))?.since == "So far since 15:00")
        // No hour of the climate day yet: no so-far row.
        #expect(NowText.soFar(try NowFixture.observation(["high_so_far": NSNull(), "low_so_far": NSNull()]), unit: .celsius, timeZone: .gmt) == nil)
    }

    @Test func precipitationLastHourAndSoFar() throws {
        let obs = try NowFixture.observation()
        let pst = try #require(TimeZone(secondsFromGMT: -8 * 3600))
        #expect(ValueText.precipitation(obs.precip1hMM, in: .millimetres) == "0.7\(nbsp)mm")
        #expect(ValueText.precipitation(obs.precip1hMM, in: .inches) == "0.03\(nbsp)in")
        #expect(NowText.precipSoFarNote(obs, unit: .millimetres, now: Self.afternoon, timeZone: pst,
                                        locale: Locale(identifier: "en_GB")) == "8.2\(nbsp)mm since 22:00 last night")
        #expect(NowText.precipSoFarNote(obs, unit: .inches, now: Self.afternoon, timeZone: pst,
                                        locale: Locale(identifier: "en_GB")) == "0.32\(nbsp)in since 22:00 last night")
        #expect(NowText.precipSoFarNote(obs, unit: .millimetres, now: Self.afternoon, timeZone: pst,
                                        locale: Locale(identifier: "en_US")) == "8.2\(nbsp)mm since 10\u{202F}PM last night")
        #expect(NowText.precipSoFarNote(obs, unit: .millimetres, now: Self.beforeMidnight, timeZone: pst,
                                        locale: Locale(identifier: "en_US")) == "8.2\(nbsp)mm since 10\u{202F}PM")
        #expect(NowText.precipSoFarNote(try NowFixture.observation(["precip_so_far_mm": NSNull()]), unit: .millimetres, timeZone: .gmt) == nil)
    }

    @Test func windInTheChosenUnitWithCompassAndGusts() throws {
        let breezy = try NowFixture.observation(["wind_kmh": 30.0, "wind_dir_deg": 22, "gust_kmh": 50.0])
        #expect(NowText.windValue(breezy, unit: .kilometresPerHour) == "30\(nbsp)km/h")
        #expect(NowText.windValue(breezy, unit: .milesPerHour) == "19\(nbsp)mph")        // 18.6
        #expect(NowText.windNote(breezy, unit: .kilometresPerHour) == "From NNE · gusts 50")
        #expect(NowText.windNote(breezy, unit: .milesPerHour) == "From NNE · gusts 31")  // 31.1
        #expect(NowText.arrowDegrees(breezy, unit: .kilometresPerHour) == 202)
        #expect(NowText.spokenWind(breezy, unit: .kilometresPerHour) ==
                "Wind, 30\(nbsp)km/h, from the north-northeast, gusts 50\(nbsp)km/h")

        // The real 21:00 observation: 0.5 km/h rounds to 1, gust 2 shows.
        let real = try NowFixture.observation()
        #expect(NowText.windValue(real, unit: .kilometresPerHour) == "1\(nbsp)km/h")
        #expect(NowText.windNote(real, unit: .kilometresPerHour) == "From N · gusts 2")
        // In mph the same wind is calm: no direction, gust still shown.
        #expect(NowText.windValue(real, unit: .milesPerHour) == "Calm")
        #expect(NowText.windNote(real, unit: .milesPerHour) == "Gusts 1")
        #expect(NowText.arrowDegrees(real, unit: .milesPerHour) == nil)

        // A gust no higher than the wind is not shown.
        let steady = try NowFixture.observation(["wind_kmh": 20.0, "gust_kmh": 20.4])
        #expect(NowText.windNote(steady, unit: .kilometresPerHour) == "From N")
    }

    @Test func compassPoints() {
        #expect(ValueText.compass(0) == "N")
        #expect(ValueText.compass(11.2) == "N")
        #expect(ValueText.compass(11.3) == "NNE")
        #expect(ValueText.compass(90) == "E")
        #expect(ValueText.compass(225) == "SW")
        #expect(ValueText.compass(348.7) == "NNW")
        #expect(ValueText.compass(349) == "N")
        #expect(ValueText.compass(360) == "N")
        #expect(ValueText.spokenCompass(315) == "northwest")
    }

    @Test func pressureInTheChosenUnitWithTendency() {
        #expect(ValueText.pressure(100.22, in: .kilopascals) == "100.2\(nbsp)kPa")
        #expect(ValueText.pressure(100.22, in: .inchesOfMercury) == "29.59\(nbsp)inHg")   // 29.5949
        #expect(ValueText.pressure(101.325, in: .inchesOfMercury) == "29.92\(nbsp)inHg")  // standard atmosphere
        #expect(ValueText.pressure(nil, in: .kilopascals) == ValueText.missing)
        #expect(NowText.tendency("rising") == "Rising")
        #expect(NowText.tendency("falling") == "Falling")
        #expect(NowText.tendency("steady") == "Steady")
        #expect(NowText.tendency("wobbly") == nil)
        #expect(NowText.tendency(nil) == nil)
        // The arrow (owner, 5 Dec 2026): rising clockwise, falling counter-clockwise, steady and unknown none.
        #expect(PressureTrend("rising")?.clockwise == true)
        #expect(PressureTrend("falling")?.clockwise == false)
        #expect(PressureTrend("steady") == .steady && PressureTrend("steady")?.clockwise == nil)
        #expect(PressureTrend("wobbly") == nil && PressureTrend(nil) == nil)
        // A graphic on glass: drawn on a dark halo, which it keeps 3:1 against on any sky.
        #expect(Palette.pressureArrow.contrast(with: Palette.ink) >= 3)
    }

    @Test func humidityAndDewPoint() {
        #expect(NowText.dewNote(3.5, unit: .celsius) == "Dew point 4°")
        #expect(NowText.dewNote(3.5, unit: .fahrenheit) == "Dew point 38°")
        #expect(NowText.dewNote(nil, unit: .celsius) == nil)
    }

    @Test func sunTimesOnThePhonesClock() throws {
        let rise = try #require(ISO8601DateFormatter().date(from: "2026-11-25T16:20:00Z"))
        let set = try #require(ISO8601DateFormatter().date(from: "2026-11-26T00:24:00Z"))
        let pst = try #require(TimeZone(secondsFromGMT: -8 * 3600))
        let lines = NowText.sun(SolarTimes(kind: .normal(sunrise: rise, sunset: set)), timeZone: pst, locale: Locale(identifier: "en_GB"))
        #expect(lines.map(\.text) == ["8:20", "16:24"])
        #expect(lines.map(\.spoken) == ["Sunrise 8:20", "Sunset 16:24"])
        #expect(NowText.sun(SolarTimes(kind: .alwaysDown), timeZone: .gmt).map(\.text) == ["Sun down all day"])
    }

    @Test func everyNowStringKeepsUnitsJoined() throws {
        let obs = try NowFixture.observation(["wind_kmh": 30.0, "gust_kmh": 50.0])
        let all = UnitChoice(temperature: .fahrenheit, rain: .inches, wind: .milesPerHour, pressure: .inchesOfMercury)
        for units in [UnitChoice.metric, all] {
            var strings = NowText.label(obs, age: age(minutes: 40)) + NowText.label(obs, age: age(minutes: 300))
            strings += [NowText.windValue(obs, unit: units.wind), NowText.spokenWind(obs, unit: units.wind),
                        ValueText.pressure(obs.pressureKPA, in: units.pressure), NowText.spokenPrecip(obs, unit: units.rain, timeZone: .gmt),
                        NowText.spokenTemperature(obs.temp, unit: units.temperature)]
            strings += [NowText.windNote(obs, unit: units.wind), NowText.precipSoFarNote(obs, unit: units.rain, timeZone: .gmt),
                        NowText.dewNote(obs.dewPoint, unit: units.temperature)].compactMap { $0 }
            for text in strings {
                #expect(UnitSpacingTests.offenders(in: text).isEmpty, "\(text)")
                #expect(text.firstMatch(of: /\d[ \t](in|inHg|mph|kPa|km\/h|min|h)\b/) == nil, "\(text)")
            }
        }
    }

    /// Dimmed values (over 3 h old) keep 4.5:1, on the card and on the tiles.
    @Test func dimmedTextKeepsContrast() {
        for background in [Palette.card, Palette.heroPanel] {
            for text in [Palette.white, Palette.textSecondary, Palette.textBody] {
                let dimmed = text.over(background, alpha: NowText.dimOpacity)
                #expect(dimmed.contrast(with: background) >= 4.5, "\(text) on \(background)")
            }
        }
        #expect(Palette.textSecondary.contrast(with: Palette.heroPanel) >= 4.5)
    }
}

@Suite("Now card tiles and reset")
struct NowCardTilesTests {
    @Test func collapsedStartsWithNoTilesAndMoreShowsAllSix() {
        var state = NowTilesState()
        #expect(!state.expanded)
        #expect(state.visibleTiles(wide: false).isEmpty)

        state.toggle()
        #expect(state.expanded)
        #expect(state.visibleTiles(wide: false) == [.lastHour, .wind, .sun, .humidity, .pressure, .moon])

        state.toggle()
        #expect(!state.expanded)
        #expect(state.visibleTiles(wide: false).isEmpty)
    }

    @Test func backgroundThenActiveResetsToCollapsed() {
        var state = NowTilesState()
        state.toggle()
        #expect(state.expanded)

        // A brief interruption without leaving the app keeps the tiles open.
        state.handle(.inactive)
        state.handle(.active)
        #expect(state.expanded)

        // Leaving the app (.background) and returning (.inactive then .active) resets to collapsed.
        state.handle(.background)
        state.handle(.inactive)
        state.handle(.active)
        #expect(!state.expanded)
        #expect(state.visibleTiles(wide: false).isEmpty)

        // Direct .background then .active also resets.
        state.toggle()
        #expect(state.expanded)
        state.handle(.background)
        state.handle(.active)
        #expect(!state.expanded)
    }

    @Test func wideLayoutAlwaysShowsAllSixTiles() {
        let state = NowTilesState()
        #expect(state.visibleTiles(wide: true) == [.lastHour, .wind, .sun, .humidity, .pressure, .moon])
    }

    @Test func headingRemovedAndReadingsStringsAreInStringCatalog() throws {
        let url = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appending(path: "WeatherConsensus/Localizable.xcstrings")
        let catalog = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let keys = Set(try #require(catalog["strings"] as? [String: Any]).keys)
        #expect(!keys.contains("LATEST OBSERVATION"))
        #expect(!keys.contains("Shows precipitation, wind, sun, humidity, pressure and the moon"))
        #expect(!keys.contains("Hides precipitation, wind, sun, humidity, pressure and the moon"))
        for required in ["%@ today", "Forecast", "Forecast, %@", "Forecast wind, Calm",
                         "Forecast wind, %@", "Forecast wind, %@, from the %@",
                         "%lld\u{00A0}h %lld\u{00A0}min", "of daylight", "%@, %@, %@ of daylight"] {
            #expect(keys.contains(required), "Missing String Catalog key: \(required)")
        }
    }
}

@Suite("Feels like (official rules for Canada and the US)")
struct FeelsLikeTests {
    private struct SharedCase: Decodable {
        let us: Bool
        let temp: Double
        let wind_kmh: Double?
        let rh: Double?
        let feels_like: Double
    }

    private struct Zones: Decodable {
        let us: [String]
        let not_us: [String]
    }

    private static func fixture<T: Decodable>(_ path: String, as type: T.Type) throws -> T {
        let url = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appending(path: "tests/fixtures/\(path)")
        return try JSONDecoder().decode(type, from: Data(contentsOf: url))
    }

    @Test func everySharedCaseMatchesThePythonRule() throws {
        let cases = try Self.fixture("feels_like/cases.json", as: [SharedCase].self)
        #expect(cases.count > 300)
        for c in cases {
            let value = try #require(PointHourly.feelsLike(t: c.temp, windKMH: c.wind_kmh, rh: c.rh, us: c.us))
            #expect(abs(value - c.feels_like) < 1e-5, "us \(c.us), \(c.temp) °C")
        }
    }

    @Test func timeZonesInTheUnitedStates() throws {
        let zones = try Self.fixture("region/zones.json", as: Zones.self)
        for zone in zones.us { #expect(PlaceRegion.isUS(zone), "\(zone)") }
        for zone in zones.not_us { #expect(!PlaceRegion.isUS(zone), "\(zone)") }
        #expect(!PlaceRegion.isUS(String?.none))
    }

    @Test func noJumpAtTwentyFiveDegrees() throws {
        let below = try #require(PointHourly.feelsLike(t: 24.9, windKMH: 10, rh: 90))
        let above = try #require(PointHourly.feelsLike(t: 25.0, windKMH: 10, rh: 90))
        #expect(abs(above - below) < 0.5)
    }

    @Test func windChillFormula() {
        // ECCC wind chill formula at −10 °C and 20 km/h: −17.9 (ECCC's chart shows −18).
        #expect(abs(FeelsLike.windChill(temp: -10, windKMH: 20) - (-17.86)) < 0.01)
        #expect(ValueText.shortTemperature(FeelsLike.windChill(temp: -10, windKMH: 20)) == "\u{2212}18°")
        // NWS: "If the temperature is 0°F and the wind is blowing at 15 mph, the wind chill is -19°F."
        #expect(FeelsLike.usWindChill(fahrenheit: 0, mph: 15).rounded() == -19)
    }

    @Test func windChillIsNamedOnlyInItsOfficialRange() throws {
        #expect(FeelsLike.from(temp: 0, windKMH: 5, dewPoint: -3) == .windChill(FeelsLike.windChill(temp: 0, windKMH: 5)))
        #expect(FeelsLike.from(temp: -5, windKMH: nil, dewPoint: -8) == .air(-5))
        // Owner, 30 Nov 2026: 10 °C or below, then faded out by 15 °C.
        #expect(FeelsLike.from(temp: 5, windKMH: 30, dewPoint: 0) == .windChill(FeelsLike.windChill(temp: 5, windKMH: 30)))
        #expect(FeelsLike.from(temp: 15, windKMH: 30, dewPoint: 0) == .air(15))
        let above = try #require(FeelsLike.from(temp: 12, windKMH: 11, dewPoint: -2))
        #expect(above == .eased(above.value))
        #expect(above.value < 12)
        let us = try #require(FeelsLike.from(temp: 5, windKMH: 30, dewPoint: 0, us: true))
        #expect(us == .windChill(us.value))
    }

    @Test func windNeverMakesItWarmer() {
        for half in -80...30 {
            let temp = Double(half) / 2
            for wind in [1.0, 5, 6, 10, 20, 40, 80, 120] {
                for us in [false, true] {
                    let value = FeelsLike.from(temp: temp, windKMH: wind, dewPoint: nil, us: us)?.value
                    #expect(value.map { $0 <= temp } == true)
                }
            }
        }
    }

    @Test func humidexFormula() {
        // ECCC humidex formula at 30 °C with a 15 °C dew point: 34.0.
        #expect(abs(FeelsLike.humidex(temp: 30, dewPoint: 15) - 33.98) < 0.01)
    }

    @Test func humidexAndHeatIndexAreNamedOnlyInTheirOfficialRange() throws {
        let humidex = try #require(FeelsLike.from(temp: 30, windKMH: 10, dewPoint: 15))
        #expect(humidex == .humidex(humidex.value))
        #expect(abs(humidex.value - 33.98) < 0.01)
        let eased = try #require(FeelsLike.from(temp: 18, windKMH: 10, dewPoint: 17))
        #expect(eased == .eased(eased.value))
        #expect(FeelsLike.from(temp: 20, windKMH: 0, dewPoint: 0) == .air(20))
        #expect(FeelsLike.from(temp: 25, windKMH: 0, dewPoint: nil) == .air(25))
        // NWS: "if the air temperature is 96°F and the relative humidity is 65%, the heat index is 121°F".
        #expect(FeelsLike.heatIndex(fahrenheit: 96, humidity: 65).rounded() == 121)
        let us = try #require(FeelsLike.from(temp: 32, windKMH: 5, dewPoint: 24, us: true))
        #expect(us == .heatIndex(us.value))
        // Very dry heat: never cooler than the air.
        #expect(FeelsLike.from(temp: 43, windKMH: 5, dewPoint: 2, us: true) == .air(43))
    }

    @Test func noTemperatureNoFeelsLike() {
        #expect(FeelsLike.from(temp: nil, windKMH: 30, dewPoint: 1) == nil)
        #expect(NowText.feelsValue(nil, unit: .celsius) == ValueText.missing)
        #expect(NowText.feelsNote(nil) == nil)
    }

    @Test func notesAndUnits() {
        #expect(NowText.feelsNote(.windChill(-18)) == "Wind chill")
        #expect(NowText.feelsNote(.humidex(34)) == "Humidex")
        #expect(NowText.feelsNote(.heatIndex(34)) == "Heat index")
        #expect(NowText.feelsNote(.eased(3)) == nil)
        #expect(NowText.feelsNote(.air(3.5)) == "Air temperature")
        #expect(NowText.feelsValue(.windChill(-17.86), unit: .fahrenheit) == "0°")   // −0.15 °F, never "−0"
        #expect(NowText.feelsValue(.humidex(33.98), unit: .celsius) == "34°")
    }

    @Test func feelsLineUnderTheBigNumber() {
        #expect(NowText.feelsLine(.air(3.5), unit: .celsius) == "Feels like 4°")
        #expect(NowText.feelsLine(.windChill(-6.2), unit: .celsius) == "Feels like −6° · wind chill")
        #expect(NowText.feelsLine(.humidex(34), unit: .celsius) == "Feels like 34° · humidex")
        #expect(NowText.feelsLine(.heatIndex(34), unit: .fahrenheit) == "Feels like 93° · heat index")
        #expect(NowText.feelsLine(.eased(3.2), unit: .celsius) == "Feels like 3°")
        #expect(NowText.feelsLine(nil, unit: .celsius) == "Feels like \(ValueText.missing)")
    }
}

/// Review finding 10 (27 Nov 2026): temperature can come from a minute record and pressure from the hourly
/// record before it. The card's age is its oldest value's, and the newer values are named with their own age.
/// Times from the real 26 Nov 2026 01:07 UTC block (docs/JSON_SCHEMA.md): minute 01:07, hourly 01:00.
@Suite("Now card ages when records differ")
struct NowCardMixedAgeTests {
    private static let mixed: [String: Any] = [
        "observed_at": "2026-11-26T01:07:00Z",
        "values_from": ["minute_at": "2026-11-26T01:07:00Z", "hourly_at": "2026-11-26T01:00:00Z",
                        "temp": "minute", "dew_point": "hourly", "humidity": "minute", "wind": "hourly", "gust": "hourly"],
    ]
    private func at(_ text: String) -> Date { ISO8601DateFormatter().date(from: text)! }

    private func lines(_ obs: StationObservation, now: String) -> [String] {
        let age = ObservationAge(observedAt: obs.shownAsOf, now: at(now))
        return NowText.label(obs, age: age) + NowText.newerLine(obs, now: at(now), age: age)
    }

    @Test func labelCountsFromTheOldestValueAndNamesTheNewerOnes() throws {
        let obs = try NowFixture.observation(Self.mixed)
        #expect(obs.observedAt == at("2026-11-26T01:07:00Z"))
        #expect(obs.shownAsOf == at("2026-11-26T01:00:00Z"))
        #expect(lines(obs, now: "2026-11-26T01:40:00Z") ==
                ["Observed at Kitimat Forest Ave, 40\(nbsp)min ago", "Newer: temperature and humidity, 33\(nbsp)min ago"])
        #expect(lines(obs, now: "2026-11-26T01:07:20Z") ==
                ["Observed at Kitimat Forest Ave, 7\(nbsp)min ago", "Newer: temperature and humidity, just now"])
    }

    @Test func dimmingFollowsTheOldestValue() throws {
        // Hourly records stopped at 01:00 while minute records kept coming (a 22:00-style station gap).
        var block = Self.mixed
        block["observed_at"] = "2026-11-26T04:30:00Z"
        block["values_from"] = (Self.mixed["values_from"] as! [String: Any]).merging(["minute_at": "2026-11-26T04:30:00Z"]) { $1 }
        let obs = try NowFixture.observation(block)
        let age = ObservationAge(observedAt: obs.shownAsOf, now: at("2026-11-26T04:35:00Z"))
        #expect(age.state == .dimmed)  // was fresh when the card went by observed_at
        #expect(lines(obs, now: "2026-11-26T04:35:00Z") ==
                ["Observed at Kitimat Forest Ave", "Last observation 3\(nbsp)h ago", "Newer: temperature and humidity, 5\(nbsp)min ago"])
    }

    @Test func oneRecordOrAnOlderBlockGivesOneAge() throws {
        let hourlyOnly = try NowFixture.observation([
            "observed_at": "2026-11-26T01:00:00Z",
            "values_from": ["minute_at": NSNull(), "hourly_at": "2026-11-26T01:00:00Z", "temp": "hourly",
                            "dew_point": "hourly", "humidity": "hourly", "wind": "hourly", "gust": "hourly"]])
        #expect(hourlyOnly.shownAsOf == at("2026-11-26T01:00:00Z"))
        #expect(lines(hourlyOnly, now: "2026-11-26T01:40:00Z") == ["Observed at Kitimat Forest Ave, 40\(nbsp)min ago"])
        let old = try NowFixture.observation()  // no values_from: every value from the hourly record
        #expect(old.shownAsOf == NowFixture.observedAt && old.newerValues == nil)
    }

    @Test func minuteValuesAloneUseTheMinuteTime() throws {
        // Only minute values on the card (everything hourly is missing): its age is the minute record's.
        var block = Self.mixed
        for key in ["dew_point", "wind_kmh", "gust_kmh", "pressure_kpa", "pressure_tendency", "precip_1h_mm",
                    "high_so_far", "low_so_far", "precip_so_far_mm"] { block[key] = NSNull() }
        let obs = try NowFixture.observation(block)
        #expect(obs.shownAsOf == at("2026-11-26T01:07:00Z"))
        #expect(obs.newerValues == nil)
    }

    @Test func hiddenCardHasNoNewerLine() throws {
        let obs = try NowFixture.observation(Self.mixed)
        #expect(lines(obs, now: "2026-11-26T14:00:00Z") ==
                ["Observed at Kitimat Forest Ave", "Last observation 13\(nbsp)h ago"])
    }
}

/// The moon tile's phase, checked against eclipses (an eclipse can only happen at new or full moon).
struct MoonPhaseTests {
    private func at(_ iso: String) -> Date { ISO8601DateFormatter().date(from: iso)! }

    @Test func totalSolarEclipseIsNewMoon() {
        let moon = MoonPhase(date: at("2024-04-08T18:17:00Z"))   // total solar eclipse, North America
        #expect(moon.phase == .new)
        #expect(moon.illuminated < 0.005)
    }

    @Test func totalLunarEclipseIsFullMoon() {
        let moon = MoonPhase(date: at("2025-03-14T06:59:00Z"))   // total lunar eclipse
        #expect(moon.phase == .full)
        #expect(moon.illuminated > 0.995)
    }

    @Test func phasesRunInOrderThroughAMonth() {
        // Starting at the 2024 eclipse new moon, step a day at a time: names only move forward, through all 8.
        let start = at("2024-04-08T18:17:00Z")
        var seen: [MoonPhase.Phase] = []
        for day in 0..<27 {   // the next new moon starts about 27.7 days in (half a 45-degree band early)
            let p = MoonPhase(date: start.addingTimeInterval(Double(day) * 86_400)).phase
            if seen.last != p { seen.append(p) }
        }
        #expect(seen == MoonPhase.Phase.allCases.map { $0 })
        let quarter = MoonPhase(date: start.addingTimeInterval(7.4 * 86_400))
        #expect(quarter.phase == .firstQuarter && abs(quarter.illuminated - 0.5) < 0.1)
    }

    @Test func litTextIsAWholePercent() {
        #expect(MoonPhase(date: at("2025-03-14T06:59:00Z")).litText == "100% lit")
    }
}
