import SwiftUI

struct PlaceBrowser: View {
    let model: ForecastScreenModel
    let places: PlaceSelection
    let openWeather: () -> Void
    @State private var query: String
    @FocusState private var editing: Bool

    init(model: ForecastScreenModel, places: PlaceSelection, openWeather: @escaping () -> Void, query: String = "") {
        self.model = model
        self.places = places
        self.openWeather = openWeather
        _query = State(initialValue: query)
    }

    var body: some View {
        SkyPage(model: model) {
            SectionCard(title: String(localized: "Find a place")) {
                BetaPill()
                HStack {
                    Image(systemName: "magnifyingglass")
                    TextField("Town or city", text: $query,
                              prompt: Text("Town or city").foregroundStyle(Color(Palette.textSecondary)))
                        .focused($editing).submitLabel(.search)
                        .onSubmit { Task { await places.searchTowns(query) } }
                        .onChange(of: query) { places.clearSearch() }
                }
                .padding(12)
                .background(Color(Palette.detail), in: RoundedRectangle(cornerRadius: 12))
                .foregroundStyle(.white)
                let local = places.catalogue.filter { query.isEmpty || $0.name.localizedCaseInsensitiveContains(query) }
                ForEach(local, id: \.placeID) { item in row(item) }
                if !query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    Button { editing = false; Task { await places.searchTowns(query) } } label: {
                        Label("Search Apple Maps", systemImage: "map")
                    }
                    .frame(minHeight: 44)
                }
                if let message = places.searchNote { Paragraph(text: message) }
                ForEach(places.towns.indices, id: \.self) { index in row(places.towns[index]) }
                if let message = places.catalogueNote { Paragraph(text: message) }
            }
        } right: {
            SectionCard(title: String(localized: "Location")) {
                Paragraph(text: String(localized: "For a town outside the catalogue or your current location, Open-Meteo receives an area rounded to about 1 km."))
                Button { places.requestFix(onSelection: openWeather) } label: {
                    Label("Use current location", systemImage: "location")
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                }
                Toggle("Follow me", isOn: Binding(get: { places.following }, set: {
                    places.setFollowing($0, onSelection: openWeather)
                }))
                    .frame(minHeight: 44)
                Paragraph(text: String(localized: "Follow me checks your area when you open or return to the app."))
                if let message = places.locationNote { Paragraph(text: message) }
            }
            SectionCard(title: String(localized: "Selected forecast")) {
                Button(action: openWeather) {
                    Label(places.choice.name, systemImage: "chevron.forward")
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                }
            }
        }
        .task { await places.loadCatalogue() }
        .tint(Color(Palette.link))
    }

    private func row(_ item: ForecastChoice) -> some View {
        Button {
            editing = false
            places.select(item)
            openWeather()
        } label: {
            HStack {
                Text(verbatim: item.name).font(.inter(16, .semibold, relativeTo: .body))
                Spacer()
                Image(systemName: item == places.choice ? "checkmark" : "chevron.right")
            }
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
    }
}

struct PlainForecastCard: View {
    let forecast: PlaceForecast
    @Environment(\.unitChoice) private var units

    var body: some View {
        SectionCard(title: String(localized: "Model average")) {
            HStack(alignment: .center, spacing: 8) {
                Paragraph(text: String(localized: "Local track record unavailable."))
                BetaPill()
            }
            Paragraph(text: String(localized: "Each forecast uses the plain average of the models available for that value."))
            ForEach(forecast.days) { day in
                Divider()
                VStack(alignment: .leading, spacing: 4) {
                    Text(verbatim: ValueText.date(day.date))
                        .font(.inter(16, .bold, relativeTo: .body))
                        .accessibilityLabel(Text(verbatim: ValueText.spokenDate(day.date)))
                    ViewThatFits(in: .horizontal) {
                        HStack { temperatures(day); Spacer(); rain(day) }
                        VStack(alignment: .leading) { temperatures(day); rain(day) }
                    }
                    .font(.inter(14, .regular, relativeTo: .body))
                }
                .padding(.vertical, 4)
            }
        }
    }

    private func temperatures(_ day: PlaceForecast.Day) -> some View {
        Text("High \(ValueText.shortTemperature(day.high, in: units.temperature)) · Low \(ValueText.shortTemperature(day.low, in: units.temperature))")
    }

    @ViewBuilder private func rain(_ day: PlaceForecast.Day) -> some View {
        // "Dry" stands alone; "Precipitation Dry" reads wrong.
        if day.precipMM == 0 {
            Text(verbatim: ValueText.rowPrecipitation(0))
        } else {
            Text("Precipitation \(ValueText.rowPrecipitation(day.precipMM, in: units.rain))")
        }
    }
}

#if DEBUG
extension ForecastScreenModel {
    /// A model-only file for previews: `preview-terrace-2026-11-29T1948Z.json` is Terrace as the backend
    /// published it on 29 Nov 2026 19:48 UTC from a scratch store (real model data, no station check).
    static func previewPlain() -> ForecastScreenModel {
        let data = try! Data(contentsOf: Bundle.main.url(forResource: "preview-terrace-2026-11-29T1948Z", withExtension: "json")!)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        return ForecastScreenModel(placeID: "terrace", forecast: try! ForecastDecoder.decode(data),
                                   loader: ForecastLoader(store: store) { _ in data }, backtest: nil)
    }

    /// A current-location forecast for previews: a real phone-shaped Open-Meteo reply saved on 29 Nov 2026
    /// for the rounded cell at Prince Rupert (54.31 N, 130.32 W), shown under the name "Current location".
    static func previewPoint() -> ForecastScreenModel {
        let data = try! Data(contentsOf: Bundle.main.url(forResource: "preview-point-prince-rupert-2026-11-29", withExtension: "json")!)
        let point = ForecastChoice.cell(name: String(localized: "Current location"), latitude: 54.31, longitude: -130.32)!
        let forecast = try! PointForecast.decode(data, point: point, now: PreviewClock.places)
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        return ForecastScreenModel(placeID: "point", forecast: forecast,
                                   loader: ForecastLoader(store: store) { _ in throw URLError(.notConnectedToInternet) },
                                   backtest: nil)
    }
}

extension PreviewClock {
    /// 12 minutes after the Terrace preview file was published.
    static let places = ISO8601DateFormatter().date(from: "2026-11-29T20:00:00Z")!
}

#Preview("Places: search") {
    // Sample search result: the name and rounded cell Apple Maps returned for this query in testing.
    let town = ForecastChoice.cell(name: "Prince Rupert, BC", latitude: 54.3150, longitude: -130.3208)!
    PlaceBrowser(model: .previewPlain(), places: .preview(towns: [town]), openWeather: {}, query: "Prince")
        .environment(\.nowOverride, PreviewClock.places)
}

#Preview("Places: current location") {
    let here = ForecastChoice.cell(name: String(localized: "Current location"), latitude: 54.31, longitude: -130.32)!
    PlaceBrowser(model: .previewPoint(), places: .preview(choice: here, following: true,
                                                         locationNote: String(localized: "Using your approximate area.")),
                 openWeather: {})
        .environment(\.nowOverride, PreviewClock.places)
}

#Preview("Weather: current location") {
    WeatherScreen(model: .previewPoint())
        .environment(\.nowOverride, PreviewClock.places)
}

#Preview("Weather: Terrace, no station check") {
    WeatherScreen(model: .previewPlain())
        .environment(\.nowOverride, PreviewClock.places)
}

#Preview("Consensus: Terrace, no station check") {
    ConsensusScreen(model: .previewPlain())
        .environment(\.nowOverride, PreviewClock.places)
}
#endif
