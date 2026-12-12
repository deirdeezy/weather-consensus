import CoreLocation
import Foundation
import MapKit
import Observation

@Observable
final class PlaceSelection: NSObject, CLLocationManagerDelegate {
    private struct Index: Codable {
        let version: Int
        let places: [Entry]
    }
    private struct Entry: Codable {
        let id: String
        let name: String
        let lat: Double
        let lon: Double
    }

    typealias TimeZoneLookup = @Sendable (CLLocation) async -> String?

    private(set) var choice: ForecastChoice
    private(set) var following: Bool
    private(set) var catalogue: [ForecastChoice] = [.kitimat]
    private(set) var towns: [ForecastChoice] = []
    private(set) var searchNote: String?
    private(set) var catalogueNote: String?
    private(set) var locationNote: String?
    @ObservationIgnored private let defaults: UserDefaults
    @ObservationIgnored private let timeZoneLookup: TimeZoneLookup
    @ObservationIgnored private var manager: CLLocationManager?
    @ObservationIgnored private var reverseGeocodeTask: Task<Void, Never>?
    @ObservationIgnored private var onSelectedFix: (() -> Void)?
    @ObservationIgnored private var requestedFix = false
    @ObservationIgnored private var search: MKLocalSearch?
    @ObservationIgnored private var indexTask: Task<Void, Never>?

    init(defaults: UserDefaults = .standard,
         timeZoneLookup: @escaping TimeZoneLookup = PlaceSelection.defaultTimeZoneLookup) {
        self.defaults = defaults
        self.timeZoneLookup = timeZoneLookup
        choice = defaults.data(forKey: "forecastChoice").flatMap {
            try? JSONDecoder().decode(ForecastChoice.self, from: $0)
        } ?? .kitimat
        following = defaults.bool(forKey: "followWeather")
        super.init()
        if let cached = defaults.data(forKey: "publishedPlaceIndex") {
            try? acceptIndex(cached)
        }
    }

    /// Looks up the IANA time zone id for a rounded cell via Apple Maps, returning nil on failure
    /// so callers fall back to the device time zone.
    nonisolated static func defaultTimeZoneLookup(for location: CLLocation) async -> String? {
        guard let request = MKReverseGeocodingRequest(location: location) else { return nil }
        do {
            return try await request.mapItems.first?.timeZone?.identifier
        } catch {
            return nil
        }
    }

    private func acceptIndex(_ data: Data) throws {
        let index = try JSONDecoder().decode(Index.self, from: data)
        guard index.version == 1, !index.places.isEmpty, Set(index.places.map(\.id)).count == index.places.count,
              index.places.allSatisfy({ ForecastStore.isValidPlaceID($0.id) && !$0.name.isEmpty &&
                  (-90...90).contains($0.lat) && (-180...180).contains($0.lon) }) else {
            throw LoadProblem.unreadable("Invalid place catalogue")
        }
        catalogue = index.places.map { ForecastChoice(name: $0.name, placeID: $0.id, latitude: $0.lat, longitude: $0.lon) }
    }

    func matches(_ query: String) -> [ForecastChoice] {
        let term = query.trimmingCharacters(in: .whitespacesAndNewlines)
        return catalogue.filter { term.isEmpty || $0.name.localizedCaseInsensitiveContains(term) }
    }

    func loadCatalogue() async {
        if let indexTask { await indexTask.value; return }
        let task = Task {
            do {
                let data = try await ForecastLoader.liveFetch()(ForecastEndpoint.base.appending(path: "places.json"))
                try Task.checkCancellation()
                try acceptIndex(data)
                defaults.set(data, forKey: "publishedPlaceIndex")
                catalogueNote = nil
            } catch {
                if !Task.isCancelled { catalogueNote = String(localized: "Showing saved places. The catalogue could not be refreshed.") }
            }
        }
        indexTask = task
        await task.value
        indexTask = nil
    }

    func clearSearch() {
        search?.cancel()
        search = nil
        towns = []
        searchNote = nil
    }

    func searchTowns(_ text: String) async {
        clearSearch()
        let term = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !term.isEmpty else { return }
        let request = MKLocalSearch.Request()
        request.naturalLanguageQuery = term
        request.resultTypes = .address
        request.addressFilter = MKAddressFilter(including: .locality)
        let operation = MKLocalSearch(request: request)
        search = operation
        searchNote = String(localized: "Searching Apple Maps…")
        do {
            let results = try await operation.start()
            guard search === operation else { return }
            var unique: [ForecastChoice] = []
            for item in results.mapItems {
                guard let name = item.addressRepresentations?.cityWithContext ?? item.name,
                      let point = ForecastChoice.cell(name: name, latitude: item.location.coordinate.latitude,
                                                      longitude: item.location.coordinate.longitude,
                                                      timeZoneID: item.timeZone?.identifier) else { continue }
                let match = catalogue.first {
                    $0.name.localizedCaseInsensitiveCompare(item.addressRepresentations?.cityName ?? item.name ?? "") == .orderedSame
                    && $0.isInLocality(of: point)
                } ?? point
                if !unique.contains(match) { unique.append(match) }
            }
            towns = unique
            searchNote = unique.isEmpty ? String(localized: "No towns found.") : nil
        } catch {
            if search === operation { searchNote = String(localized: "Apple Maps search is unavailable. Try again.") }
        }
    }

    private func save(_ selection: ForecastChoice) {
        let stored: ForecastChoice
        if selection.placeID == nil,
           let cell = ForecastChoice.cell(name: selection.name, latitude: selection.latitude,
                                          longitude: selection.longitude, timeZoneID: selection.timeZoneID) {
            stored = cell
        } else {
            stored = selection
        }
        choice = stored
        defaults.set(try? JSONEncoder().encode(stored), forKey: "forecastChoice")
    }

    func select(_ selection: ForecastChoice) {
        setFollowing(false)
        clearSearch()
        save(selection)
    }

    func setFollowing(_ enabled: Bool, onSelection: (() -> Void)? = nil) {
        following = enabled
        defaults.set(enabled, forKey: "followWeather")
        cancelFix()
        locationNote = nil
        if enabled { requestFix(onSelection: onSelection) }
    }

    func disable() {
        clearSearch()
        select(.kitimat)
        indexTask?.cancel()
    }

    func enteredForeground() {
        if following { requestFix() }
    }

    func cancelFix() {
        manager?.delegate = nil
        manager?.stopUpdatingLocation()
        manager = nil
        reverseGeocodeTask?.cancel()
        reverseGeocodeTask = nil
        onSelectedFix = nil
        requestedFix = false
    }

    func requestFix(onSelection: (() -> Void)? = nil) {
        if let onSelection { onSelectedFix = onSelection }
        guard manager == nil else { return }
        let source = CLLocationManager()
        manager = source
        requestedFix = false
        source.delegate = self
        source.desiredAccuracy = kCLLocationAccuracyKilometer
        locationNote = String(localized: "Finding your location…")
        #if os(macOS)
        // Starting a one-shot service prompts on macOS.
        if source.authorizationStatus == .notDetermined {
            requestedFix = true
            source.requestLocation()
        } else {
            locationManagerDidChangeAuthorization(source)
        }
        #else
        if source.authorizationStatus == .notDetermined {
            source.requestWhenInUseAuthorization()
        } else {
            locationManagerDidChangeAuthorization(source)
        }
        #endif
    }

    func locationManagerDidChangeAuthorization(_ source: CLLocationManager) {
        guard manager === source else { return }
        #if os(macOS)
        let authorized = source.authorizationStatus == .authorizedAlways
        #else
        let authorized = source.authorizationStatus == .authorizedAlways || source.authorizationStatus == .authorizedWhenInUse
        #endif
        if authorized {
            if !requestedFix {
                requestedFix = true
                source.requestLocation()
            }
        } else if source.authorizationStatus == .denied || source.authorizationStatus == .restricted {
            setFollowing(false)
            #if os(macOS)
            locationNote = String(localized: "Location access is off. Choose a place in the sidebar or allow access in System Settings.")
            #else
            locationNote = String(localized: "Location access is off. Choose a town or allow access in Settings.")
            #endif
        }
    }

    func locationManager(_ source: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard manager === source else { return }
        let onSelection = onSelectedFix
        cancelFix()
        guard let fix = locations.last(where: { $0.horizontalAccuracy >= 0 && abs($0.timestamp.timeIntervalSinceNow) <= 300 }),
              let cell = ForecastChoice.cell(name: String(localized: "Current location"),
                                             latitude: fix.coordinate.latitude,
                                             longitude: fix.coordinate.longitude) else {
            #if os(macOS)
            locationNote = String(localized: "A recent location was unavailable. Choose a place in the sidebar.")
            #else
            locationNote = String(localized: "A recent location was unavailable. Try again.")
            #endif
            return
        }
        #if os(macOS)
        if nearbyPlace(for: cell) != nil {
            applyLocationFix(latitude: cell.latitude, longitude: cell.longitude)
            onSelection?()
            return
        }
        #endif
        reverseGeocodeTask = Task {
            let resolved = await resolveLocationFix(latitude: cell.latitude, longitude: cell.longitude)
            guard !Task.isCancelled else { return }
            reverseGeocodeTask = nil
            if resolved != nil { onSelection?() }
        }
    }

    /// Rounds the fix to a privacy cell, looks up the cell's time zone (never sending raw coordinates),
    /// and saves the resulting choice. Falls back to nil (device time zone) if the lookup fails.
    @discardableResult
    func resolveLocationFix(latitude: Double, longitude: Double) async -> ForecastChoice? {
        guard let cell = ForecastChoice.cell(name: String(localized: "Current location"),
                                             latitude: latitude, longitude: longitude) else {
            return nil
        }
        #if os(macOS)
        if nearbyPlace(for: cell) != nil {
            return applyLocationFix(latitude: cell.latitude, longitude: cell.longitude)
        }
        #endif
        let resolvedZone = await timeZoneLookup(CLLocation(latitude: cell.latitude, longitude: cell.longitude))
        guard !Task.isCancelled else { return nil }
        return applyLocationFix(latitude: cell.latitude, longitude: cell.longitude, timeZoneID: resolvedZone)
    }

    /// Saves a rounded-area location fix (or on macOS, a nearby named place when one is in the locality).
    @discardableResult
    func applyLocationFix(latitude: Double, longitude: Double, timeZoneID: String? = nil) -> ForecastChoice? {
        guard let point = ForecastChoice.cell(name: String(localized: "Current location"),
                                              latitude: latitude, longitude: longitude,
                                              timeZoneID: timeZoneID) else {
            return nil
        }
        #if os(macOS)
        if let match = nearbyPlace(for: point) {
            save(match)
            locationNote = String(localized: "Nearest forecast: \(match.name).")
            return match
        }
        save(point)
        locationNote = String(localized: "No forecast place near you yet. Showing the forecast for your area.")
        return point
        #else
        save(point)
        locationNote = String(localized: "Using your approximate area.")
        return point
        #endif
    }

    #if os(macOS)
    /// Use the catalogue locality tolerance from town search, then rank candidates by ground distance.
    func nearbyPlace(for point: ForecastChoice) -> ForecastChoice? {
        let cell = CLLocation(latitude: point.latitude, longitude: point.longitude)
        return catalogue.filter {
            $0.isInLocality(of: point)
        }.min {
            CLLocation(latitude: $0.latitude, longitude: $0.longitude).distance(from: cell) <
                CLLocation(latitude: $1.latitude, longitude: $1.longitude).distance(from: cell)
        }
    }
    #endif

    func locationManager(_ source: CLLocationManager, didFailWithError error: Error) {
        guard manager === source else { return }
        cancelFix()
        #if os(macOS)
        locationNote = String(localized: "Location is unavailable. Choose a place in the sidebar.")
        #else
        locationNote = String(localized: "Location is unavailable. Try again or choose a town.")
        #endif
    }
}

/// Derived place-search state shared by iPhone (`PlaceBrowser`) and Mac (`MacWindowContent`).
struct PlaceSearchState: Equatable {
    let query: String
    let matches: [ForecastChoice]
    let towns: [ForecastChoice]
    let searchNote: String?

    init(places: PlaceSelection, query: String) {
        self.query = query.trimmingCharacters(in: .whitespacesAndNewlines)
        self.matches = places.matches(query)
        self.towns = places.towns
        self.searchNote = places.searchNote
    }

    var showsAppleMapsAction: Bool { !query.isEmpty }
    var showsNoLocalMatches: Bool { matches.isEmpty && !query.isEmpty && towns.isEmpty && searchNote == nil }
}

#if DEBUG
extension PlaceSelection {
    /// A selection for previews only: its own throwaway defaults, the four published places, and any
    /// search results or notes the preview wants to show. Never touches the network or Core Location.
    static func preview(choice: ForecastChoice = .kitimat, following: Bool = false, towns: [ForecastChoice] = [],
                        locationNote: String? = nil) -> PlaceSelection {
        let suite = "places-preview"
        let defaults = UserDefaults(suiteName: suite)!
        defaults.removePersistentDomain(forName: suite)
        let selection = PlaceSelection(defaults: defaults)
        selection.catalogue = [
            .kitimat,
            ForecastChoice(name: "Terrace", placeID: "terrace", latitude: 54.52167, longitude: -128.6075),
            ForecastChoice(name: "Lakelse Lake", placeID: "lakelse-lake", latitude: 54.3958, longitude: -128.5236),
            ForecastChoice(name: "MK Bay Marina", placeID: "mk-bay-marina", latitude: 53.9806, longitude: -128.652),
        ]
        selection.choice = choice
        selection.following = following
        selection.towns = towns
        selection.locationNote = locationNote
        return selection
    }
}
#endif

extension ForecastChoice {
    /// What a `weatherconsensus://forecast/<id>` link shows (to-do #66). Any app can open the link and a widget
    /// can be pinned to another place, so the link only *views* that place: it never calls `PlaceSelection.select`,
    /// so Follow me and the saved place stay exactly as they were. Choosing a place in the app goes back to the saved one.
    static func linked(_ route: WidgetRoute, store: ForecastStore = .appDefault()) -> (choice: ForecastChoice, saved: PlaceForecast)? {
        guard let saved = store.savedForecast(placeID: route.placeID) else { return nil }
        let place = saved.place
        return (ForecastChoice(name: place.name, placeID: place.id, latitude: place.lat, longitude: place.lon), saved)
    }
}
