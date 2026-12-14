import CloudKit
import Foundation
import Observation
import UserNotifications
#if os(iOS)
import UIKit
#else
import AppKit
#endif

struct WarningFilter: Equatable {
    nonisolated static let levels = ["yellow", "orange", "red"]
    nonisolated static let places = ["kitimat", "terrace", "lakelse-lake", "mk-bay-marina"]
    var colours = Set(levels)
    var ended = true

    nonisolated static func id(_ place: String, _ test: Bool) -> String { test ? "warn-test-kitimat" : "warn-\(place)" }

    func subscription(place: String, test: Bool = false) -> CKQuerySubscription {
        let sub = CKQuerySubscription(recordType: "WarningTransition", predicate: predicate(place: place, test: test),
                                      subscriptionID: Self.id(place, test), options: [.firesOnRecordCreation])
        sub.notificationInfo = Self.notificationInfo()
        return sub
    }

    /// The subscription's filter. Tests evaluate this one: CloudKit disables evaluation on the copy it keeps.
    func predicate(place: String, test: Bool = false) -> NSPredicate {
        let values = colours.sorted() + (ended ? ["ended"] : [])
        // Even with every choice off this remains an editable subscription.
        let levels = values.isEmpty ? ["disabled"] : values
        // CKQuery supports AND and IN. The writer indexes explicit ends separately from their official colour.
        var conditions = [
            NSPredicate(format: "placeID == %@", place),
            NSPredicate(format: "test == %@", NSNumber(value: test ? 1 : 0)),
            NSPredicate(format: "%K IN %@", ended ? "deliveryLevel" : "level", levels)
        ]
        if !ended { conditions.append(NSPredicate(format: "kind != %@", "ended")) }
        return NSCompoundPredicate(andPredicateWithSubpredicates: conditions)
    }

    static func notificationInfo() -> CKSubscription.NotificationInfo {
        let info = CKSubscription.NotificationInfo()
        info.titleLocalizationKey = "%1$@ %2$@ warning"
        info.titleLocalizationArgs = ["placeName", "level"]
        info.alertLocalizationKey = "warning.notification.body"
        info.alertLocalizationArgs = ["bodyPrefix", "headline"]
        info.subtitleLocalizationKey = "Data Source: Environment and Climate Change Canada"
        info.desiredKeys = ["placeID"]
        info.soundName = "default"
        info.shouldSendContentAvailable = true
        return info
    }

    // Read the account's saved choices without depending on predicateFormat ordering.
    static func read(_ sub: CKQuerySubscription, place: String, test: Bool = false) -> Self {
        // CloudKit disables evaluation on a subscription's predicate (it throws); a copy can opt back in.
        let filter = (sub.predicate.copy() as? NSPredicate) ?? NSPredicate(value: false)
        filter.allowEvaluation()
        func matches(_ kind: String, _ level: String) -> Bool {
            filter.evaluate(with: ["placeID": place, "kind": kind, "level": level,
                                          "deliveryLevel": kind == "ended" ? "ended" : level, "test": test ? 1 : 0] as [String: Any])
        }
        return Self(colours: Set(levels.filter { matches("new", $0) }), ended: matches("ended", "ended"))
    }
}

@MainActor protocol WarningClient {
    func account() async throws -> CKAccountStatus
    func fetch() async throws -> [String: WarningFilter]
    func change(place: String, test: Bool, from: WarningFilter?, to: WarningFilter?,
                isCurrent: @MainActor () -> Bool) async throws
}

private struct DevelopmentWarnings: WarningClient {
    enum Problem: Error { case unavailable, changed }

    private var container: CKContainer {
        get throws {
            #if DEBUG
            let env = ProcessInfo.processInfo.environment
            guard env["XCTestConfigurationFilePath"] == nil, env["XCODE_RUNNING_FOR_PREVIEWS"] != "1",
                  let id = Bundle.main.object(forInfoDictionaryKey: "CloudKitContainer") as? String,
                  id.hasPrefix("iCloud."), !id.contains("$") else { throw Problem.unavailable }
            return CKContainer(identifier: id)
            #else
            throw Problem.unavailable
            #endif
        }
    }

    func account() async throws -> CKAccountStatus { try await container.accountStatus() }
    func fetch() async throws -> [String: WarningFilter] {
        var result: [String: WarningFilter] = [:]
        for case let sub as CKQuerySubscription in try await container.publicCloudDatabase.allSubscriptions() {
            guard sub.recordType == "WarningTransition" else { continue }
            for place in WarningFilter.places where sub.subscriptionID == WarningFilter.id(place, false) {
                result[sub.subscriptionID] = WarningFilter.read(sub, place: place)
            }
            #if DEBUG
            if sub.subscriptionID == WarningFilter.id("kitimat", true) {
                result[sub.subscriptionID] = WarningFilter.read(sub, place: "kitimat", test: true)
            }
            #endif
        }
        return result
    }

    func change(place: String, test: Bool, from: WarningFilter?, to: WarningFilter?,
                isCurrent: @MainActor () -> Bool) async throws {
        let db = try container.publicCloudDatabase
        let id = WarningFilter.id(place, test)
        // On reinstall or a second device, only edit the selected subscription.
        let observed = try await fetch()[id]
        guard isCurrent() else { throw CancellationError() }
        if observed == to { return }
        guard observed == from else { throw Problem.changed }
        if observed != nil { _ = try await db.deleteSubscription(withID: id) }
        guard isCurrent() else { throw CancellationError() }
        if let to { _ = try await db.save(to.subscription(place: place, test: test)) }
    }
}

@Observable @MainActor final class WarningSubscriptions {
    static let shared = WarningSubscriptions(client: DevelopmentWarnings(), permission: { ask in
        let center = UNUserNotificationCenter.current()
        if ask, await center.notificationSettings().authorizationStatus == .notDetermined {
            _ = try await center.requestAuthorization(options: [.alert, .sound])
        }
        return await center.notificationSettings().authorizationStatus
    }, register: {
        #if os(iOS)
        UIApplication.shared.registerForRemoteNotifications()
        #else
        NSApp.registerForRemoteNotifications()
        #endif
    })

    private let client: any WarningClient
    private let permission: (Bool) async throws -> UNAuthorizationStatus
    private let register: () -> Void
    private var generation = 0
    private(set) var available = false
    private(set) var needsPermission = false
    private(set) var denied = false
    private(set) var busy = false
    private(set) var message: String?
    private(set) var confirmed: [String: WarningFilter] = [:]

    init(client: any WarningClient, permission: @escaping (Bool) async throws -> UNAuthorizationStatus,
         register: @escaping () -> Void) {
        self.client = client
        self.permission = permission
        self.register = register
    }

    func refresh(accountChanged: Bool = false) async {
        if busy && !accountChanged { return }
        generation += 1
        let request = generation
        busy = true
        if accountChanged {
            available = false
            needsPermission = false
            denied = false
            confirmed = [:]
        }
        defer { if request == generation { busy = false } }
        do {
            let account = try await client.account()
            guard generation == request else { return }
            available = account == .available
            guard available else {
                confirmed = [:]
                denied = false
                message = account == .noAccount ? String(localized: "You are signed out of iCloud. Forecasts still work.")
                                                : String(localized: "iCloud is unavailable. Forecasts still work.")
                return
            }
            let status = try await permission(false)
            // Register before talking to CloudKit so it holds this device's current push address.
            if status == .authorized { register() }
            let rows = try await client.fetch()
            guard generation == request else { return }
            confirmed = rows
            denied = status == .denied
            needsPermission = status == .notDetermined && !rows.isEmpty
            message = nil
        } catch {
            guard generation == request else { return }
            confirmed = [:]
            available = false
            message = String(localized: "Warning settings could not be loaded.")
        }
    }

    func allowOnDevice() async {
        // The user's other device may have already created the subscription.
        guard let (id, filter) = confirmed.sorted(by: { $0.key < $1.key }).first else { return }
        let test = id == WarningFilter.id("kitimat", true)
        await set(place: test ? "kitimat" : String(id.dropFirst("warn-".count)), test: test, filter: filter)
    }

    func set(place: String, test: Bool = false, filter: WarningFilter?) async {
        guard available, !busy, WarningFilter.places.contains(place), !test || place == "kitimat" else { return }
        let request = generation
        busy = true
        defer { if request == generation { busy = false } }
        let id = WarningFilter.id(place, test)
        do {
            if filter != nil {
                let status = try await permission(true)
                guard generation == request else { return }
                denied = status == .denied
                needsPermission = status == .notDetermined
                guard status == .authorized else { return }
                register()
            }
            try await client.change(place: place, test: test, from: confirmed[id], to: filter) {
                self.generation == request
            }
            guard generation == request else { return }
            confirmed[id] = filter
            message = nil
        } catch {
            guard generation == request else { return }
            // A failed replacement can follow a successful delete.
            let rows = try? await client.fetch()
            guard generation == request else { return }
            confirmed = rows ?? [:]
            available = rows != nil
            message = String(localized: "Warning settings could not be saved.")
        }
    }
}
