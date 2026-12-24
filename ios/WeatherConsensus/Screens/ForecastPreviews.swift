#if DEBUG
import SwiftUI

/// Sample data only. Start with a bundled file and replace weather, source highs
/// and the warning locally. Nothing is sent to a service or written to the live store.
struct ForecastSample: Hashable {
    let night: Bool
    let rain: Bool
    let wide: Bool
    static let all = [false, true].flatMap { wide in
        [false, true].flatMap { night in
            [false, true].map { ForecastSample(night: night, rain: $0, wide: wide) }
        }
    }
    var clock: Date { night ? PreviewClock.beta : PreviewClock.betaMidday }
    var size: CGSize { wide ? CGSize(width: 1320, height: 860) : CGSize(width: 390, height: 844) }

    /// `sky` replaces the plain sample weather, for example "snow".
    @MainActor func model(sky: String? = nil) -> ForecastScreenModel {
        typealias Object = [String: Any]
        func fixture(_ name: String) -> Object {
            let url = Bundle.main.url(forResource: name, withExtension: "json")!
            return try! JSONSerialization.jsonObject(with: Data(contentsOf: url)) as! Object
        }
        var sample = fixture("preview-beta-kitimat-2026-11-28T0557Z")
        let timestamp = ISO8601DateFormatter().string(from: clock)
        sample["issued_at"] = timestamp
        sample["fresh_data_at"] = timestamp
        var now = sample["now"] as! Object
        now["observed_at"] = timestamp
        now["values_from"] = nil
        now["condition"] = ["class": sky ?? (rain ? "rain" : "cloudy")]
        now["precip_1h_mm"] = rain ? 8.0 : 0.0
        now["temp"] = rain ? 4.0 : -1.0
        sample["now"] = now
        var hours = sample["hourly"] as! Object
        let count = (hours["time"] as! [String]).count
        hours["condition"] = Array(repeating: sky ?? (rain ? "rain" : "cloudy"), count: count)
        hours["precip_mm"] = Array(repeating: rain ? 8.0 : sky == "snow" ? 1.2 : 0.0, count: count)
        hours["precip_chance"] = Array(repeating: rain || sky == "snow" ? 95 : 0, count: count)
        hours["agreement"] = (0..<count).map { [87, 65, 42, 83][$0 % 4] }
        sample["hourly"] = hours
        var days = sample["days"] as! [Object]
        for index in days.indices {
            let weights = days[index]["weights"] as! [Object]
            let high = days[index]["high"] as! Double
            let values = weights.indices.map { i in
                (rain ? 5.5 : 1.4) * sin(1.6 * Double(i)) + (i == 0 ? 2.0 : 0)
            }
            let shares = weights.map { $0["weight"] as! Double }
            let offset = zip(values, shares).map(*).reduce(0, +) / shares.reduce(0, +)
            days[index]["high_by_source"] = weights.enumerated().map { i, item in
                var row = item
                row["high"] = high + values[i] - offset
                return row
            }
            days[index]["certainty"] = rain ? 46 : 86
            days[index]["tier"] = rain ? "Low" : "High"
        }
        sample["days"] = days
        if rain {
            var alerts = fixture("preview-sample-alerts-kitimat-2026-11-30")["alerts"] as! Object
            alerts["checked_at"] = timestamp
            alerts["file_sent_at"] = timestamp
            alerts["events"] = [["description": String(localized: "SAMPLE • Rainfall warning"), "type": "warning",
                                 "colour": "orange", "issued_at": timestamp,
                                 "expires_at": ISO8601DateFormatter().string(from: clock + 3600)]]
            sample["alerts"] = alerts
        }
        let data = try! JSONSerialization.data(withJSONObject: sample)
        let forecast = try! ForecastDecoder.decode(data)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "SampleForecasts"))
        // Keep the sample current for the automatic refresh check, even months later.
        let model = ForecastScreenModel(placeID: forecast.place.id,
                                        loader: ForecastLoader(store: store) { _ in data },
                                        clock: { forecast.issuedAt })
        model.adoptWidgetCopy(forecast)
        return model
    }

    @MainActor @ViewBuilder func screen(consensus: Bool) -> some View {
        let model = self.model()
        VStack(spacing: 0) {
            Text("Sample", comment: "Marks invented weather values in design previews")
                .font(.inter(14, .bold))
            #if os(macOS)
            if wide {
                MacWindowContent(session: MacForecastSession(model: model),
                                 page: .constant(consensus ? .consensus : .weather))
            } else if consensus {
                ConsensusScreen(model: model)
            } else {
                WeatherScreen(model: model)
            }
            #else
            if consensus { ConsensusScreen(model: model) }
            else { WeatherScreen(model: model) }
            #endif
        }
        .environment(\.nowOverride, clock)
        .frame(width: size.width, height: size.height)
        .preferredColorScheme(night ? .dark : .light)
    }
}

#Preview("Sample Weather and masthead", arguments: ForecastSample.all) { sample in
    sample.screen(consensus: false)
}

#Preview("Sample Consensus, source waves and weights", arguments: ForecastSample.all) { sample in
    sample.screen(consensus: true)
}

#Preview("Sample opened day", arguments: ForecastSample.all) { sample in
    let forecast = sample.model().forecast!
    let day = forecast.upcomingDays(at: sample.clock).first!
    ScrollView {
        Text("Sample")
        DayPanel(day: day, names: SourceNames(forecast), place: forecast.place)
    }
    .forecastSurface(CedarSkyTheme(night: sample.night), sky: SkyStyle.current(for: forecast, now: sample.clock))
    .frame(width: sample.size.width, height: sample.size.height)
}
#endif
