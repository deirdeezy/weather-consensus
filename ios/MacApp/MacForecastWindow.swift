import AppKit
import SwiftUI

/// Weather and Consensus follow the place in the sidebar; Marine is its own area (owner, to-do #74, 3 Dec 2026).
enum MacForecastPage: String, CaseIterable { case weather = "Weather", consensus = "Consensus", marine = "Marine" }

struct MacForecastWindow: View {
    @Bindable var session: MacForecastSession
    @State var page: MacForecastPage = .weather
    @State private var visible = false
    @Environment(\.scenePhase) private var phase
    private var places: PlaceSelection { session.places }

    var body: some View {
        MacWindowContent(session: session, page: $page)
            .background { WindowVisibility { visible = $0 }.frame(width: 0, height: 0) }
            .task {
                async let catalogue: Void = places.loadCatalogue()
                await session.model.refreshIfDue()
                await catalogue
            }
            .task(id: visible ? ObjectIdentifier(session.model) : nil) {
                if visible { await session.model.recheckWhileVisible(atPublishTime: true) }
            }
            .onChange(of: phase, initial: true) { _, phase in
                if phase == .active {
                    places.enteredForeground()
                    Task { await session.model.refreshIfDue() }
                } else if phase == .background { places.cancelFix() }
            }
            .onChange(of: places.choice) { _, choice in session.show(choice) }
            .onChange(of: session.widgetPreferences, initial: true) { _, prefs in prefs.publish() }
            .onOpenURL { url in
                if let route = WidgetRoute(url), session.open(route) { page = .weather }
                else if url == AboutText.openMeteoURL { NSWorkspace.shared.open(url) }
            }
    }
}

struct MacWindowContent: View {
    @Bindable var session: MacForecastSession
    @Binding var page: MacForecastPage
    @State private var query = ""
    @Environment(\.openSettings) private var openSettings
    private var places: PlaceSelection { session.places }

    var body: some View {
        HStack(spacing: 0) {
            sidebar.frame(width: 214)
            Divider()
            VStack(spacing: 0) {
                Picker("Forecast view", selection: $page) {
                    ForEach(MacForecastPage.allCases, id: \.self) { Text(LocalizedStringKey($0.rawValue)).tag($0) }
                }
                .labelsHidden().pickerStyle(.segmented)
                .frame(maxWidth: 360).padding(10)
                GeometryReader { area in
                    Group {
                        switch page {
                        case .weather:
                            WeatherScreen(model: session.model, openConsensus: { page = .consensus },
                                          openCredits: credits, widgetAlert: $session.widgetAlert)
                        case .consensus:
                            ConsensusScreen(model: session.model, openCredits: credits)
                        case .marine:
                            MarineScreen(store: session.marineStore, skyForecast: session.model.forecast)
                        }
                    }
                    .id(session.model.placeID)
                    .environment(\.wideForecastDetail, area.size.width >= 860)
                }
            }
        }
        .background(Color(nsColor: .windowBackgroundColor))
        .environment(\.unitChoice, session.settings.units)
        .environment(\.livingSky, session.settings.livingSky)
    }

    private func credits() {
        session.settingsPath = [.credits]
        openSettings()
    }

    @ViewBuilder
    private func placeRows(_ title: LocalizedStringKey, _ items: [ForecastChoice]) -> some View {
        if !items.isEmpty {
            Text(title).font(.headline).padding(.top, 6)
            ForEach(items, id: \.placeID) { item in
                Button {
                    places.select(item)
                    session.show(item)
                } label: {
                    HStack {
                        Image(systemName: "mappin")
                        Text(item.name)
                        Spacer()
                        if session.model.placeID == item.placeID { Image(systemName: "checkmark") }
                    }
                    .padding(8).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .contextMenu {
                    if let id = item.placeID {
                        Button(session.savedIDs.contains(id) ? "Remove from saved places" : "Save place") {
                            session.toggleSaved(id)
                        }
                    }
                }
                .background(session.model.placeID == item.placeID ? Color.accentColor.opacity(0.18) : .clear,
                            in: RoundedRectangle(cornerRadius: 7))
            }
        }
    }

    private var sidebar: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Places").font(.inter(22, .bold))
            TextField("Search published places", text: $query)
                .textFieldStyle(.roundedBorder)
            let matches = places.matches(query)
            ScrollView {
                VStack(alignment: .leading, spacing: 3) {
                    placeRows("Saved places", matches.filter { session.savedIDs.contains($0.placeID ?? "") })
                    placeRows("Published places", matches.filter { !session.savedIDs.contains($0.placeID ?? "") })
                    if matches.isEmpty { Text("No matching published place.").foregroundStyle(.secondary) }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            if let note = places.catalogueNote { Text(note).font(.caption) }
            Divider()
            Button { places.requestFix() } label: { Label("Use current location", systemImage: "location") }
            Toggle("Follow me", isOn: Binding(get: { places.following }, set: { places.setFollowing($0) }))
            Text(places.locationNote ?? String(localized: "Find the nearest published place in your area."))
                .font(.caption).foregroundStyle(.secondary)
        }
        .padding(14)
        .background(Color(nsColor: .controlBackgroundColor))
    }
}

/// Occlusion follows this forecast window even when Settings or another application is active.
private struct WindowVisibility: NSViewRepresentable {
    let onChange: (Bool) -> Void

    func makeNSView(context: Context) -> Observer { Observer(onChange: onChange) }
    func updateNSView(_ view: Observer, context: Context) {}

    final class Observer: NSView {
        let onChange: (Bool) -> Void

        init(onChange: @escaping (Bool) -> Void) {
            self.onChange = onChange
            super.init(frame: .zero)
        }
        required init?(coder: NSCoder) { nil }

        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            NotificationCenter.default.removeObserver(self)
            if let window {
                NotificationCenter.default.addObserver(self, selector: #selector(update),
                    name: NSWindow.didChangeOcclusionStateNotification, object: window)
            }
            update()
        }

        @objc private func update() {
            let visible = window?.occlusionState.contains(.visible) == true
            Task { @MainActor in onChange(visible) }
        }
    }
}
