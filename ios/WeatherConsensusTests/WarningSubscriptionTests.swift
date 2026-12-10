import CloudKit
import Foundation
import Testing
import UserNotifications
@testable import WeatherConsensus

@MainActor
struct WarningSubscriptionTests {
    @Test func defaultsAndSelection() {
        let base = WarningFilter()
        #expect(base.colours == Set(["yellow", "orange", "red"]))
        #expect(base.ended)
        let selected = WarningFilter(colours: ["orange"], ended: true)
        let sub = selected.subscription(place: "terrace")
        #expect(sub.subscriptionID == "warn-terrace")
        #expect(sub.querySubscriptionOptions == [.firesOnRecordCreation])
        func matches(_ place: String, _ kind: String, _ level: String, _ test: Int = 0) -> Bool {
            selected.predicate(place: "terrace").evaluate(with: ["placeID": place, "kind": kind, "level": level, "deliveryLevel": kind == "ended" ? "ended" : level, "test": test] as [String: Any])
        }
        #expect(matches("terrace", "upgrade", "orange"))
        #expect(matches("terrace", "ended", "red"))
        #expect(!matches("terrace", "new", "yellow"))
        #expect(!matches("kitimat", "new", "orange"))
        #expect(!matches("terrace", "new", "orange", 1))
        #expect(WarningFilter.read(sub, place: "terrace") == selected)
        let quiet = WarningFilter(colours: ["yellow"], ended: false).subscription(place: "kitimat")
        let quietFilter = WarningFilter(colours: ["yellow"], ended: false).predicate(place: "kitimat")
        #expect(!quietFilter.evaluate(with: ["placeID": "kitimat", "kind": "ended", "level": "ended", "test": 0] as [String: Any]))
        let info = sub.notificationInfo
        #expect(info?.titleLocalizationArgs == ["placeName", "level"])
        #expect(info?.alertLocalizationArgs == ["bodyPrefix", "headline"])
        #expect(String(format: NSLocalizedString(info!.titleLocalizationKey!, comment: ""), "Terrace", "orange") == "Terrace orange warning")
        #expect(String(format: NSLocalizedString(info!.alertLocalizationKey!, comment: ""), "", "WIND") == "WIND")
        #expect(String(format: NSLocalizedString(info!.alertLocalizationKey!, comment: ""), "Warning ended: ", "WIND") == "Warning ended: WIND")
    }

    /// CloudKit locks a subscription's predicate against evaluation; reading saved choices back must still work
    /// (lead review, 10 Dec 2026: the first version crashed here).
    @Test func readsBackALockedSubscription() throws {
        let chosen = WarningFilter(colours: ["red"], ended: false)
        let data = try NSKeyedArchiver.archivedData(withRootObject: chosen.subscription(place: "kitimat"), requiringSecureCoding: true)
        let fetched = try #require(try NSKeyedUnarchiver.unarchivedObject(ofClass: CKQuerySubscription.self, from: data))
        #expect(WarningFilter.read(fetched, place: "kitimat") == chosen)
    }

    @Test func testChannelAndEmptySelection() {
        let test = WarningFilter().subscription(place: "kitimat", test: true)
        let testFilter = WarningFilter().predicate(place: "kitimat", test: true)
        #expect(test.subscriptionID == "warn-test-kitimat")
        let fields: [String: Any] = ["placeID": "kitimat", "kind": "new", "level": "red", "deliveryLevel": "red", "test": 1]
        #expect(testFilter.evaluate(with: fields))
        #expect(!WarningFilter().predicate(place: "kitimat").evaluate(with: fields))
        let off = WarningFilter(colours: [], ended: false)
        #expect(WarningFilter.read(off.subscription(place: "terrace"), place: "terrace") == off)
    }

    @Test func permissionIsRequestedOnlyWhenEnabling() async {
        let client = FakeWarningClient()
        var prompts = 0
        let store = WarningSubscriptions(client: client, permission: { ask in
            if ask { prompts += 1 }
            return ask ? .denied : .notDetermined
        }, register: { Issue.record("Registered after denial") })
        await store.refresh()
        #expect(prompts == 0)
        await store.set(place: "kitimat", filter: WarningFilter())
        #expect(prompts == 1 && store.denied && store.confirmed.isEmpty && client.rows.isEmpty)
    }

    @Test func restoresFromServerAndConfirmsOnlySuccessfulChanges() async {
        let client = FakeWarningClient()
        let store = WarningSubscriptions(client: client, permission: { _ in .authorized }, register: {})
        #expect(store.confirmed.isEmpty)
        client.rows["warn-terrace"] = WarningFilter(colours: ["red"], ended: false)
        await store.refresh()
        #expect(store.confirmed == client.rows)
        client.fail = true
        await store.set(place: "kitimat", filter: WarningFilter())
        #expect(store.confirmed["warn-kitimat"] == nil)
        client.fail = false
        await store.set(place: "kitimat", filter: WarningFilter())
        #expect(store.confirmed["warn-kitimat"] == WarningFilter())
        await store.set(place: "kitimat", filter: nil)
        #expect(store.confirmed == ["warn-terrace": WarningFilter(colours: ["red"], ended: false)])
        client.status = .noAccount
        await store.refresh()
        #expect(!store.available && store.confirmed.isEmpty)
    }
}

@MainActor private final class FakeWarningClient: WarningClient {
    var rows: [String: WarningFilter] = [:]
    var status: CKAccountStatus = .available
    var fail = false
    func account() async throws -> CKAccountStatus { status }
    func fetch() async throws -> [String: WarningFilter] { rows }
    func change(place: String, test: Bool, from: WarningFilter?, to: WarningFilter?,
                isCurrent: @MainActor () -> Bool) async throws {
        if fail { throw CocoaError(.fileWriteUnknown) }
        rows[WarningFilter.id(place, test)] = to
    }
}
