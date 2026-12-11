import SwiftUI
#if os(iOS)
import UIKit
#endif

struct WarningSettingsCard: View {
    let saved: [ForecastChoice]
    private let store = WarningSubscriptions.shared
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    private struct PlaceRow: Identifiable {
        let id: String
        let name: String
        let filter: WarningFilter?
    }

    private var placeRows: [PlaceRow] {
        WarningFilter.places.compactMap { place in
            let filter = store.confirmed[WarningFilter.id(place, false)]
            guard let choice = saved.first(where: { $0.placeID == place }) ?? (filter == nil ? nil : WarningRoute.choice(place)) else {
                return nil
            }
            return PlaceRow(id: place, name: choice.name, filter: filter)
        }
    }

    private var controlsDisabled: Bool {
        !store.available || store.busy
    }

    var body: some View {
        let places = placeRows
        let active = places.compactMap(\.filter)
        SectionCard(title: String(localized: "Notifications")) {
            Text("Warnings come through iCloud and reach your iCloud devices.")
                .font(.inter(13, .regular, relativeTo: .footnote))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 2)
                .padding(.bottom, 6)
            // Owner, 10 Dec 2026: say plainly that push is best effort (Apple and iCloud delivery can be late or lost).
            Text("Notifications can arrive late or not at all. No notification does not mean no warning. ECCC is the official source.")
                .font(.inter(13, .regular, relativeTo: .footnote))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.bottom, 10)

            if !places.isEmpty {
                RowDivider()
                ForEach(Array(places.enumerated()), id: \.element.id) { index, row in
                    if index > 0 { RowDivider() }
                    placeToggle(row)
                }
                if !active.isEmpty {
                    RowDivider()
                    coloursRow(active)
                    RowDivider()
                    endedToggle(active)
                }
            }

            #if DEBUG
            RowDivider()
            testToggle
            #endif

            if store.needsPermission && store.available {
                RowDivider()
                linkButton(String(localized: "Allow notifications on this device"), disabled: store.busy) {
                    Task { await store.allowOnDevice() }
                }
            }

            if store.denied {
                RowDivider()
                VStack(alignment: .leading, spacing: 2) {
                    statusLine(String(localized: "Notifications are turned off on this device."),
                               systemImage: "bell.slash")
                        .padding(.top, 10)
                    linkButton(String(localized: "Open notification settings"), external: true) {
                        #if os(iOS)
                        if let url = URL(string: UIApplication.openNotificationSettingsURLString) { openURL(url) }
                        #else
                        if let url = URL(string: "x-apple.systempreferences:com.apple.Notifications-Settings.extension") { openURL(url) }
                        #endif
                    }
                }
            }

            if let message = store.message {
                RowDivider()
                VStack(alignment: .leading, spacing: 2) {
                    statusLine(message, systemImage: "exclamationmark.circle")
                        .padding(.top, 10)
                    linkButton(String(localized: "Try again"), disabled: store.busy) {
                        Task { await store.refresh() }
                    }
                }
            }
        }
        .task { await store.refresh() }
    }

    private func placeToggle(_ row: PlaceRow) -> some View {
        Toggle(isOn: binding(row.filter != nil) { on in
            await store.set(place: row.id, filter: on ? WarningFilter() : nil)
        }) {
            SettingsRowLabel(title: row.name, showsChevron: false) {
                ChipIcon(systemImage: "exclamationmark.triangle", colours: ChipColours.orange)
            }
            .opacity(store.available ? 1 : 0.55)
        }
        .toggleStyle(.switch)
        .tint(Color(Palette.tierHigh))
        .environment(\.colorScheme, .dark)
        .disabled(controlsDisabled)
        .accessibilityLabel(Text(verbatim: Self.warningsLabel(row.name)))
    }

    private func coloursRow(_ active: [WarningFilter]) -> some View {
        Group {
            if dynamicTypeSize.isAccessibilitySize {
                coloursStacked(active)
            } else {
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 10) {
                        Text("Colours")
                            .font(.inter(16, .bold, relativeTo: .body))
                            .fixedSize()
                            .opacity(store.available ? 1 : 0.55)
                        Spacer(minLength: 8)
                        HStack(spacing: 8) { colourCapsules(active, fixed: true) }
                    }
                    coloursStacked(active)
                }
            }
        }
        .padding(.vertical, 8)
        .frame(minHeight: 60)
    }

    private func coloursStacked(_ active: [WarningFilter]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Colours")
                .font(.inter(16, .bold, relativeTo: .body))
                .fixedSize(horizontal: false, vertical: true)
                .opacity(store.available ? 1 : 0.55)
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 8) { colourCapsules(active, fixed: true) }
                VStack(alignment: .leading, spacing: 6) { colourCapsules(active, fixed: false) }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder
    private func colourCapsules(_ active: [WarningFilter], fixed: Bool) -> some View {
        ForEach(WarningFilter.levels, id: \.self) { colour in
            let selected = active.contains { $0.colours.contains(colour) }
            colourCapsule(colour, selected: selected, fixed: fixed)
        }
    }

    private func colourCapsule(_ colour: String, selected: Bool, fixed: Bool) -> some View {
        let level = AlertLevel(colour)
        let title = label(colour)
        let turnOn = !selected
        return Button {
            Task {
                await updateActivePlaces { next in
                    if turnOn { next.colours.insert(colour) } else { next.colours.remove(colour) }
                }
            }
        } label: {
            Text(verbatim: title)
                .font(.inter(13.5, .bold, relativeTo: .subheadline))
                .foregroundStyle(Color(selected ? level.text : Palette.textSecondary))
                .fixedSize(horizontal: fixed, vertical: true)
                .padding(.horizontal, 12)
                .padding(.vertical, 6)
                .frame(minHeight: 34)
                .background(Capsule().fill(selected ? Color(level.fill) : Color.clear))
                .overlay(Capsule().strokeBorder(selected ? Color.clear : Color(Self.outlineColour(level)), lineWidth: 1.5))
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(controlsDisabled)
        .opacity(store.available ? 1 : 0.55)
        .accessibilityLabel(Text(verbatim: Self.warningsLabel(title)))
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    private func endedToggle(_ active: [WarningFilter]) -> some View {
        Toggle(isOn: binding(active.contains { $0.ended }) { on in
            await updateActivePlaces { $0.ended = on }
        }) {
            Text("When a warning ends")
                .font(.inter(16, .bold, relativeTo: .body))
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .opacity(store.available ? 1 : 0.55)
        }
        .toggleStyle(.switch)
        .tint(Color(Palette.tierHigh))
        .environment(\.colorScheme, .dark)
        .disabled(controlsDisabled)
        .padding(.vertical, 8)
        .frame(minHeight: 60)
    }

    #if DEBUG
    private var testToggle: some View {
        Toggle(isOn: binding(store.confirmed[WarningFilter.id("kitimat", true)] != nil) { on in
            await store.set(place: "kitimat", test: true, filter: on ? WarningFilter() : nil)
        }) {
            SettingsRowLabel(title: String(localized: "Test warnings"), showsChevron: false) {
                ChipIcon(systemImage: "hammer", colours: ChipColours.grey)
            }
            .opacity(store.available ? 1 : 0.55)
        }
        .toggleStyle(.switch)
        .tint(Color(Palette.tierHigh))
        .environment(\.colorScheme, .dark)
        .disabled(controlsDisabled)
    }
    #endif

    private func statusLine(_ text: String, systemImage: String) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: systemImage)
                .font(.footnote.weight(.semibold))
                .foregroundStyle(Color(Palette.textSecondary))
                .accessibilityHidden(true)
            Text(verbatim: text)
                .font(.inter(13, .regular, relativeTo: .footnote))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func linkButton(_ title: String, external: Bool = false, disabled: Bool = false,
                            action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 6) {
                Text(verbatim: title)
                    .font(.inter(15, .bold, relativeTo: .body))
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                if external {
                    Image(systemName: "arrow.up.right")
                        .font(.system(size: 12, weight: .bold))
                        .accessibilityHidden(true)
                }
            }
            .foregroundStyle(Color(Palette.link))
            .frame(minHeight: 44, alignment: .leading)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(disabled)
        .opacity(disabled ? 0.5 : 1)
    }

    private func updateActivePlaces(_ mutate: (inout WarningFilter) -> Void) async {
        for place in WarningFilter.places {
            guard var next = store.confirmed[WarningFilter.id(place, false)] else { continue }
            mutate(&next)
            await store.set(place: place, filter: next)
            if !store.available || store.message != nil { break }
        }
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

    private static func warningsLabel(_ name: String) -> String {
        String(localized: "\(name) warnings", comment: "VoiceOver label for a warning switch or colour button.")
    }

    private static func outlineColour(_ level: AlertLevel) -> RGB {
        level == .red ? level.fill.mixed(with: Palette.white, 0.35) : level.fill
    }
}
