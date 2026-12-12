import Foundation
import Observation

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

    let point: ForecastChoice?
    private let loader: ForecastLoader
    private let backtests: BacktestLoader?
    private let clock: () -> Date
    private let pointLoader: PointDocumentLoader
    private var inFlight: Task<Void, Never>?

    init(placeID: String, loader: ForecastLoader, backtests: BacktestLoader? = nil,
         point: ForecastChoice? = nil, clock: @escaping () -> Date = { Date() },
         pointLoader: @escaping PointDocumentLoader = { try await PointForecast.loadDocument($0) }) {
        self.point = point
        self.placeID = placeID
        self.loader = loader
        self.backtests = backtests
        self.clock = clock
        self.pointLoader = pointLoader
    }

    /// A model that already holds a forecast (previews).
    init(placeID: String, forecast: PlaceForecast, loader: ForecastLoader, backtest: Backtest? = nil,
         point: ForecastChoice? = nil) {
        self.placeID = placeID
        self.loader = loader
        self.backtests = nil
        self.clock = { Date() }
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

    /// The extension can publish while this scene is still displaying an older issue.
    func adoptWidgetCopy(_ saved: PlaceForecast) {
        guard saved.place.id == placeID, saved.issuedAt >= (forecast?.issuedAt ?? .distantPast) else { return }
        forecast = saved
        origin = .savedCopy
    }

    /// Loads now (pull to refresh). If a load is already running, waits for that one instead of starting
    /// a second request.
    func load() async {
        if let inFlight {
            await inFlight.value
            return
        }
        let task = Task { await performLoad() }
        inFlight = task
        await task.value
        inFlight = nil
    }

    /// Loads only if `RefreshPolicy` says a newer file is due (launch, back to the foreground, a tab appears).
    func refreshIfDue() async {
        showSavedCopy()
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
            do { try await sleep(.seconds(delay)) } catch { return }
            guard !Task.isCancelled else { return }
            showSavedCopy()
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
        if let backtests {
            // Separate from the forecast: a missing or broken backtest file only hides the tested card.
            backtest = await backtests.load(placeID: placeID, ref: forecast?.backtestFile)
        }
    }
}
