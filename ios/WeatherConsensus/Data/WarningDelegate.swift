import CloudKit
import Foundation
import SwiftUI
import UserNotifications
import WidgetKit
#if os(iOS)
import UIKit
#else
import AppKit
#endif

enum WarningRoute {
    // Fixed published places also work on a cold launch with no cached catalogue.
    static func choice(_ id: String) -> ForecastChoice? {
        switch id {
        case "kitimat": .kitimat
        case "terrace": ForecastChoice(name: "Terrace", placeID: id, latitude: 54.52167, longitude: -128.6075)
        case "lakelse-lake": ForecastChoice(name: "Lakelse Lake", placeID: id, latitude: 54.3958, longitude: -128.5236)
        case "mk-bay-marina": ForecastChoice(name: "MK Bay Marina", placeID: id, latitude: 53.9806, longitude: -128.6520)
        default: nil
        }
    }

    static func choice(url: URL) -> ForecastChoice? {
        guard url.scheme == "weatherconsensus", url.host() == "warning" else { return nil }
        return choice(url.lastPathComponent)
    }

    /// Resolve a published place id from a CloudKit warning subscription id or record field.
    nonisolated static func placeID(subscription: String?, place: String?) -> String? {
        if let subscribed = WarningFilter.places.first(where: {
            subscription == WarningFilter.id($0, false) || ($0 == "kitimat" && subscription == WarningFilter.id($0, true))
        }) {
            return subscribed
        }
        if let place, ForecastStore.isValidPlaceID(place) { return place }
        return nil
    }

    /// Extract the Sendable subscription id and place id synchronously before crossing any async boundary.
    nonisolated static func target(from userInfo: [AnyHashable: Any]) -> (subscription: String?, place: String?)? {
        guard let query = CKNotification(fromRemoteNotificationDictionary: userInfo) as? CKQueryNotification else {
            return nil
        }
        return (query.subscriptionID, query.recordFields?["placeID"] as? String)
    }
}

/// Fetches the updated place file and reloads all widget timelines when a warning push arrives.
nonisolated struct WarningPushHandler: Sendable {
    let fetchPlace: @Sendable (String) async -> LoadResult
    let reloadWidgets: @Sendable () -> Void

    static let live = WarningPushHandler(
        fetchPlace: { placeID in await ForecastLoader.live().load(placeID: placeID) },
        reloadWidgets: { WidgetCenter.shared.reloadAllTimelines() }
    )

    /// Returns true if a new file was downloaded from the network.
    @discardableResult
    func handle(subscription: String?, place: String?) async -> Bool {
        guard let id = WarningRoute.placeID(subscription: subscription, place: place) else { return false }
        let result = await fetchPlace(id)
        reloadWidgets()
        return result.origin == .network
    }
}

final class WarningDelegate: NSObject, UNUserNotificationCenterDelegate {
    nonisolated private let pushHandler = WarningPushHandler.live

    private func start() {
        #if DEBUG
        UNUserNotificationCenter.current().delegate = self
        Task { await WarningSubscriptions.shared.refresh() }
        NotificationCenter.default.addObserver(self, selector: #selector(accountChanged(_:)),
                                               name: .CKAccountChanged, object: nil)
        #endif
    }

    @objc nonisolated private func accountChanged(_ notification: Notification) {
        Task { @MainActor in await WarningSubscriptions.shared.refresh(accountChanged: true) }
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification)
        async -> UNNotificationPresentationOptions {
        if let target = WarningRoute.target(from: notification.request.content.userInfo) {
            await pushHandler.handle(subscription: target.subscription, place: target.place)
        }
        return [.banner, .list, .sound]
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse) async {
        guard response.actionIdentifier == UNNotificationDefaultActionIdentifier,
              let target = WarningRoute.target(from: response.notification.request.content.userInfo) else { return }
        await pushHandler.handle(subscription: target.subscription, place: target.place)
        await open(subscription: target.subscription, place: target.place)
    }

    @MainActor private func open(subscription: String?, place: String?) async {
        guard let id = WarningRoute.placeID(subscription: subscription, place: place),
              WarningFilter.places.contains(id),
              let url = URL(string: "weatherconsensus://warning/\(id)") else { return }
        #if os(iOS)
        await UIApplication.shared.open(url)
        #else
        NSWorkspace.shared.open(url)
        #endif
    }
}

#if os(iOS)
extension WarningDelegate: UIApplicationDelegate {
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        start()
        return true
    }

    func application(_ application: UIApplication,
                     didReceiveRemoteNotification userInfo: [AnyHashable: Any],
                     fetchCompletionHandler completionHandler: @escaping (UIBackgroundFetchResult) -> Void) {
        // Not the async form: that sends the non-Sendable userInfo across actors (an error in Swift 6 mode).
        guard let target = WarningRoute.target(from: userInfo) else { return completionHandler(.noData) }
        let handler = pushHandler
        Task {
            let updated = await handler.handle(subscription: target.subscription, place: target.place)
            completionHandler(updated ? .newData : .noData)
        }
    }
}
#else
extension WarningDelegate: NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) { start() }

    func application(_ application: NSApplication, didReceiveRemoteNotification userInfo: [String: Any]) {
        guard let target = WarningRoute.target(from: userInfo) else { return }
        let handler = pushHandler
        Task { await handler.handle(subscription: target.subscription, place: target.place) }
    }
}
#endif
