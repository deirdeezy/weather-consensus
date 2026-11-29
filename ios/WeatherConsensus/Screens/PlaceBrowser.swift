import SwiftUI

struct PlaceBrowser: View {
    let model: ForecastScreenModel
    let places: PlaceSelection
    let openWeather: () -> Void
    @State private var query = ""
    @FocusState private var editing: Bool

    var body: some View {
        SkyPage(model: model) {
            SectionCard(title: String(localized: "Find a place")) {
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
            Paragraph(text: String(localized: "local track record unavailable"))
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

    private func rain(_ day: PlaceForecast.Day) -> some View {
        Text("Precipitation \(ValueText.rowPrecipitation(day.precipMM, in: units.rain))")
    }
}
