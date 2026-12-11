#if os(iOS)
import SwiftUI
import Network

struct RadarScreen: View {
    let place: ForecastChoice
    let timeZone: TimeZone
    @Environment(\.unitChoice) private var units
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var frames: [Date] = []
    @State private var index = 0
    @State private var playing = false
    @State private var mapState: RadarMapState = .loading
    @State private var attempt = 0
    @State private var offline = false

    private var unavailable: Bool { offline || mapState == .failed }

    var body: some View {
        GeometryReader { geometry in
            VStack(alignment: .leading, spacing: 8) {
                Text(verbatim: place.name).font(.inter(23, .extraBold, relativeTo: .title2)).accessibilityAddTraits(.isHeader)
                if let newest = frames.last, frames.indices.contains(index) {
                    TimelineView(.periodic(from: .now, by: 30)) { clock in
                        let minutes = max(0, Int(clock.date.timeIntervalSince(newest) / 60))
                        Text("Newest scan \(minutes) min ago")
                        if RadarWMS.stale(newest, now: clock.date) {
                            Text("Radar is stale. The newest scan is over 30 minutes old.").font(.callout.bold())
                        }
                    }
                    let frame = frames[index]
                    map(frame: frame, newest: newest)
                        .frame(height: min(560, geometry.size.height * 0.44))
                        .clipShape(.rect(cornerRadius: 12))
                    ScrollView {
                        VStack(alignment: .leading, spacing: 8) {
                            controls(frame: frame)
                            legend
                            credits
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }
                } else {
                    status.frame(maxWidth: .infinity, maxHeight: .infinity)
                    credits
                }
            }.padding(.horizontal).padding(.top, 8)
        }
        .background(Palette.cardInner.color.ignoresSafeArea())
        .foregroundStyle(.white)
        .font(.inter(16))
        .tint(Palette.link.color)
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
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(Palette.cardInner.color.opacity(0.95))
            } else if mapState == .loading {
                Text("Loading radar…")
                    .padding(8).background(Palette.cardInner.color, in: .capsule)
                    .allowsHitTesting(false)
            }
        }
    }

    @ViewBuilder private func controls(frame: Date) -> some View {
        Text("Hatching shows where radar coverage is unavailable.").font(.footnote)
        Text("Scan at \(time(frame))").font(.headline).monospacedDigit()
        HStack {
            Button {
                playing.toggle()
            } label: {
                Image(systemName: playing ? "pause.fill" : "play.fill")
                    .frame(minWidth: 44, minHeight: 44)
            }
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

    @ViewBuilder private var credits: some View {
        Text(verbatim: AcknowledgementText.radar).font(.footnote.bold())
        Text(verbatim: AcknowledgementText.radarUS).font(.footnote)
        Link(destination: AcknowledgementText.ecccLicenceURL) {
            Text(verbatim: AcknowledgementText.radarLicence)
                .font(.footnote).underline().frame(minHeight: 44).contentShape(Rectangle())
        }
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
            VStack {
                (offline ? Text("Radar is offline.") : Text("Radar images are unavailable.")).font(.headline)
                Button {
                    playing = false
                    frames = []
                    index = 0
                    mapState = .loading
                    attempt += 1
                } label: {
                    Text("Retry").frame(minWidth: 44, minHeight: 44)
                }.buttonStyle(.bordered)
            }
        } else {
            ProgressView("Loading radar…")
        }
    }

    private var legend: some View {
        let labels = RadarLegend.labels(units.rain)
        return VStack(alignment: .leading, spacing: 4) {
            Text("Rain rate (\(RadarLegend.unit(units.rain)))").font(.footnote.bold())
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 68), alignment: .leading)], alignment: .leading) {
                ForEach(labels.indices, id: \.self) { i in
                    HStack(spacing: 4) {
                        RoundedRectangle(cornerRadius: 2)
                            .fill(RGB(RadarLegend.colours[i]).color)
                            .frame(width: 16, height: 12)
                        Text(verbatim: "≥" + labels[i]).monospacedDigit()
                    }.font(.caption)
                }
            }
        }
    }
}
#endif
