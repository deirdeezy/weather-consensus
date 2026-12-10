import CloudKit
import Foundation
import SwiftUI
import UserNotifications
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
}

final class WarningDelegate: NSObject, UNUserNotificationCenterDelegate {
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
        async -> UNNotificationPresentationOptions { [.banner, .list, .sound] }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse) async {
        guard response.actionIdentifier == UNNotificationDefaultActionIdentifier,
              let query = CKNotification(fromRemoteNotificationDictionary: response.notification.request.content.userInfo)
                as? CKQueryNotification else { return }
        await open(subscription: query.subscriptionID, place: query.recordFields?["placeID"] as? String)
    }

    @MainActor private func open(subscription: String?, place: String?) async {
        let subscribed = WarningFilter.places.first(where: { subscription == WarningFilter.id($0, false) ||
            ($0 == "kitimat" && subscription == WarningFilter.id($0, true)) })
        guard let id = subscribed ?? place, WarningFilter.places.contains(id),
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
}
#else
extension WarningDelegate: NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) { start() }
}
#endif
