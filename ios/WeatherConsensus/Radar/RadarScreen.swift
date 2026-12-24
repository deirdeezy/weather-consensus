#if os(iOS)
import SwiftUI
import Network

struct RadarScreen: View {
    let place: ForecastChoice
    let timeZone: TimeZone
    /// The forecast the other tabs draw their sky from, so the sky and header match theirs.
    var skyForecast: PlaceForecast? = nil

    @ForecastColumns private var wide
    @Environment(\.unitChoice) private var units
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.nowOverride) private var nowOverride
    @Environment(\.livingSky) private var livingSky
    @Environment(\.drawsScreenSky) private var drawsScreenSky
    @State private var frames: [Date] = []
    @State private var index = 0
    @State private var playing = false
    @State private var mapState: RadarMapState = .loading
    @State private var attempt = 0
    @State private var offline = false

    private var unavailable: Bool { offline || mapState == .failed }

    var body: some View {
        TimelineView(.everyMinute) { clock in
            let style = skyStyle(now: nowOverride ?? clock.date)
            GeometryReader { geometry in
                VStack(alignment: .leading, spacing: 12) {
                    header(style: style)
                    if let newest = frames.last, frames.indices.contains(index) {
                        let frame = frames[index]
                        Card(padding: EdgeInsets(top: 10, leading: 10, bottom: 10, trailing: 10)) {
                            map(frame: frame, newest: newest)
                                .frame(height: min(520, max(220, geometry.size.height * 0.42)))
                                .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
                        }
                        ScrollView {
                            VStack(alignment: .leading, spacing: 12) {
                                controlsCard(frame: frame, newest: newest)
                                legendCard
                                quietFooter
                                BrandSignOff()
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.bottom, 24)
                        }
                        .scrollIndicators(.hidden)
                    } else {
                        Spacer(minLength: 0)
                        Card(padding: EdgeInsets(top: 24, leading: 16, bottom: 24, trailing: 16)) {
                            status
                                .frame(maxWidth: .infinity)
                        }
                        Spacer(minLength: 0)
                        quietFooter
                        BrandSignOff()
                            .padding(.bottom, 16)
                    }
                }
                .environment(\.cardFill, .on(style))
                .padding(.horizontal, 16)
                .padding(.top, 8)
                .frame(maxWidth: wide ? 1100 : 640)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
            }
            .background { if drawsScreenSky { PageSky(style: style) } }
            .forecastSurface(style.theme, sky: style)
        }
        .foregroundStyle(.white)
        .font(.inter(16))
        .tint(CedarSkyTheme.blue.color)
        .task {
            let monitor = NWPathMonitor()
            defer { monitor.cancel() }
            for await path in monitor {
                guard !Task.isCancelled else { return }
                offline = path.status == .unsatisfied
                if offline { playing = false }
            }
        }
        .task(id: attempt) {
            do {
                let bytes = try await RadarWMS.fetch(RadarWMS.capabilities)
                let scans = try RadarWMS.frames(bytes)
                try Task.checkCancellation()
                index = scans.count - 1
                frames = scans
            } catch {
                if !Task.isCancelled { mapState = .failed }
            }
        }
        .task(id: playing && mapState == .ready) {
            guard playing && mapState == .ready else { return }
            do { try await Task.sleep(for: .seconds(1)) } catch { return }
            guard !Task.isCancelled, playing, mapState == .ready, !frames.isEmpty else { return }
            select((index + 1) % frames.count)
        }
        .onChange(of: reduceMotion) { _, reduced in if reduced { playing = false } }
    }

    private func skyStyle(now: Date) -> SkyStyle {
        SkyStyle.current(for: skyForecast, now: now, living: livingSky)
    }

    private func header(style: SkyStyle) -> some View {
        HStack(spacing: 12) {
            PlaceTitlePill(name: place.name, style: style)
            Spacer(minLength: 0)
        }
    }

    private func map(frame: Date, newest: Date) -> some View {
        ZStack {
            RadarMap(place: place, frame: frame,
                     accessibilityTitle: String(localized: "Radar map. Newest scan \(time(newest)).")) { state in
                guard frames.indices.contains(index), frames[index] == frame else { return }
                mapState = state
                if state == .failed { playing = false }
            }
            .id(attempt)
            if unavailable {
                status
                    .padding(16)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(CedarSkyTheme.navy.color.opacity(0.94))
            } else if mapState == .loading {
                BrandLoader(caption: String(localized: "Loading radar…"), size: 18, captionColor: .white, axis: .horizontal)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .background(Capsule().fill(CedarSkyTheme.navy.color.opacity(0.92)))
                    .allowsHitTesting(false)
            }
        }
    }

    private func controlsCard(frame: Date, newest: Date) -> some View {
        Card(padding: EdgeInsets(top: 14, leading: 16, bottom: 14, trailing: 16)) {
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 6) {
                    Text("Scan at \(time(frame))")
                        .font(.inter(17, .extraBold, relativeTo: .headline))
                        .monospacedDigit()
                        .fixedSize(horizontal: false, vertical: true)
                    CardInfoButton(info: CardInfo(
                        title: String(localized: "Radar coverage", comment: "Title of the info popup beside the radar scan time"),
                        accessibilityLabel: String(localized: "About radar coverage", comment: "VoiceOver label for the info button beside the radar scan time"),
                        lines: [String(localized: "Hatching shows where radar coverage is unavailable.")]
                    ))
                    Spacer(minLength: 0)
                }
                TimelineView(.periodic(from: .now, by: 30)) { clock in
                    let minutes = max(0, Int(clock.date.timeIntervalSince(newest) / 60))
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Newest scan \(minutes) min ago")
                            .font(.inter(12.5, .semibold, relativeTo: .caption))
                            .foregroundStyle(CedarSkyTheme.secondary)
                        if RadarWMS.stale(newest, now: clock.date) {
                            Label {
                                Text("Radar is stale. The newest scan is over 30 minutes old.")
                                    .font(.inter(13, .bold, relativeTo: .footnote))
                                    .foregroundStyle(.white)
                                    .fixedSize(horizontal: false, vertical: true)
                            } icon: {
                                Image(systemName: "exclamationmark.circle")
                                    .foregroundStyle(Color(Palette.tierMedium))
                            }
                        }
                    }
                }
                HStack(spacing: 12) {
                    Button {
                        playing.toggle()
                    } label: {
                        Image(systemName: playing ? "pause.fill" : "play.fill")
                            .font(.system(size: 16, weight: .bold))
                            .foregroundStyle(.white)
                            .frame(width: 44, height: 44)
                            .background(Circle().fill(CardFill.tileColor))
                            .overlay(Circle().strokeBorder(Color.white.opacity(0.16)))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(playing ? Text("Pause radar") : Text("Play radar"))
                    .disabled(frames.count < 2 || unavailable)
                    Slider(value: Binding(get: { Double(index) }, set: { value in
                        playing = false
                        select(Int(value.rounded()))
                    }), in: 0...Double(max(1, frames.count - 1)), step: 1)
                    .frame(minHeight: 44)
                    .accessibilityLabel(Text("Radar scan time"))
                    .accessibilityValue(time(frame))
                    .disabled(frames.count < 2 || unavailable)
                }
            }
        }
    }

    private var legendCard: some View {
        let labels = RadarLegend.labels(units.rain)
        return Card(padding: EdgeInsets(top: 12, leading: 16, bottom: 12, trailing: 16)) {
            VStack(alignment: .leading, spacing: 8) {
                Text("Rain rate (\(RadarLegend.unit(units.rain)))")
                    .font(.inter(12.5, .extraBold, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 68), alignment: .leading)], alignment: .leading, spacing: 6) {
                    ForEach(labels.indices, id: \.self) { i in
                        HStack(spacing: 5) {
                            RoundedRectangle(cornerRadius: 3, style: .continuous)
                                .fill(RGB(RadarLegend.colours[i]).color)
                                .frame(width: 16, height: 12)
                                .accessibilityHidden(true)
                            Text(verbatim: "≥" + labels[i])
                                .font(.inter(12, .semibold, relativeTo: .caption))
                                .monospacedDigit()
                        }
                    }
                }
            }
        }
    }

    private var quietFooter: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(verbatim: AcknowledgementText.radar)
                .font(.inter(12.5, .bold, relativeTo: .caption))
                .foregroundStyle(Color.white)
                .fixedSize(horizontal: false, vertical: true)
            Text(verbatim: AcknowledgementText.radarUS)
                .font(.inter(12, .regular, relativeTo: .caption))
                .foregroundStyle(CedarSkyTheme.secondary)
                .fixedSize(horizontal: false, vertical: true)
            Link(destination: AcknowledgementText.ecccLicenceURL) {
                Text(verbatim: AcknowledgementText.radarLicence)
                    .font(.inter(12, .semibold, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.link.color)
                    .underline()
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(minHeight: 44, alignment: .leading)
                    .contentShape(Rectangle())
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 18, style: .continuous).fill(CedarSkyTheme.navy.color.opacity(0.92)))
    }

    private func select(_ next: Int) {
        guard next != index, frames.indices.contains(next) else { return }
        mapState = .loading
        index = next
    }

    private func time(_ date: Date) -> String {
        date.formatted(Date.FormatStyle(timeZone: timeZone).hour().minute().timeZone(.specificName(.short)))
    }

    @ViewBuilder private var status: some View {
        if unavailable {
            BrandEmptyState(
                title: offline ? String(localized: "Radar is offline.") : String(localized: "Radar images are unavailable."),
                message: "",
                action: .init(String(localized: "Retry")) {
                    playing = false
                    frames = []
                    index = 0
                    mapState = .loading
                    attempt += 1
                }
            )
        } else {
            BrandLoader(caption: String(localized: "Loading radar…"), captionColor: Color.white)
        }
    }
}
#endif
