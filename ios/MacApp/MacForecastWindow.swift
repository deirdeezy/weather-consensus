import AppKit
import SwiftUI

/// Weather and Consensus follow the place in the sidebar; Marine is its own area (owner, to-do #74, 3 Dec 2026).
enum MacForecastPage: String, CaseIterable { case weather = "Weather", consensus = "Consensus", marine = "Marine" }

struct MacForecastWindow: View {
    @Bindable var session: MacForecastSession
    @State private var visible = false
    @Environment(\.scenePhase) private var phase
    private var places: PlaceSelection { session.places }

    var body: some View {
        MacWindowContent(session: session, page: $session.page)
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
                    #if DEBUG
                    Task { await WarningSubscriptions.shared.refresh() }
                    #endif
                    places.enteredForeground()
                    Task { await session.model.refreshIfDue() }
                } else if phase == .background { places.cancelFix() }
            }
            // Choosing a place loads it at once, even before the window counts as visible (lead, 10 Dec 2026):
            // a searched town has no saved copy, so waiting for the visibility check left "No forecast yet".
            .onChange(of: places.choice) { _, choice in
                session.show(choice)
                Task { await session.model.refreshIfDue() }
            }
            .onChange(of: session.widgetPreferences, initial: true) { _, prefs in prefs.publish() }
            .onOpenURL { url in
                if let choice = WarningRoute.choice(url: url) {
                    session.show(choice)
                    session.page = .weather
                    Task { await session.model.refreshIfDue() }
                    return
                }
                if let route = WidgetRoute(url), session.open(route) { session.page = .weather }
                else if url == AboutText.openMeteoURL { NSWorkspace.shared.open(url) }
            }
    }
}

/// The window (Mac redesign, owner, 4 Dec 2026): one living sky runs behind everything, title bar included, with
/// the places list and the page switcher as translucent cedar green panels in the cards' own language. No grey sidebar or
/// bar. The sky is the selected place's, as on the phone; the pages draw none of their own here (`drawsScreenSky`).
struct MacWindowContent: View {
    @Bindable var session: MacForecastSession
    @Binding var page: MacForecastPage
    @State private var query = ""
    @Environment(\.openSettings) private var openSettings
    @Environment(\.nowOverride) private var nowOverride
    private var places: PlaceSelection { session.places }

    /// The places panel starts below the window's close, minimise and zoom buttons, which sit on the sky, so they
    /// never cut into its corner (owner, 5 Dec 2026).
    static let titleBarInset: CGFloat = 46
    static let sidebarWidth: CGFloat = 248

    var body: some View {
        HStack(spacing: 0) {
            sidebar
                .frame(width: Self.sidebarWidth)
                .padding(.leading, 10).padding(.bottom, 10).padding(.top, Self.titleBarInset)
            VStack(spacing: 0) {
                MacPageSwitcher(page: $page)
                    .padding(.top, 10).padding(.bottom, 6)
                    .frame(maxWidth: .infinity)
                GeometryReader { area in
                    Group {
                        switch page {
                        case .weather:
                            WeatherScreen(model: session.model, openConsensus: { page = .consensus },
                                          openCredits: credits)
                        case .consensus:
                            ConsensusScreen(model: session.model, openCredits: credits)
                        case .marine:
                            MarineScreen(store: session.marineStore, skyForecast: session.model.forecast)
                        }
                    }
                    .id(ObjectIdentifier(session.model))
                    .environment(\.wideForecastDetail, area.size.width >= 820)
                }
            }
        }
        .ignoresSafeArea(.container, edges: .top)
        .background {
            TimelineView(.everyMinute) { context in
                let style = SkyStyle.current(for: session.model.forecast, now: nowOverride ?? context.date,
                                             living: session.settings.livingSky)
                SkyView(style: style, maxScale: 1.6)
            }
            .ignoresSafeArea()
        }
        .environment(\.drawsScreenSky, false)
        .environment(\.unitChoice, session.settings.units)
        .environment(\.livingSky, session.settings.livingSky)
    }

    private func credits() {
        session.settingsPath = [.credits]
        openSettings()
    }

    @ViewBuilder
    private func placeRows(_ title: LocalizedStringKey, _ items: [ForecastChoice], clearQueryOnSelect: Bool = false) -> some View {
        if !items.isEmpty {
            Text(title)
                .font(.inter(11.5, .extraBold, relativeTo: .caption))
                .tracking(0.9)
                .textCase(.uppercase)
                .foregroundStyle(Color(Palette.textSecondary))
                .padding(.horizontal, 10).padding(.top, 10).padding(.bottom, 2)
                .accessibilityAddTraits(.isHeader)
            ForEach(items, id: \.listID) { item in
                let id = item.placeID
                MacPlaceRow(name: item.name, selected: session.model.matches(item)) {
                    places.select(item)
                    session.show(item)
                    if clearQueryOnSelect { query = "" }
                }
                .contextMenu {
                    if let id {
                        Button(session.savedIDs.contains(id) ? "Remove from saved places" : "Save place") {
                            session.toggleSaved(id)
                        }
                    }
                }
            }
        }
    }

    private var searchField: some View {
        HStack(spacing: 7) {
            Image(systemName: "magnifyingglass")
                .font(.system(size: 13, weight: .semibold))
                .foregroundStyle(Color(Palette.textSecondary))
                .accessibilityHidden(true)
            TextField(text: $query, prompt: Text("Search for a town or city").foregroundStyle(Color(Palette.textSecondary))) {
                Text("Search for a town or city")
            }
            .textFieldStyle(.plain)
            .font(.inter(14, .medium, relativeTo: .body))
            .foregroundStyle(.white)
            .onSubmit { Task { await places.searchTowns(query) } }
            .onChange(of: query) { places.clearSearch() }
            if !query.isEmpty {
                Button { query = "" } label: {
                    Image(systemName: "xmark.circle.fill")
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(Color(Palette.textSecondary))
                }
                .buttonStyle(.plain)
                .accessibilityLabel(Text("Clear search"))
            }
        }
        .padding(.horizontal, 10)
        .frame(height: 34)
        .background(RoundedRectangle(cornerRadius: 11, style: .continuous).fill(CardFill.tileColor))
        .overlay(RoundedRectangle(cornerRadius: 11, style: .continuous).strokeBorder(Color.white.opacity(0.1)))
    }

    /// The logo, app name and tagline at the top of the sidebar (owner, 10 Dec 2026: the Mac main screen showed
    /// no branding). Clicking it opens About in Settings.
    private var brandHeader: some View {
        Button {
            session.settingsPath = [.about]
            openSettings()
        } label: {
            HStack(spacing: 10) {
                AppMark().frame(width: 38, height: 38)
                VStack(alignment: .leading, spacing: 1) {
                    Text(verbatim: "Weather Consensus")
                        .font(.inter(16, .extraBold, relativeTo: .headline))
                        .foregroundStyle(.white)
                        .lineLimit(1).minimumScaleFactor(0.8)
                    Text(verbatim: AboutText.tagline)
                        .font(.inter(11.5, .regular, relativeTo: .caption))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .padding(.horizontal, 4).padding(.bottom, 4)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .help(Text("About Weather Consensus", comment: "Mac sidebar brand header tooltip"))
        .accessibilityHint(Text("Opens About", comment: "VoiceOver hint on the Settings brand header"))
    }

    private var sidebar: some View {
        VStack(alignment: .leading, spacing: 12) {
            brandHeader
            Divider().overlay(Color.white.opacity(0.12))
            Text("Places")
                .font(.inter(24, .extraBold, relativeTo: .title))
                .tracking(-0.24)
                .padding(.horizontal, 4)
                .accessibilityAddTraits(.isHeader)
            searchField
            let search = PlaceSearchState(places: places, query: query)
            ScrollView {
                VStack(alignment: .leading, spacing: 2) {
                    if search.query.isEmpty, places.choice.placeID == nil {
                        placeRows("Selected forecast", [places.choice])
                    }
                    placeRows("Saved places", search.matches.filter { session.savedIDs.contains($0.placeID ?? "") })
                    placeRows("More places", search.matches.filter { !session.savedIDs.contains($0.placeID ?? "") })
                    if search.showsNoLocalMatches {
                        Text("None of your places match. Press Return to search Apple Maps.")
                            .font(.inter(13, .medium, relativeTo: .footnote))
                            .foregroundStyle(Color(Palette.textSecondary))
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.horizontal, 10).padding(.vertical, 6)
                    }
                    if search.showsAppleMapsAction {
                        Button { Task { await places.searchTowns(query) } } label: {
                            HStack(spacing: 9) {
                                Image(systemName: "map")
                                    .font(.system(size: 15, weight: .semibold))
                                    .foregroundStyle(Color(Palette.link))
                                    .accessibilityHidden(true)
                                Text("Search Apple Maps")
                                    .font(.inter(14, .bold, relativeTo: .body))
                                    .foregroundStyle(Color(Palette.link))
                                    .lineLimit(1)
                                Spacer(minLength: 0)
                            }
                            .padding(.horizontal, 10)
                            .frame(minHeight: 36)
                            .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(CardFill.tileColor))
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .padding(.top, 6)
                    }
                    if let note = search.searchNote {
                        Text(verbatim: note)
                            .font(.inter(13, .medium, relativeTo: .footnote))
                            .foregroundStyle(Color(Palette.textSecondary))
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.horizontal, 10).padding(.vertical, 6)
                    }
                    placeRows("Apple Maps", search.towns, clearQueryOnSelect: true)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .scrollIndicators(.never)
            if let note = places.catalogueNote {
                Text(note).font(.inter(12, .medium, relativeTo: .caption)).foregroundStyle(Color(Palette.textBody))
            }
            Rectangle().fill(Color.white.opacity(0.12)).frame(height: 1)
            Button { places.requestFix { session.show(places.choice) } } label: {
                Label("Use current location", systemImage: "location.fill")
                    .font(.inter(14, .bold, relativeTo: .body))
                    .foregroundStyle(Color(Palette.link))
                    .padding(.horizontal, 12)
                    .frame(maxWidth: .infinity, minHeight: 34, alignment: .leading)
                    .background(Capsule().fill(CardFill.tileColor))
                    .contentShape(Capsule())
            }
            .buttonStyle(.plain)
            Toggle(isOn: Binding(get: { places.following }, set: { places.setFollowing($0) { session.show(places.choice) } })) {
                Text("Follow me").font(.inter(14, .semibold, relativeTo: .body))
            }
            .toggleStyle(.switch)
            .controlSize(.small)
            .tint(Color(Palette.tierHigh))
            .padding(.horizontal, 4)
            Text(places.locationNote ?? String(localized: "Get the forecast for where you are."))
                .font(.inter(12, .medium, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
                .padding(.horizontal, 4)
        }
        .padding(.horizontal, 10)
        .padding(.top, 14)
        .padding(.bottom, 14)
        .frame(maxHeight: .infinity, alignment: .top)
        .foregroundStyle(.white)
        .background(MacPanelBackground(cornerRadius: 18))
    }
}

/// A translucent cedar green panel over the sky: the cards' cedar green, letting a little of the sky's colour through.
struct MacPanelBackground: View {
    var cornerRadius: CGFloat = 24

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        shape.fill(CardFill.glass(CardFill.brightSkyOpacity).color)
            .overlay(shape.strokeBorder(Color.white.opacity(0.12)))
            .shadow(color: Color(Palette.ink).opacity(0.22), radius: 12, y: 8)
    }
}

/// One place in the panel: the selected one on the open-row cedar green, others light up under the pointer.
struct MacPlaceRow: View {
    let name: String
    let selected: Bool
    let action: () -> Void
    @State private var hovering = false

    var body: some View {
        Button(action: action) {
            HStack(spacing: 9) {
                Image(systemName: selected ? "location.circle.fill" : "location.circle")
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundStyle(selected ? Color(Palette.nowMarker) : Color(Palette.textSecondary))
                    .accessibilityHidden(true)
                Text(verbatim: name)
                    .font(.inter(15, selected ? .bold : .semibold, relativeTo: .body))
                    .lineLimit(1)
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 10)
            .frame(minHeight: 36)
            .background {
                let shape = RoundedRectangle(cornerRadius: 12, style: .continuous)
                if selected {
                    shape.fill(Color(Palette.rowOpen)).overlay(shape.strokeBorder(Color.white.opacity(0.16)))
                } else if hovering {
                    shape.fill(Color.white.opacity(0.07))
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .onHover { hovering = $0 }
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

/// Weather, Consensus and Marine as one cedar green capsule at the top of the window; the open page on white.
/// Command-1, 2 and 3 switch pages.
struct MacPageSwitcher: View {
    @Binding var page: MacForecastPage

    var body: some View {
        HStack(spacing: 2) {
            ForEach(Array(MacForecastPage.allCases.enumerated()), id: \.element) { index, item in
                let selected = page == item
                Button { page = item } label: {
                    HStack(spacing: 6) {
                        icon(item).frame(width: 18, height: 16).accessibilityHidden(true)
                        Text(LocalizedStringKey(item.rawValue))
                            .font(.inter(14, .bold, relativeTo: .body))
                    }
                    .foregroundStyle(selected ? Color(Palette.ink) : .white)
                    .padding(.horizontal, 14)
                    .frame(height: 30)
                    .background { if selected { Capsule().fill(.white) } }
                    .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .keyboardShortcut(KeyEquivalent(Character(String(index + 1))), modifiers: .command)
                .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
        .padding(4)
        .background(MacPanelBackground(cornerRadius: 19))
        .accessibilityElement(children: .contain)
        .accessibilityLabel(Text("Forecast view"))
        .animation(.snappy(duration: 0.2), value: page)
    }

    @ViewBuilder
    private func icon(_ item: MacForecastPage) -> some View {
        switch item {
        case .weather: Image(systemName: "cloud.sun.fill").font(.system(size: 13, weight: .semibold))
        case .consensus: ConsensusRings()
        case .marine: Image(systemName: "water.waves").font(.system(size: 13, weight: .bold))
        }
    }
}

/// The Consensus tab's glyph from the phone (`ConsensusGlyph`): three overlapping rings.
private struct ConsensusRings: View {
    var body: some View {
        Canvas { context, size in
            let s = min(size.width / 28, size.height / 24)
            for (x, y) in [(9.0, 9.0), (19.0, 9.0), (14.0, 16.0)] {
                let rect = CGRect(x: (x - 6.2) * s, y: (y - 6.2) * s, width: 12.4 * s, height: 12.4 * s)
                context.stroke(Path(ellipseIn: rect), with: .foreground, lineWidth: 1.9 * s)
            }
        }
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
