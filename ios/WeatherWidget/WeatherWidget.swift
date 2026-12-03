import AppIntents
import SwiftUI
import WidgetKit

struct PublishedPlace: AppEntity {
    let id: String
    let name: String
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "Saved place"
    static let defaultQuery = PublishedPlaces()

    var displayRepresentation: DisplayRepresentation { DisplayRepresentation(title: "\(name)") }
}

struct PublishedPlaces: EntityQuery {
    func suggestedEntities() async throws -> [PublishedPlace] {
        WidgetPreferences.load().places.compactMap { place in
            place.id.map { PublishedPlace(id: $0, name: place.name) }
        }
    }

    func entities(for identifiers: [String]) async throws -> [PublishedPlace] {
        try await suggestedEntities().filter { identifiers.contains($0.id) }
    }
}

struct ForecastIntent: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "Weather Forecast"
    static let description = IntentDescription("Choose a saved place or follow the place selected in Weather Consensus.")
    @Parameter(title: "Place", description: "Leave empty to follow the app.") var place: PublishedPlace?
}

struct ForecastProvider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> WidgetForecast {
        entry(nil, preferences: .init(), place: .kitimat, context: context, date: .now)
    }

    private func entry(_ forecast: PlaceForecast?, preferences: WidgetPreferences, place: WidgetPlace,
                       context: Context, date: Date) -> WidgetForecast {
        let layout = ForecastLayout.allCases.first { $0.family == context.family } ?? .small
        return WidgetForecast(layout: layout, forecast: forecast, place: place, preferences: preferences, date: date)
    }

    private func selection(_ intent: ForecastIntent, _ preferences: WidgetPreferences) -> WidgetPlace {
        preferences.place(configured: intent.place.map { WidgetPlace(id: $0.id, name: $0.name) })
    }

    func snapshot(for configuration: ForecastIntent, in context: Context) async -> WidgetForecast {
        let prefs = WidgetPreferences.load()
        let place = selection(configuration, prefs)
        let forecast = place.id.flatMap { WidgetPreferences.store?.savedForecast(placeID: $0) }
        return entry(forecast, preferences: prefs, place: place, context: context, date: .now)
    }

    func timeline(for configuration: ForecastIntent, in context: Context) async -> Timeline<WidgetForecast> {
        let prefs = WidgetPreferences.load()
        let place = selection(configuration, prefs)
        var forecast: PlaceForecast?
        if let store = WidgetPreferences.store, let id = place.id {
            let loader = ForecastLoader(store: store, fetch: ForecastLoader.liveFetch())
            forecast = loader.savedForecast(placeID: id)
            if RefreshPolicy.isDue(issuedAt: forecast?.issuedAt, lastAttempt: nil, now: .now) {
                forecast = await loader.load(placeID: id).forecast
            }
        }
        let now = Date()
        let entries = WidgetSchedule.dates(forecast, from: now).map {
            entry(forecast, preferences: prefs, place: place, context: context, date: $0)
        }
        return Timeline(entries: entries, policy: .after(WidgetSchedule.reload(after: now)))
    }
}

@main
struct WeatherWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: WidgetPreferences.kind, intent: ForecastIntent.self, provider: ForecastProvider()) { entry in
            WidgetFace(entry: entry)
                .containerBackground(for: .widget) { WidgetSky(entry: entry) }
                .widgetURL(entry.route?.url)
        }
        .configurationDisplayName("Weather Consensus")
        .description("Weather, forecast age and active Environment Canada alerts for a saved place.")
        .supportedFamilies(ForecastLayout.allCases.map(\.family))
        .contentMarginsDisabled()
    }
}
