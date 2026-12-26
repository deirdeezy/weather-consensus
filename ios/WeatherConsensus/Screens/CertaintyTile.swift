import SwiftUI

/// The Certainty tile above the sun and moon (owner, 26 Dec 2026): the logo and "Adaptive Consensus" on top, then the
/// sources circling the live globe with the Certainty of tomorrow's high inside it (`OrbitScene`). Same tile as
/// `renderCertaintyTile` on the web.
struct CertaintyTile: View {
    let day: PlaceForecast.Day
    let title: String
    let noStation: Bool
    /// The place and Certainty: the number counts up once for each, not on every visit to the page.
    private let key: String
    private static var shown: String?

    @State private var counts: Bool
    @State private var showsDetails = false
    @ScaledMetric(relativeTo: .headline) private var type = 1.0
    @Environment(\.unitChoice) private var units

    init(day: PlaceForecast.Day, title: String, place: String, noStation: Bool) {
        self.day = day
        self.title = title
        self.noStation = noStation
        key = "\(place) \(day.certainty ?? 0)"
        _counts = State(initialValue: Self.shown != key)
    }

    /// Whole percent, never 100. Nil where nothing was measured.
    static func share(_ day: PlaceForecast.Day, noStation: Bool) -> Int? {
        guard !noStation, day.highScored, let certainty = day.certainty else { return nil }
        return min(99, max(0, certainty))
    }

    var body: some View {
        if let layout = WaveLayout(day) {
            let zoom = min(1.25, max(1, type)) // bigger with the reader's type, and still inside the narrowest phone
            let scene = OrbitScene(sources: layout.sources.map { .init(color: Palette.source($0.id), weight: $0.weight) },
                                   share: Self.share(day, noStation: noStation), word: String(localized: "Certainty"),
                                   counts: counts, zoom: zoom)
            Button { showsDetails = true } label: {
                FrameClock(make: { LayerSceneView<OrbitScene>() }) { $0.scene = scene }
                    .frame(width: OrbitScene.size.width * zoom, height: OrbitScene.size.height * zoom)
                    .overlay(alignment: .top) {
                        HStack(spacing: 0) {
                            BrandCircles().frame(width: 21 * zoom, height: 21 * zoom)
                            Text("Adaptive Consensus").font(.custom(AppFont.Weight.bold.rawValue, fixedSize: 15 * zoom))
                                .lineLimit(1).minimumScaleFactor(0.9).padding(.leading, 6 * zoom)
                            Spacer(minLength: 3)
                            Image(systemName: "info.circle").font(.system(size: 14 * zoom))
                        }
                        .foregroundStyle(.white)
                        .padding(.leading, 12 * zoom).padding(.trailing, 10 * zoom).padding(.top, 11 * zoom)
                    }
                    .readingsGlassPanel().contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(Text(verbatim: WaveText.spoken(title, day: day, unit: units.temperature, noStation: noStation)))
            .accessibilityHint(Text("Shows tomorrow’s high and how the sources contribute."))
            .sheet(isPresented: $showsDetails) {
                InfoSheet { HighDetails(day: day, title: title, noStation: noStation) }
            }
            .onAppear { Self.shown = key }
            .id(key)
        }
    }
}
