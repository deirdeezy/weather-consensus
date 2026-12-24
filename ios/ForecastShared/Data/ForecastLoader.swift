import Foundation
import os

/// Where the published files live. Named-place data is hosted on GitHub Pages.
nonisolated enum ForecastEndpoint {
    static let host = "deirdeezy.github.io"
    static let base = URL(string: "https://deirdeezy.github.io/weather-consensus/")!

    /// `https://deirdeezy.github.io/weather-consensus/<place id>.json`, or nil for a bad id.
    static func url(for placeID: String) -> URL? {
        guard ForecastStore.isValidPlaceID(placeID) else { return nil }
        return base.appending(path: "\(placeID).json", directoryHint: .notDirectory)
    }

    /// True only for https on the app's GitHub Pages host, default port, no user or password, inside
    /// `/weather-consensus/`. Checked on the request and again on the URL the answer came from (to-do #63).
    static func isAllowed(_ url: URL?) -> Bool {
        guard let url, url.scheme == "https", url.host() == host, url.port == nil || url.port == 443,
              url.user() == nil, url.password() == nil else { return false }
        let path = url.path(percentEncoded: false)
        return path.hasPrefix(base.path(percentEncoded: false)) && !path.split(separator: "/").contains("..")
    }
}

/// Refuses every HTTP redirect: GitHub Pages serves the files directly, so a redirect means the answer would come
/// from somewhere else. The 3xx answer then fails the status check (to-do #63).
private nonisolated final class RefuseRedirects: NSObject, URLSessionTaskDelegate, Sendable {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping @Sendable (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

/// Closes its session when the last fetch using it goes away. Until it is told to finish, a session stays in memory
/// with its delegate, so without this every change of place left two behind.
nonisolated final class OwnedSession: Sendable {
    let session: URLSession
    init(_ session: URLSession) { self.session = session }
    deinit { session.finishTasksAndInvalidate() }
}

/// What one load gave us.
nonisolated struct LoadResult: Equatable, Sendable {
    enum Origin: Equatable, Sendable {
        /// Just downloaded and saved.
        case network
        /// The download failed or could not be used; this is the last saved good file.
        case savedCopy
        /// Nothing to show: the download failed and nothing is saved yet.
        case none
    }

    let forecast: PlaceForecast?
    let origin: Origin
    /// Why the download was not used, if it was not.
    let problem: LoadProblem?
}

/// Fetches a place file, checks it, saves it, and falls back to the saved copy when anything goes wrong.
nonisolated struct ForecastLoader: Sendable {
    typealias Fetch = @Sendable (URL) async throws -> Data

    let store: ForecastStore
    let didSave: @Sendable () -> Void
    let fetch: Fetch

    private static let log = Logger(subsystem: "WeatherConsensus", category: "data")

    init(store: ForecastStore, didSave: @escaping @Sendable () -> Void = {}, fetch: @escaping Fetch) {
        self.store = store
        self.didSave = didSave
        self.fetch = fetch
    }

    /// The loader the app uses: GitHub Pages over an ephemeral session
    /// (no cookies, credentials or cache written to disk).
    static func live(store: ForecastStore = .appDefault()) -> ForecastLoader {
        ForecastLoader(store: store, didSave: { WidgetPreferences.reload() }, fetch: liveFetch())
    }

    /// Published-file transport: a GET to GitHub Pages, refused for any other host or folder. Redirects are refused
    /// and the URL the answer came from is checked again, so nothing from elsewhere is used (to-do #63).
    /// Shared by the place files, `places.json` and the backtest files, in the app and the widget extension.
    /// `protocolClasses` is for tests only.
    static func liveFetch(protocolClasses: [AnyClass]? = nil) -> Fetch {
        let configuration = URLSessionConfiguration.ephemeral
        if let protocolClasses { configuration.protocolClasses = protocolClasses }
        configuration.httpCookieAcceptPolicy = .never
        configuration.httpShouldSetCookies = false
        configuration.timeoutIntervalForRequest = 20
        let owned = OwnedSession(URLSession(configuration: configuration, delegate: RefuseRedirects(), delegateQueue: nil))
        return { url in
            defer { withExtendedLifetime(owned) {} } // open until this download is done
            guard ForecastEndpoint.isAllowed(url) else {
                throw LoadProblem.network("Blocked request to a host other than GitHub Pages")
            }
            let (data, response) = try await owned.session.data(from: url)
            guard ForecastEndpoint.isAllowed(response.url) else {
                throw LoadProblem.network("Answer came from a host other than GitHub Pages")
            }
            let status = (response as? HTTPURLResponse)?.statusCode ?? 0
            guard status == 200 else { throw LoadProblem.httpStatus(status) }
            return data
        }
    }

    /// Downloads the latest file for a place. On success the file replaces the saved copy, unless the saved
    /// copy was issued later (then the saved copy is returned and kept).
    /// On any failure (offline, bad answer, unknown schema version) the saved copy is returned
    /// and the problem is logged.
    func load(placeID: String) async -> LoadResult {
        guard let url = ForecastEndpoint.url(for: placeID) else {
            return fallback(placeID: placeID, problem: .network("Bad place id"))
        }

        let data: Data
        do {
            data = try await fetch(url)
        } catch {
            return fallback(placeID: placeID, problem: Self.problem(from: error))
        }

        let forecast: PlaceForecast
        do throws(LoadProblem) {
            forecast = try await ForecastDecoder.decodeInBackground(data)
        } catch {
            return fallback(placeID: placeID, problem: error)
        }

        guard forecast.place.id == placeID else {
            return fallback(placeID: placeID, problem: .unreadable("Unexpected place in response"))
        }

        do throws(LoadProblem) {
            let saved = try await store.acceptInBackground(data, forecast: forecast)
            if saved.changed { didSave() }
            return saved.result
        } catch {
            // A persistence error must not roll back the widget's in-memory timeline either.
            if let saved = store.savedForecast(placeID: placeID), saved.issuedAt > forecast.issuedAt {
                return LoadResult(forecast: saved, origin: .savedCopy, problem: error)
            }
            Self.log.error("Could not save \(placeID, privacy: .public): \(String(describing: error), privacy: .public)")
            return LoadResult(forecast: forecast, origin: .network, problem: error)
        }
    }

    /// The saved file for a place, without touching the network.
    func savedForecast(placeID: String) -> PlaceForecast? {
        store.savedForecast(placeID: placeID)
    }

    private func fallback(placeID: String, problem: LoadProblem) -> LoadResult {
        Self.log.error("Load \(placeID, privacy: .public) failed, using saved copy: \(String(describing: problem), privacy: .public)")
        if let saved = store.savedForecast(placeID: placeID) {
            return LoadResult(forecast: saved, origin: .savedCopy, problem: problem)
        }
        return LoadResult(forecast: nil, origin: .none, problem: problem)
    }

    static func problem(from error: any Error) -> LoadProblem {
        if let problem = error as? LoadProblem { return problem }
        if let urlError = error as? URLError {
            switch urlError.code {
            case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed,
                 .internationalRoamingOff, .cannotFindHost, .cannotConnectToHost, .dnsLookupFailed:
                return .offline
            default:
                return .network(urlError.code.rawValue.description)
            }
        }
        return .network(error.localizedDescription)
    }
}
