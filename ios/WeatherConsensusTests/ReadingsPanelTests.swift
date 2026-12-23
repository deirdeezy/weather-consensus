import Foundation
import SwiftUI
import Testing
@testable import WeatherConsensus

private let nbsp = "\u{00A0}"

@Suite("Readings panel logic")
struct ReadingsPanelTests {
    private static func date(_ iso: String) -> Date {
        ISO8601DateFormatter().date(from: iso)!
    }

    private static let pst = TimeZone(secondsFromGMT: -8 * 3600)!

    @Test func waterFractionAtKeyAmounts() {
        #expect(ReadingsText.waterFraction(nil) == 0)
        #expect(ReadingsText.waterFraction(0) == 0)
        #expect(ReadingsText.waterFraction(-1) == 0)
        #expect(abs(ReadingsText.waterFraction(0.8) - sqrt(0.08)) < 1e-9)
        #expect(ReadingsText.waterFraction(10) == 1)
        #expect(ReadingsText.waterFraction(50) == 1)
    }

    @Test func splitSeparatesNumberAndUnitFromValueText() {
        let rainMM = ReadingsText.split(ValueText.precipitation(0.8, in: .millimetres))
        #expect(rainMM.value == "0.8" && rainMM.unit == "mm")

        let rainIn = ReadingsText.split(ValueText.precipitation(0.05, in: .inches))
        #expect(rainIn.value == "<0.01" && rainIn.unit == "in")

        let windMph = ReadingsText.split(ValueText.wind(30, in: .milesPerHour))
        #expect(windMph.value == "19" && windMph.unit == "mph")

        let presInHg = ReadingsText.split(ValueText.pressure(101.325, in: .inchesOfMercury))
        #expect(presInHg.value == "29.92" && presInHg.unit == "inHg")

        let missing = ReadingsText.split(ValueText.missing)
        #expect(missing.value == ValueText.missing && missing.unit == nil)
    }

    @Test func precipFactTodayVersusSince() throws {
        // Station day started yesterday at 10 PM PST (2026-11-25T06:00Z = 2026-11-24 22:00 PST).
        // At 1 PM PST on 25 Nov, show "today".
        let obs = try NowFixture.observation(["precip_so_far_mm": 4.8, "so_far_since": "2026-11-25T06:00:00Z"])
        let afternoon = Self.date("2026-11-25T21:00:00Z")
        #expect(ReadingsText.precipFact(obs, unit: .millimetres, now: afternoon, timeZone: Self.pst,
                                        locale: Locale(identifier: "en_US")) == "4.8\(nbsp)mm today")
        #expect(ReadingsText.precipFact(obs, unit: .inches, now: afternoon, timeZone: Self.pst,
                                        locale: Locale(identifier: "en_US")) == "0.19\(nbsp)in today")

        // When soFarSince falls on today's local date at or after 12:00 (station day just restarted at 10 PM PST),
        // show "since <time>".
        let lateEvening = Self.date("2026-11-25T07:30:00Z") // 2026-11-24 23:30 PST; soFarSince is 2026-11-24 22:00 PST
        let restarted = try NowFixture.observation(["precip_so_far_mm": 0.2, "so_far_since": "2026-11-25T06:00:00Z"])
        #expect(ReadingsText.precipFact(restarted, unit: .millimetres, now: lateEvening, timeZone: Self.pst,
                                        locale: Locale(identifier: "en_US")) == "0.2\(nbsp)mm since 10\u{202F}PM")
        #expect(ReadingsText.precipFact(restarted, unit: .millimetres, now: lateEvening, timeZone: Self.pst,
                                        locale: Locale(identifier: "en_GB")) == "0.2\(nbsp)mm since 22:00")

        // Exact noon boundary: 12:00 local uses "since"; 11:59 local uses "today".
        let noon = try NowFixture.observation(["precip_so_far_mm": 0.2, "so_far_since": "2026-11-25T20:00:00Z"]) // 12:00 PST
        #expect(ReadingsText.precipFact(noon, unit: .millimetres, now: afternoon, timeZone: Self.pst,
                                        locale: Locale(identifier: "en_GB")) == "0.2\(nbsp)mm since 12:00")
        let beforeNoon = try NowFixture.observation(["precip_so_far_mm": 0.2, "so_far_since": "2026-11-25T19:59:00Z"]) // 11:59 PST
        #expect(ReadingsText.precipFact(beforeNoon, unit: .millimetres, now: afternoon, timeZone: Self.pst,
                                        locale: Locale(identifier: "en_GB")) == "0.2\(nbsp)mm today")

        // Missing total -> no fact.
        let missing = try NowFixture.observation(["precip_so_far_mm": NSNull()])
        #expect(ReadingsText.precipFact(missing, unit: .millimetres, now: afternoon, timeZone: Self.pst) == nil)
    }

    @Test func stationWindCalmGustsForecastFallbackAndMissing() throws {
        // Station wind with gusts exceeding wind.
        let breezy = try NowFixture.observation(["wind_kmh": 18.0, "wind_dir_deg": 22, "gust_kmh": 25.0])
        let w1 = ReadingsText.wind(breezy, hour: nil, unit: .kilometresPerHour)
        #expect(w1.value == "18" && w1.unit == "km/h")
        #expect(w1.fact == "NNE · gusts 25")
        #expect(w1.arrowDegrees == 202)
        #expect(!w1.isForecast)
        #expect(w1.spoken == NowText.spokenWind(breezy, unit: .kilometresPerHour))

        // Station wind without gusts exceeding wind.
        let steady = try NowFixture.observation(["wind_kmh": 18.0, "wind_dir_deg": 22, "gust_kmh": 18.3])
        let wSteady = ReadingsText.wind(steady, hour: nil, unit: .kilometresPerHour)
        #expect(wSteady.fact == "NNE")

        // Station wind calm: "Calm", no unit, no arrow, no fact.
        let calm = try NowFixture.observation(["wind_kmh": 0.2, "wind_dir_deg": 45, "gust_kmh": NSNull()])
        let wCalm = ReadingsText.wind(calm, hour: nil, unit: .kilometresPerHour)
        #expect(wCalm.value == "Calm" && wCalm.unit == nil && wCalm.fact == nil && wCalm.arrowDegrees == nil)
        #expect(!wCalm.isForecast)

        // Station wind missing, forecast hour present -> "Forecast, NE", arrow points SW (225), spoken starts with Forecast wind.
        let noWind = try NowFixture.observation(["wind_kmh": NSNull(), "wind_dir_deg": NSNull(), "gust_kmh": NSNull()])
        let hourNE = ForecastHour(time: NowFixture.observedAt, hours: 1, condition: .cloudy, temp: 3,
                                  feelsLike: 3, precipChance: 20, precipMM: 0, windKMH: 3.0, windDirDeg: 45)
        let wForecast = ReadingsText.wind(noWind, hour: hourNE, unit: .kilometresPerHour)
        #expect(wForecast.value == "3" && wForecast.unit == "km/h")
        #expect(wForecast.fact == "Forecast, NE")
        #expect(wForecast.arrowDegrees == 225)
        #expect(wForecast.isForecast)
        #expect(wForecast.spoken.contains("Forecast"))
        #expect(wForecast.spoken == "Forecast wind, 3\(nbsp)km/h, from the northeast")

        // Station wind missing, forecast hour calm -> "Calm", fact "Forecast", no arrow, spoken has Forecast.
        let hourCalm = ForecastHour(time: NowFixture.observedAt, hours: 1, condition: .cloudy, temp: 3,
                                    feelsLike: 3, precipChance: 20, precipMM: 0, windKMH: 0.2, windDirDeg: 45)
        let wForecastCalm = ReadingsText.wind(noWind, hour: hourCalm, unit: .kilometresPerHour)
        #expect(wForecastCalm.value == "Calm" && wForecastCalm.unit == nil && wForecastCalm.fact == "Forecast")
        #expect(wForecastCalm.arrowDegrees == nil && wForecastCalm.isForecast)
        #expect(wForecastCalm.spoken.contains("Forecast"))

        // Station wind missing, forecast hour has no direction -> fact "Forecast", no arrow, spoken has Forecast.
        let hourNoDir = ForecastHour(time: NowFixture.observedAt, hours: 1, condition: .cloudy, temp: 3,
                                     feelsLike: 3, precipChance: 20, precipMM: 0, windKMH: 12.0, windDirDeg: nil)
        let wForecastNoDir = ReadingsText.wind(noWind, hour: hourNoDir, unit: .kilometresPerHour)
        #expect(wForecastNoDir.value == "12" && wForecastNoDir.unit == "km/h" && wForecastNoDir.fact == "Forecast")
        #expect(wForecastNoDir.arrowDegrees == nil && wForecastNoDir.isForecast)
        #expect(wForecastNoDir.spoken.contains("Forecast"))

        // Both missing -> missing dash, no unit, no arrow, no fact.
        let wMissing = ReadingsText.wind(noWind, hour: nil, unit: .kilometresPerHour)
        #expect(wMissing.value == ValueText.missing && wMissing.unit == nil && wMissing.fact == nil && wMissing.arrowDegrees == nil)
        #expect(!wMissing.isForecast)
    }

    @Test func hourlySeriesDecodesWindDirection() throws {
        let forecast = try BetaFixture.forecast()
        let first = try #require(forecast.hourly?.entries.first)
        #expect(first.windDirDeg == 171)
    }

    @Test func pressureFractionAndTrend() {
        #expect(ReadingsText.pressureFraction(nil) == nil)
        #expect(ReadingsText.pressureFraction(95.0) == 0)
        #expect(ReadingsText.pressureFraction(98.0) == 0)
        #expect(abs((ReadingsText.pressureFraction(101.0) ?? -1) - 0.5) < 1e-9)
        #expect(ReadingsText.pressureFraction(104.0) == 1)
        #expect(ReadingsText.pressureFraction(106.0) == 1)

        #expect(ReadingsText.pressureTrend("rising") == .rising)
        #expect(ReadingsText.pressureTrend("falling") == .falling)
        #expect(ReadingsText.pressureTrend("steady") == .steady)
        #expect(ReadingsText.pressureTrend("unknown") == nil)
        #expect(ReadingsText.pressureTrend(nil) == nil)
    }

    @Test func dayLengthText() {
        let rise = Self.date("2026-12-21T17:51:00Z")
        let set = Self.date("2026-12-22T01:13:00Z") // 7 h 22 min later
        let normal = SolarTimes(kind: .normal(sunrise: rise, sunset: set))
        #expect(ReadingsText.dayLength(normal) == "7\(nbsp)h 22\(nbsp)min")

        let exactHours = SolarTimes(kind: .normal(sunrise: rise, sunset: rise.addingTimeInterval(12 * 3600)))
        #expect(ReadingsText.dayLength(exactHours) == "12\(nbsp)h")

        let shortDay = SolarTimes(kind: .normal(sunrise: rise, sunset: rise.addingTimeInterval(45 * 60)))
        #expect(ReadingsText.dayLength(shortDay) == "45\(nbsp)min")

        #expect(ReadingsText.dayLength(SolarTimes(kind: .alwaysUp)) == nil)
        #expect(ReadingsText.dayLength(SolarTimes(kind: .alwaysDown)) == nil)
    }

    @Test func sunPositionByDayAfterSunsetBeforeSunriseAndPolar() {
        let rise = Self.date("2026-12-21T17:51:00Z")
        let set = Self.date("2026-12-22T01:13:00Z")
        let solar = SolarTimes(kind: .normal(sunrise: rise, sunset: set))

        // Before sunrise
        #expect(ReadingsText.sunPosition(solar, now: rise.addingTimeInterval(-3600)) == .beforeSunrise)

        // By day (midday = 0.5)
        let midday = rise.addingTimeInterval(set.timeIntervalSince(rise) / 2)
        if case let .day(progress) = ReadingsText.sunPosition(solar, now: midday) {
            #expect(abs(progress - 0.5) < 1e-6)
        } else {
            Issue.record("Expected .day position at midday")
        }

        // At exact sunrise -> .day(progress: 0)
        #expect(ReadingsText.sunPosition(solar, now: rise) == .day(progress: 0))

        // After sunset (and at exact sunset)
        #expect(ReadingsText.sunPosition(solar, now: set) == .afterSunset)
        #expect(ReadingsText.sunPosition(solar, now: set.addingTimeInterval(7200)) == .afterSunset)

        // Polar
        #expect(ReadingsText.sunPosition(SolarTimes(kind: .alwaysUp), now: midday) == .alwaysUp)
        #expect(ReadingsText.sunPosition(SolarTimes(kind: .alwaysDown), now: midday) == .alwaysDown)
    }

    @Test func moonLitSideForWaxingAndWaning() {
        func light(_ moon: MoonPhase, _ x: Double) -> Double {
            TurningMoon.sunlight(x: x, z: (1 - x * x).squareRoot(), elongation: moon.elongation)
        }
        let newMoon = Self.date("2024-04-08T18:17:00Z")
        // Waxing phases (days 3, 7.4 first quarter, 11): lit on the right in northern hemisphere.
        for days in [3.0, 7.4, 11.0] {
            let moon = MoonPhase(date: newMoon.addingTimeInterval(days * 86_400))
            #expect(light(moon, 0.95) == 1 && light(moon, -0.95) == 0, "Expected right at +\(days)d (\(moon.phase))")
        }
        // Waning phases (days 18, 22.1 last quarter, 26): lit on the left in northern hemisphere.
        for days in [18.0, 22.1, 26.0] {
            let moon = MoonPhase(date: newMoon.addingTimeInterval(days * 86_400))
            #expect(light(moon, -0.95) == 1 && light(moon, 0.95) == 0, "Expected left at +\(days)d (\(moon.phase))")
        }
    }

    @Test func readingsStringsKeepUnitsJoined() throws {
        let obs = try NowFixture.observation(["wind_kmh": 18.0, "wind_dir_deg": 22, "gust_kmh": 25.0,
                                              "precip_so_far_mm": 4.8, "so_far_since": "2026-11-25T06:00:00Z"])
        let noWind = try NowFixture.observation(["wind_kmh": NSNull(), "wind_dir_deg": NSNull()])
        let hour = ForecastHour(time: NowFixture.observedAt, hours: 1, condition: .cloudy, temp: 3,
                                feelsLike: 3, precipChance: 0, precipMM: 0, windKMH: 8.0, windDirDeg: 45)
        let rise = Self.date("2026-12-21T17:51:00Z")
        let set = Self.date("2026-12-22T01:13:00Z")
        let solar = SolarTimes(kind: .normal(sunrise: rise, sunset: set))
        let allUnits = [
            UnitChoice.metric,
            UnitChoice(temperature: .fahrenheit, rain: .inches, wind: .milesPerHour, pressure: .inchesOfMercury),
        ]
        for units in allUnits {
            let texts: [String] = [
                ReadingsText.precipFact(obs, unit: units.rain, now: Self.date("2026-11-25T21:00:00Z"), timeZone: Self.pst),
                ReadingsText.precipFact(obs, unit: units.rain, now: Self.date("2026-11-25T07:30:00Z"), timeZone: Self.pst),
                ReadingsText.wind(obs, hour: nil, unit: units.wind).fact,
                ReadingsText.wind(obs, hour: nil, unit: units.wind).spoken,
                ReadingsText.wind(noWind, hour: hour, unit: units.wind).fact,
                ReadingsText.wind(noWind, hour: hour, unit: units.wind).spoken,
                ReadingsText.dayLength(solar),
                ReadingsText.spokenSun(solar, timeZone: Self.pst),
                ReadingsText.spokenHumidity(obs, unit: units.temperature),
                ReadingsText.spokenPressure(obs, unit: units.pressure),
            ].compactMap { $0 }
            for text in texts {
                #expect(UnitSpacingTests.offenders(in: text).isEmpty, "\(text)")
                #expect(text.firstMatch(of: /\d[ \t](in|inHg|mph|kPa|km\/h|min|h)\b/) == nil, "\(text)")
            }
        }
    }

    @Test func wideWidthsRespectMaxSunWidthAndMinimumRoom() {
        let wide1140 = ReadingsText.wideWidths(totalWidth: 1140)
        #expect(wide1140.sunMoon == 500)
        #expect(wide1140.instruments == CGFloat(626)) // 1140 - 14 - 500

        let mac852 = ReadingsText.wideWidths(totalWidth: 852)
        #expect(mac852.sunMoon <= 500)
        #expect(mac852.instruments + 14 + mac852.sunMoon == 852)
        #expect(mac852.instruments >= 400)
        #expect(mac852.sunMoon >= 360)

        let mac820 = ReadingsText.wideWidths(totalWidth: 820)
        #expect(mac820.sunMoon <= 500)
        #expect(mac820.instruments + 14 + mac820.sunMoon == 820)
        #expect(mac820.instruments >= 390)
        #expect(mac820.sunMoon >= 360)
    }

    @Test func snowAloneIsInCentimetresAndAnyRainKeepsMillimetres() throws {
        func hour(_ mm: Double, _ temp: Double, _ humidity: Double) -> [String: Any] {
            ["pcpn_amt_pst1hr": mm, "air_temp": temp, "rel_hum": humidity]
        }
        // The same cases as tests/test_snow_fell.py.
        let snow = try #require(PointNow.fellAsSnow([hour(2.8, -3.1, 97), hour(1.0, -2.0, 95), hour(0, 1.5, 80)]))
        #expect(abs(snow - 3.8) < 0.0001)
        let near = try #require(PointNow.fellAsSnow([hour(2.0, 0.3, 97)]))
        #expect(near > 1.6 && near < 1.9)
        #expect(PointNow.fellAsSnow([hour(2.8, -3.1, 97), hour(0.4, 3.0, 95)]) == nil)
        #expect(PointNow.fellAsSnow([hour(2.8, 1.0, 97)]) == nil)
        #expect(ReadingsText.amount(2.8, snowCM: 2.8, unit: .millimetres) == "≈3\u{00A0}cm")
        #expect(ReadingsText.amount(0, snowCM: 0, unit: .millimetres) == "0\u{00A0}cm")
        #expect(ReadingsText.amount(2.8, snowCM: nil, unit: .millimetres) == "2.8\u{00A0}mm")
    }
}
