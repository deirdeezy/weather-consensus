import Foundation
import Observation
import Network

enum RefreshRecovery {
    nonisolated static let delays: [Duration] = [.seconds(2), .seconds(5), .seconds(15)]

    static func note(_ issue: Date, now: Date, zone: TimeZone) -> String? {
        guard now.timeIntervalSince(issue) > 3 * 3600 else { return nil }
        let time = issue.formatted(Date.FormatStyle(timeZone: zone).month(.abbreviated).day().hour().minute())
        return String(localized: "Offline. Forecast from \(time).")
    }

    // Save only the error category and code. Raw errors can contain URLs or local paths.
    nonisolated static func record(_ problem: LoadProblem, marine: Bool = false) {
        let detail: String
        switch problem {
        case .offline: detail = "offline"
        case .httpStatus(let status): detail = "HTTP \(status)"
        case .network(let code):
            if let number = Int(code) {
                detail = "network \(number) · \(NSError(domain: NSURLErrorDomain, code: number).localizedDescription)"
            } else {
                detail = "network · request failed"
            }
        case .unsupportedSchemaVersion(let version): detail = "schema \(version)"
        case .storage: detail = "storage"
        case .unreadable(let message):
            // Keep the decoder failure kind without storing its payload.
            let kind = message.prefix { $0.isLetter }
            detail = ["typeMismatch", "valueNotFound", "keyNotFound", "dataCorrupted"].contains(String(kind))
                ? "unreadable data · \(kind)" : "unreadable data"
        }
        let source = marine ? "Marine" : "Weather"
        UserDefaults.standard.set("\(source) · \(detail) · \(Date.now.formatted(.iso8601))", forKey: "lastRefreshProblem")
    }

    static func watch(_ restored: () async -> Void) async {
        var disconnected = false
        let monitor = NWPathMonitor()
        defer { monitor.cancel() }
        for await path in monitor {
            if Task.isCancelled { break }
            if disconnected && path.status == .satisfied { await restored() }
            disconnected = path.status != .satisfied
        }
    }
}

/// State for one place's forecast screen. Shows the saved file at once, then refreshes from the network.
/// If a refresh fails or the new file cannot be read, the last good forecast stays on screen.
/// Overlapping loads share one request, and a file issued earlier than the one on screen never replaces it.
@Observable
final class ForecastScreenModel {
    let placeID: String
    private(set) var forecast: PlaceForecast?
    private(set) var origin: LoadResult.Origin = .none
    private(set) var problem: LoadProblem?
    private(set) var isLoading = false
    /// The tested card's numbers, from the backtest file the forecast points to. nil hides the card.
    private(set) var backtest: Backtest?

    /// When the last load started (automatic or pulled), by `clock`.
    private(set) var lastAttempt: Date?

    typealias PointDocumentLoader = @Sendable (ForecastChoice) async throws -> (data: Data, forecast: PlaceForecast)

    typealias WarningsLoader = @Sendable (_ latitude: Double, _ longitude: Double) async throws -> Data

    /// The last answer from the US National Weather Service, kept in memory only.
    private var usWarnings: EcccAlerts?
    private var lastWarningsCheck: Date?
    private let warningsLoader: WarningsLoader

    let point: ForecastChoice?
    private let loader: ForecastLoader
    private let backtests: BacktestLoader?
    private let clock: () -> Date
    private let pointLoader: PointDocumentLoader
    private let retrySleep: (Duration) async throws -> Void
    private var inFlight: Task<Void, Never>?

    init(placeID: String, loader: ForecastLoader, backtests: BacktestLoader? = nil,
         point: ForecastChoice? = nil, clock: @escaping () -> Date = { Date() },
         retrySleep: @escaping (Duration) async throws -> Void = { try await Task.sleep(for: $0) },
         pointLoader: @escaping PointDocumentLoader = { try await PointForecast.loadDocument($0) },
         warningsLoader: @escaping WarningsLoader = { try await UsWarnings.fetch(latitude: $0, longitude: $1) }) {
        self.warningsLoader = warningsLoader
        self.point = point
        self.placeID = placeID
        self.loader = loader
        self.backtests = backtests
        self.clock = clock
        self.retrySleep = retrySleep
        self.pointLoader = pointLoader
    }

    /// A model that already holds a forecast (previews).
    init(placeID: String, forecast: PlaceForecast, loader: ForecastLoader, backtest: Backtest? = nil,
         point: ForecastChoice? = nil, clock: @escaping () -> Date = { Date() },
         warningsLoader: @escaping WarningsLoader = { try await UsWarnings.fetch(latitude: $0, longitude: $1) }) {
        self.placeID = placeID
        self.loader = loader
        self.warningsLoader = warningsLoader
        self.backtests = nil
        self.clock = clock
        self.retrySleep = { try await Task.sleep(for: $0) }
        self.pointLoader = { try await PointForecast.loadDocument($0) }
        self.point = point
        self.forecast = forecast
        self.origin = .savedCopy
        self.backtest = backtest
    }

    /// Builds a live model for either a named catalogue place or a rounded-area point forecast, showing
    /// any saved copy at once. Shared by iPhone and Mac.
    static func live(for choice: ForecastChoice) -> ForecastScreenModel {
        let model: ForecastScreenModel
        if let id = choice.placeID {
            model = ForecastScreenModel(placeID: id, loader: .live(), backtests: .live())
        } else {
            model = ForecastScreenModel(placeID: PlaceForecast.pointID, loader: .live(), point: choice)
        }
        model.showSavedCopy()
        return model
    }

    /// True when this model already represents `choice` (same named place, or same rounded-area point).
    func matches(_ choice: ForecastChoice) -> Bool {
        if let id = choice.placeID {
            return point == nil && placeID == id
        }
        return point == choice
    }

    /// Puts the saved file on screen at once, before the first frame, so the sky starts on the place's
    /// time of day (the launch screen hands over to it) instead of the default day sky. Does nothing if a
    /// forecast is already showing or nothing is saved.
    func showSavedCopy() {
        guard forecast == nil else { return }
        if let point {
            guard let storageID = point.storageID,
                  let saved = loader.savedForecast(placeID: storageID) else { return }
            forecast = saved
            origin = .savedCopy
            return
        }
        if let saved = loader.savedForecast(placeID: placeID) {
            forecast = saved
            origin = .savedCopy
            backtest = backtests?.saved(placeID: placeID, ref: saved.backtestFile)
        }
    }

    /// The widget or a warning push can save a newer file while this screen is open: show it without waiting for
    /// the next download, which may be minutes away or offline.
    private func showNewerSavedCopy() async {
        guard forecast != nil else { showSavedCopy(); return }
        guard let id = point == nil ? placeID : point?.storageID,
              let saved = await loader.store.savedForecastInBackground(placeID: id),
              saved.issuedAt > (forecast?.issuedAt ?? .distantPast) else { return }
        forecast = saved
        origin = .savedCopy
    }

    /// The extension can publish while this scene is still displaying an older issue.
    func adoptWidgetCopy(_ saved: PlaceForecast) {
        guard saved.place.id == placeID, saved.issuedAt >= (forecast?.issuedAt ?? .distantPast) else { return }
        forecast = saved
        origin = .savedCopy
    }

    // MARK: Warnings

    /// A US place whose file has no warnings of its own.
    private var usPlace: PlaceForecast.Place? {
        guard let forecast, forecast.alerts == nil, PlaceRegion.isUS(forecast.place.timeZone) else { return nil }
        return forecast.place
    }

    /// The warnings to show: the place file's (ECCC), or the US National Weather Service's for a place in the US,
    /// "checking" until it answers. Nil: this place is not covered, and the screen says so.
    var alerts: EcccAlerts? {
        if let own = forecast?.alerts { return own }
        return usPlace == nil ? nil : usWarnings ?? UsWarnings.pending
    }

    /// Asks the US service if the last try is `gap` old. A failed check keeps the warnings already read and says so.
    func checkUsWarnings(gap: TimeInterval? = nil) async {
        guard let place = usPlace else { return }
        let now = clock()
        let wait: TimeInterval = gap ?? (usWarnings?.checkProblem == nil ? UsWarnings.recheck : UsWarnings.retry)
        if let last = lastWarningsCheck, (0..<wait).contains(now.timeIntervalSince(last)) { return }
        lastWarningsCheck = now
        do {
            let data = try await warningsLoader(place.lat, place.lon)
            usWarnings = try UsWarnings.read(data, checkedAt: now)
        } catch {
            usWarnings = UsWarnings.failed(keeping: usWarnings)
        }
    }

    /// Loads now (pull to refresh). If a load is already running, waits for that one instead of starting
    /// a second request.
    func load() async {
        Task { await checkUsWarnings(gap: UsWarnings.retry) }
        await attempt(0)
    }

    func recover() async {
        if problem != nil { await load() }
        else { await refreshIfDue() }
    }

    private var retry: Task<Void, Never>?

    private func attempt(_ index: Int) async {
        if let inFlight {
            await inFlight.value
            return
        }
        retry?.cancel()
        retry = nil
        let task = Task { await performLoad() }
        inFlight = task
        await task.value
        inFlight = nil
        Task { await checkUsWarnings() }
        guard let problem else { return }
        RefreshRecovery.record(problem)
        guard index < RefreshRecovery.delays.count else { return }
        retry = Task { [weak self, retrySleep] in
            do { try await retrySleep(RefreshRecovery.delays[index]) } catch { return }
            guard !Task.isCancelled else { return }
            self?.retry = nil
            await self?.attempt(index + 1)
        }
    }

    /// Loads only if `RefreshPolicy` says a newer file is due (launch, back to the foreground, a tab appears).
    func refreshIfDue() async {
        await showNewerSavedCopy()
        Task { await checkUsWarnings() }
        guard RefreshPolicy.isDue(issuedAt: forecast?.issuedAt, lastAttempt: lastAttempt, now: clock()) else { return }
        await load()
    }

    /// While a screen stays visible: check now (as `refreshIfDue`), then every `RefreshPolicy.visibleRecheck` until the task is
    /// cancelled (the screen goes away). Loads only when `RefreshPolicy.isDueWhileVisible` says so. `sleep` is
    /// injectable for tests; when it throws (cancellation) the loop ends.
    func recheckWhileVisible(atPublishTime: Bool = false, sleep: (Duration) async throws -> Void = { try await Task.sleep(for: $0) }) async {
        await refreshIfDue()   // on appear: the usual rule
        let shown = clock()
        while !Task.isCancelled {
            var delay = RefreshPolicy.visibleRecheck
            if atPublishTime, let issue = forecast?.issuedAt {
                let untilFile = RefreshPolicy.nextExpectedIssue(after: issue).timeIntervalSince(clock())
                if untilFile > 0 {
                    let throttle = (lastAttempt ?? .distantPast).addingTimeInterval(RefreshPolicy.minInterval)
                    delay = min(delay, max(untilFile, throttle.timeIntervalSince(clock())))
                }
            }
            if usPlace != nil, usWarnings?.checkProblem != nil { delay = min(delay, UsWarnings.retry) }
            do { try await sleep(.seconds(delay)) } catch { return }
            guard !Task.isCancelled else { return }
            await showNewerSavedCopy()
            Task { await checkUsWarnings() }
            if RefreshPolicy.isDueWhileVisible(issuedAt: forecast?.issuedAt, lastAttempt: lastAttempt ?? shown,
                                               now: clock()) {
                await load()
            }
        }
    }

    private func performLoad() async {
        showSavedCopy()
        lastAttempt = clock()
        isLoading = true
        if let point {
            defer { isLoading = false }
            do {
                let (data, loaded) = try await pointLoader(point)
                do {
                    let saved = try await loader.store.acceptInBackground(data, forecast: loaded)
                    problem = saved.result.problem
                    if let accepted = saved.result.forecast,
                       accepted.issuedAt >= (forecast?.issuedAt ?? .distantPast) {
                        forecast = accepted
                        origin = saved.result.origin
                    }
                } catch {
                    problem = ForecastLoader.problem(from: error)
                    if let storageID = point.storageID,
                       let saved = loader.savedForecast(placeID: storageID),
                       saved.issuedAt > loaded.issuedAt {
                        forecast = saved
                        origin = .savedCopy
                    } else if loaded.issuedAt >= (forecast?.issuedAt ?? .distantPast) {
                        forecast = loaded
                        origin = .network
                    }
                }
            } catch {
                problem = ForecastLoader.problem(from: error)
                if let storageID = point.storageID,
                   let saved = loader.savedForecast(placeID: storageID),
                   saved.issuedAt >= (forecast?.issuedAt ?? .distantPast) {
                    forecast = saved
                    origin = .savedCopy
                }
            }
            return
        }
        let result = await loader.load(placeID: placeID)
        isLoading = false
        problem = result.problem
        // No forecast in the result, or one issued before the one on screen: keep what is on screen.
        if let newForecast = result.forecast, newForecast.issuedAt >= (forecast?.issuedAt ?? .distantPast) {
            forecast = newForecast
            origin = result.origin
        }
        if problem == nil, let backtests {
            // Separate from the forecast: a missing or broken backtest file only hides the tested card.
            backtest = await backtests.load(placeID: placeID, ref: forecast?.backtestFile)
        }
    }
}
