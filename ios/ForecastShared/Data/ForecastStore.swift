import Darwin
import Foundation

/// Keeps the latest good file for each place on the phone, and nothing else.
///
/// Layout: `Forecasts/<place id>.json` in the App Group, one file per published place.
/// Saving replaces the file atomically, then removes anything in the folder that is not
/// a `<place id>.json` file (older copies, leftovers from an interrupted write), so storage
/// never grows over time (docs/BUILD_PLAN.md, Stage 3).
///
/// The folder is excluded from backup: every file can be downloaded again. Apple's guidance:
/// "Exclude from the backup any file that your app can recreate or redownload"
/// (Foundation, Using the file system effectively). Some file operations reset the flag,
/// so it is set again on every save (Foundation, Optimizing Your App's Data for iCloud Backup).
nonisolated struct ForecastStore: Sendable {
    let directory: URL

    init(directory: URL) {
        self.directory = directory
    }

    static var supportDirectory: URL {
        #if os(macOS)
        URL.applicationSupportDirectory.appending(path: Bundle.main.bundleIdentifier ?? "WeatherConsensus",
                                                  directoryHint: .isDirectory)
        #else
        URL.applicationSupportDirectory
        #endif
    }

    /// Import pre-widget downloads without removing the private copies. If the group is
    /// unavailable (e.g. local signing), the app still works from its original store.
    private static let appStore: ForecastStore = {
        let legacy = ForecastStore(directory: supportDirectory.appending(path: "Forecasts"))
        guard let shared = WidgetPreferences.store else { return legacy }
        #if os(iOS)
        for file in legacy.storedFiles() where file.pathExtension == "json" {
            let id = file.deletingPathExtension().lastPathComponent
            if !isPointPlaceID(id), let data = legacy.savedData(placeID: id),
               let forecast = try? ForecastDecoder.decode(data), id == forecast.place.id {
                _ = try? shared.accept(data, forecast: forecast)
            }
        }
        #endif
        return shared
    }()

    static func appDefault() -> ForecastStore { appStore }

    /// A directory lock spans compare, atomic replacement and cleanup across *both processes*.
    /// Readers see a whole old or new file. A process exit releases its descriptor automatically.
    func accept(_ data: Data, forecast: PlaceForecast) throws(LoadProblem) -> (result: LoadResult, changed: Bool) {
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        } catch { throw .storage(error.localizedDescription) }
        let fd = open(directory.path, O_RDONLY | O_DIRECTORY)
        guard fd >= 0 else { throw .storage("Cannot open forecast directory") }
        defer { close(fd) }
        guard flock(fd, LOCK_EX) == 0 else { throw .storage("Cannot lock forecast directory") }
        if let bytes = savedData(placeID: forecast.place.id) {
            if data == bytes { return (LoadResult(forecast: forecast, origin: .network, problem: nil), false) }
            if let saved = try? ForecastDecoder.decode(bytes), saved.place.id == forecast.place.id,
               saved.issuedAt > forecast.issuedAt {
                return (LoadResult(forecast: saved, origin: .savedCopy, problem: nil), false)
            }
        }
        try save(data, placeID: forecast.place.id)
        return (LoadResult(forecast: forecast, origin: .network, problem: nil), true)
    }

    /// `accept` on the shared pool, never the caller's actor (to-do #66). The other process may hold the
    /// directory lock while it writes; this way the wait never stalls the main thread. Same rules as `accept`.
    @concurrent func acceptInBackground(_ data: Data, forecast: PlaceForecast) async throws(LoadProblem)
        -> (result: LoadResult, changed: Bool) {
        try accept(data, forecast: forecast)
    }

    /// Place ids are `^[a-z0-9-]+$` (docs/place-v1.schema.json).
    static func isValidPlaceID(_ id: String) -> Bool {
        !id.isEmpty && id.unicodeScalars.allSatisfy { scalar in
            ("a"..."z").contains(scalar) || ("0"..."9").contains(scalar) || scalar == "-"
        }
    }

    /// Searched towns and current-location points are stored as `point-<lat>-<lon>.json`.
    static func isPointPlaceID(_ id: String) -> Bool {
        id.hasPrefix("point-")
    }

    func fileURL(for placeID: String) -> URL {
        directory.appending(path: "\(placeID).json", directoryHint: .notDirectory)
    }

    /// Saves the raw bytes (unknown fields kept) as the latest file for this place,
    /// then deletes any older copies.
    func save(_ data: Data, placeID: String) throws(LoadProblem) {
        guard Self.isValidPlaceID(placeID) else { throw .storage("Bad place id") }
        do {
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            try data.write(to: fileURL(for: placeID), options: .atomic)
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            var folder = directory
            try folder.setResourceValues(values)
        } catch {
            throw .storage(error.localizedDescription)
        }
        removeOlderCopies()
        if Self.isPointPlaceID(placeID) {
            removeOtherPointFiles(keeping: placeID)
        }
    }

    /// The saved bytes for a place, if any.
    func savedData(placeID: String) -> Data? {
        guard Self.isValidPlaceID(placeID) else { return nil }
        return try? Data(contentsOf: fileURL(for: placeID))
    }

    /// The saved forecast for a place, if a readable schema v1 file is there.
    func savedForecast(placeID: String) -> PlaceForecast? {
        guard let data = savedData(placeID: placeID) else { return nil }
        guard let forecast = try? ForecastDecoder.decode(data), forecast.place.id == placeID else { return nil }
        return forecast
    }

    /// `savedForecast` on the shared pool, never the caller's actor.
    @concurrent func savedForecastInBackground(placeID: String) async -> PlaceForecast? {
        savedForecast(placeID: placeID)
    }

    /// Every file in the store folder (used by tests and by the clean-up).
    func storedFiles() -> [URL] {
        (try? FileManager.default.contentsOfDirectory(
            at: directory, includingPropertiesForKeys: nil, options: []
        )) ?? []
    }

    /// Deletes everything in the folder that is not exactly `<place id>.json`.
    /// One name per place means one file per place.
    func removeOlderCopies() {
        for url in storedFiles() {
            let name = url.lastPathComponent
            let isLatestFile = name.hasSuffix(".json") && Self.isValidPlaceID(String(name.dropLast(5)))
            if !isLatestFile {
                try? FileManager.default.removeItem(at: url)
            }
        }
    }

    /// Deletes every saved `point-*.json` file except `keepID` (if any).
    /// Published places are never deleted. Safe to call at launch to clean older installs.
    func prunePointForecasts(keeping keepID: String?) {
        let fd = open(directory.path, O_RDONLY | O_DIRECTORY)
        guard fd >= 0 else { return }
        defer { close(fd) }
        guard flock(fd, LOCK_EX) == 0 else { return }
        removeOtherPointFiles(keeping: keepID)
    }

    @concurrent func prunePointForecastsInBackground(keeping keepID: String?) async {
        prunePointForecasts(keeping: keepID)
    }

    private func removeOtherPointFiles(keeping keepID: String?) {
        for url in storedFiles() {
            let name = url.lastPathComponent
            guard name.hasSuffix(".json") else { continue }
            let id = String(name.dropLast(5))
            guard Self.isPointPlaceID(id), id != keepID else { continue }
            try? FileManager.default.removeItem(at: url)
        }
    }
}
