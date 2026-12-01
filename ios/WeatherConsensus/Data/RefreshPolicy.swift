import Foundation

/// When the app should ask GitHub Pages for a newer place file without being asked (on launch, when it
/// comes back to the foreground, and when any tab appears). Pull to refresh always asks.
///
/// Due when there is no forecast, or the one on screen was issued more than an hour ago, or a newer one
/// should be out by now. The backend publishes twice an hour (docs/HOSTING.md, "What starts the runs"): the
/// hourly run starts at minute 10 UTC (Cloudflare Worker; GitHub's own schedule at minute 17 is the backup) and its
/// file is on Pages from about minute 15; the light "now only" run starts at minute 55 and its file is on Pages from
/// about minute 2 of the next hour. Both read Environment Canada's alerts, so picking up both files keeps alerts
/// timely (owner, 30 Nov 2026). Never twice within a minute, so a failed attempt is not repeated on every tab switch.
nonisolated enum RefreshPolicy {
    /// A file older than this is always due.
    static let maxAge: TimeInterval = 3600
    /// Minute past each UTC hour at which the hourly run starts.
    static let runMinute = 10
    /// Minute past each UTC hour from which that run's file should be on GitHub Pages.
    static let expectedMinute = 15
    /// Minute past each UTC hour at which the "now only" run starts.
    static let nowRunMinute = 55
    /// Minute past the next UTC hour from which the "now only" run's file should be on GitHub Pages.
    static let nowExpectedMinute = 2
    /// Shortest gap between two automatic attempts.
    static let minInterval: TimeInterval = 60

    /// The first time after `issuedAt` at which a newer file should be out:
    /// - issued from minute 10 to 54 (the hourly run): the "now only" file, minute 2 of the next hour;
    /// - issued from minute 55 (the "now only" run): the hourly file, minute 15 of the next hour;
    /// - issued before minute 10 (a nightly run, a late run): this hour's hourly file, minute 15.
    static func nextExpectedIssue(after issuedAt: Date) -> Date {
        let seconds = issuedAt.timeIntervalSince1970
        let hourStart = (seconds / 3600).rounded(.down) * 3600
        let minute = (seconds - hourStart) / 60
        if minute < Double(runMinute) { return Date(timeIntervalSince1970: hourStart + TimeInterval(expectedMinute * 60)) }
        if minute < Double(nowRunMinute) {
            return Date(timeIntervalSince1970: hourStart + 3600 + TimeInterval(nowExpectedMinute * 60))
        }
        return Date(timeIntervalSince1970: hourStart + 3600 + TimeInterval(expectedMinute * 60))
    }

    /// While the Weather screen stays visible it asks again about this often (to-do #56), so a new Environment Canada
    /// warning reaches an open screen within about 10 minutes of its file, not only on the next launch or foreground.
    static let visibleRecheck: TimeInterval = 600

    /// Due while the Weather screen is visible: due as above, or the last attempt (or, with none, the moment the
    /// screen appeared) is `visibleRecheck` old.
    /// At most one request every 10 minutes from this, plus the files the run times above say are out.
    static func isDueWhileVisible(issuedAt: Date?, lastAttempt: Date?, now: Date) -> Bool {
        if isDue(issuedAt: issuedAt, lastAttempt: lastAttempt, now: now) { return true }
        guard let lastAttempt else { return true }
        return now.timeIntervalSince(lastAttempt) >= visibleRecheck
    }

    static func isDue(issuedAt: Date?, lastAttempt: Date?, now: Date) -> Bool {
        if let lastAttempt, now.timeIntervalSince(lastAttempt) < minInterval { return false }
        guard let issuedAt else { return true }
        return now.timeIntervalSince(issuedAt) > maxAge || now >= nextExpectedIssue(after: issuedAt)
    }
}
