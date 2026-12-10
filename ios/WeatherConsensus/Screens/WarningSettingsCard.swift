import SwiftUI
#if os(iOS)
import UIKit
#endif

struct WarningSettingsCard: View {
    let saved: [ForecastChoice]
    private let store = WarningSubscriptions.shared
    @Environment(\.openURL) private var openURL

    var body: some View {
        SectionCard(title: String(localized: "Notifications")) {
            Text("Warnings come through iCloud. Your device must be signed in to iCloud.")
            Text("These choices apply to your iCloud devices.")
            ForEach(WarningFilter.places, id: \.self) { place in
                let filter = store.confirmed[WarningFilter.id(place, false)]
                if let choice = saved.first(where: { $0.placeID == place }) ?? (filter == nil ? nil : WarningRoute.choice(place)) {
                    Toggle(isOn: binding(filter != nil) { on in
                        await store.set(place: place, filter: on ? WarningFilter() : nil)
                    }) { Text(verbatim: choice.name) }
                    .disabled(!store.available || store.busy)
                    if let filter {
                        ForEach(WarningFilter.levels, id: \.self) { colour in
                            Toggle(isOn: binding(filter.colours.contains(colour)) { on in
                                var next = filter
                                if on { next.colours.insert(colour) } else { next.colours.remove(colour) }
                                await store.set(place: place, filter: next)
                            }) { Text(verbatim: label(colour)) }
                            .disabled(!store.available || store.busy)
                        }
                        Toggle("When a warning ends", isOn: binding(filter.ended) { on in
                            var next = filter
                            next.ended = on
                            await store.set(place: place, filter: next)
                        })
                        .disabled(!store.available || store.busy)
                    }
                }
            }
            #if DEBUG
            Toggle("Test warnings", isOn: binding(store.confirmed[WarningFilter.id("kitimat", true)] != nil) { on in
                await store.set(place: "kitimat", test: true, filter: on ? WarningFilter() : nil)
            }).disabled(!store.available || store.busy)
            #endif
            if store.needsPermission && store.available {
                Button("Allow notifications on this device") { Task { await store.allowOnDevice() } }
                    .disabled(store.busy)
            }
            if store.denied {
                Text("Notifications are turned off on this device.")
                Button("Open notification settings") {
                    #if os(iOS)
                    if let url = URL(string: UIApplication.openNotificationSettingsURLString) { openURL(url) }
                    #else
                    if let url = URL(string: "x-apple.systempreferences:com.apple.Notifications-Settings.extension") { openURL(url) }
                    #endif
                }
            }
            if let message = store.message {
                Text(verbatim: message)
                Button("Try again") { Task { await store.refresh() } }.disabled(store.busy)
            }
        }
        .task { await store.refresh() }
    }

    private func binding(_ value: Bool, change: @escaping (Bool) async -> Void) -> Binding<Bool> {
        Binding(get: { value }, set: { new in Task { await change(new) } })
    }

    private func label(_ colour: String) -> String {
        switch colour {
        case "yellow": String(localized: "Yellow")
        case "orange": String(localized: "Orange")
        default: String(localized: "Red")
        }
    }
}
