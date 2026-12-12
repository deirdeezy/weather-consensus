import SwiftUI

#if os(iOS)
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
                    TextField("Search for a town or city", text: $query,
                              prompt: Text("Search for a town or city").foregroundStyle(Color(Palette.textSecondary)))
                        .focused($editing).submitLabel(.search)
                        .onSubmit { Task { await places.searchTowns(query) } }
                        .onChange(of: query) { places.clearSearch() }
                }
                .padding(12)
                .background(Color(Palette.detail), in: RoundedRectangle(cornerRadius: 12))
                .foregroundStyle(.white)
                let search = PlaceSearchState(places: places, query: query)
                ForEach(search.matches, id: \.listID) { item in row(item) }
                if search.showsAppleMapsAction {
                    Button { editing = false; Task { await places.searchTowns(query) } } label: {
                        Label("Search Apple Maps", systemImage: "map")
                    }
                    .frame(minHeight: 44)
                }
                if let message = search.searchNote { Paragraph(text: message) }
                ForEach(search.towns, id: \.listID) { item in row(item) }
                if let message = places.catalogueNote { Paragraph(text: message) }
            }
        } right: {
            SectionCard(
                title: String(localized: "Location"),
                info: CardInfo(
                    title: String(localized: "Location"),
                    accessibilityLabel: String(localized: "About location and Follow me", comment: "VoiceOver label for the info button beside Location on Places"),
                    lines: [
                        String(localized: "For a town outside the catalogue or your current location, Open-Meteo receives an area rounded to about 1 km."),
                        String(localized: "Follow me checks your area when you open or return to the app."),
                    ]
                )
            ) {
                Button { places.requestFix(onSelection: openWeather) } label: {
                    Label("Use current location", systemImage: "location")
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                }
                Toggle("Follow me", isOn: Binding(get: { places.following }, set: {
                    places.setFollowing($0, onSelection: openWeather)
                }))
                    .frame(minHeight: 44)
                if let message = places.locationNote { Paragraph(text: message) }
            }
            SectionCard(title: String(localized: "Selected forecast")) {
                Button(action: openWeather) {
                    Label(places.choice.name, systemImage: "chevron.forward")
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                }
            }
            BrandSignOff()
        }
        .task { await places.loadCatalogue() }
        .tint(Color(Palette.link))
    }

    private func row(_ item: ForecastChoice) -> some View {
        let selected = item == places.choice
        return Button {
            editing = false
            places.select(item)
            openWeather()
        } label: {
            HStack(spacing: 10) {
                Image(systemName: selected ? "location.circle.fill" : "location.circle")
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundStyle(selected ? Color(Palette.nowMarker) : Color(Palette.textSecondary))
                    .accessibilityHidden(true)
                Text(verbatim: item.name)
                    .font(.inter(selected ? 17 : 16, selected ? .extraBold : .semibold, relativeTo: .body))
                Spacer()
                // Owner, 10 Dec 2026: the picked place must stand out, with a bold check on the right.
                if selected {
                    Image(systemName: "checkmark")
                        .font(.system(size: 17, weight: .heavy))
                        .foregroundStyle(Color(Palette.nowMarker))
                        .accessibilityHidden(true)
                } else {
                    Image(systemName: "chevron.right")
                        .accessibilityHidden(true)
                }
            }
            .frame(minHeight: 44)
            .padding(.horizontal, selected ? 10 : 0)
            .background {
                if selected {
                    RoundedRectangle(cornerRadius: 12, style: .continuous)
                        .fill(Color.white.opacity(0.12))
                        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous)
                            .strokeBorder(Color(Palette.nowMarker).opacity(0.55), lineWidth: 1.5))
                }
            }
            .padding(.horizontal, selected ? -10 : 0)
            .contentShape(Rectangle())
        }
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

#endif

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

    /// A current-location forecast for previews: a full plain-place document adapted to the rounded cell
    /// at Prince Rupert (54.31 N, 130.32 W), shown under the name "Current location".
    static func previewPoint() -> ForecastScreenModel {
        let data = try! Data(contentsOf: Bundle.main.url(forResource: "preview-terrace-2026-11-29T1948Z", withExtension: "json")!)
        let plain = try! ForecastDecoder.decode(data)
        let point = ForecastChoice.cell(name: String(localized: "Current location"), latitude: 54.31, longitude: -130.32)!
        let forecast = PlaceForecast(
            schemaVersion: plain.schemaVersion,
            place: .init(id: PlaceForecast.pointID, name: point.name, lat: point.latitude, lon: point.longitude,
                         elevationM: plain.place.elevationM, timezone: plain.place.timezone,
                         truthStation: nil, consensusOnly: true),
            issuedAt: plain.issuedAt, issueDate: plain.issueDate, newestRunAt: plain.newestRunAt,
            freshDataAt: plain.freshDataAt, stale: plain.stale, staleAfterHours: plain.staleAfterHours,
            weightsAsOf: nil, units: plain.units, sources: plain.sources, days: plain.days,
            credits: PointDocument.credits(for: Set(plain.sources.map(\.id))),
            today: plain.today, hourly: plain.hourly, blocks: plain.blocks, verification: plain.verification
        )
        let store = ForecastStore(directory: URL.temporaryDirectory.appending(path: "PreviewForecasts"))
        return ForecastScreenModel(placeID: PlaceForecast.pointID, forecast: forecast,
                                   loader: ForecastLoader(store: store) { _ in throw URLError(.notConnectedToInternet) },
                                   backtest: nil, point: point)
    }
}

extension PreviewClock {
    /// 12 minutes after the Terrace preview file was published.
    static let places = ISO8601DateFormatter().date(from: "2026-11-29T20:00:00Z")!
}

#if os(iOS)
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

#endif

#Preview("Weather: Terrace, no station check") {
    WeatherScreen(model: .previewPlain())
        .environment(\.nowOverride, PreviewClock.places)
}

#Preview("Consensus: Terrace, no station check") {
    ConsensusScreen(model: .previewPlain())
        .environment(\.nowOverride, PreviewClock.places)
}
#endif
