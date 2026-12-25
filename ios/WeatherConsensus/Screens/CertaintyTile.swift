import SwiftUI

/// The Certainty tile above the sun and moon (owner, 25 Dec 2026): the logo and "Adaptive consensus" on top, then the
/// live globe inside a ring filled to the Certainty of tomorrow's high. The ring's pieces are the sources, each as long
/// as its weight. The number stands beside it, set like the big temperature. Same tile as `renderCertaintyTile` on the web.
struct CertaintyTile: View {
    let day: PlaceForecast.Day
    let title: String
    let noStation: Bool
    /// The place and Certainty: the ring fills once for each, not on every visit to the page.
    private let key: String
    private static var shown: String?

    @State private var filled: Double
    @State private var showsDetails = false
    @Environment(\.unitChoice) private var units
    @Environment(\.dynamicTypeSize) private var type
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @ForecastColumns private var wide

    init(day: PlaceForecast.Day, title: String, place: String, noStation: Bool) {
        self.day = day
        self.title = title
        self.noStation = noStation
        key = "\(place) \(day.certainty ?? 0)"
        _filled = State(initialValue: Self.shown == key ? 1 : 0)
    }

    /// Whole percent, never 100. Nil where nothing was measured.
    static func share(_ day: PlaceForecast.Day, noStation: Bool) -> Int? {
        guard !noStation, day.highScored, let certainty = day.certainty else { return nil }
        return min(99, max(0, certainty))
    }

    var body: some View {
        if let layout = WaveLayout(day) {
            let share = Self.share(day, noStation: noStation), fill = reduceMotion ? 1 : filled
            let axis = type >= .xxLarge ? AnyLayout(VStackLayout(spacing: 12)) : AnyLayout(HStackLayout(spacing: wide ? 34 : 26))
            Button { showsDetails = true } label: {
                VStack(spacing: 6) {
                    HStack(spacing: 9) {
                        BrandCircles().frame(width: 24, height: 24)
                        Text("Adaptive consensus").font(.inter(17, .bold, relativeTo: .headline))
                            .fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 4)
                        Image(systemName: "info.circle").font(.callout)
                    }
                    axis {
                        CertaintyDial(sources: layout.sources.map { (Palette.source($0.id), $0.weight) },
                                      share: Double(share ?? 0) / 100, filled: fill, size: wide ? 176 : 150)
                        VStack(alignment: .leading, spacing: 2) {
                            CertaintyCount(share: share, filled: fill, size: wide ? 76 : 64)
                            Text("Certainty").font(.inter(wide ? 20 : 18, .semibold, relativeTo: .title3))
                                .foregroundStyle(.white.opacity(0.88))
                        }
                    }
                    .frame(maxWidth: .infinity)
                }
                .foregroundStyle(.white)
                .padding(.horizontal, wide ? 18 : 14).padding(.top, 13).padding(.bottom, 15)
                .readingsGlassPanel().contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(Text(verbatim: WaveText.spoken(title, day: day, unit: units.temperature, noStation: noStation)))
            .accessibilityHint(Text("Shows tomorrow’s high and how the sources contribute."))
            .sheet(isPresented: $showsDetails) {
                InfoSheet { HighDetails(day: day, title: title, noStation: noStation) }
            }
            .onAppear {
                Self.shown = key
                if filled < 1 { withAnimation(.easeOut(duration: 0.95)) { filled = 1 } }
            }
            .id(key)
        }
    }
}

/// The number, counting up as the ring fills.
private struct CertaintyCount: View, Animatable {
    let share: Int?
    var filled: Double
    let size: CGFloat
    var animatableData: Double {
        get { filled }
        set { filled = newValue }
    }

    var body: some View {
        HStack(alignment: .top, spacing: 4) {
            if let share {
                // The finished number holds the width, so nothing beside it moves while it counts.
                Text(verbatim: "\(share)").hidden().overlay(alignment: .trailing) {
                    Text(verbatim: "\(Int((Double(share) * filled).rounded()))").fixedSize()
                }
                .font(.inter(size, .extraBold, relativeTo: .largeTitle)).tracking(-2.5)
                Text(verbatim: "%").font(.inter(size * 0.45, .bold, relativeTo: .title)).padding(.top, size * 0.12)
            } else {
                Text(verbatim: ValueText.missing).font(.inter(size, .extraBold, relativeTo: .largeTitle))
            }
        }
        .monospacedDigit().lineLimit(1).minimumScaleFactor(0.6)
    }
}

/// The live globe in its ring. Sparks run from every source's piece into the globe.
private struct CertaintyDial: View {
    let sources: [(color: RGB, weight: Double)]
    let share: Double
    let filled: Double
    let size: CGFloat

    /// Each source's piece of the full ring, in turns from the top.
    private var pieces: [(color: RGB, from: Double, to: Double)] {
        let total = sources.reduce(0) { $0 + $1.weight }
        guard total > 0, share > 0 else { return [] }
        var from = 0.0
        return sources.map { source in
            let start = from
            from += share * source.weight / total
            return (source.color, start, from)
        }
    }

    var body: some View {
        let line = size * 0.06, radius = size * 0.452, middle = CGPoint(x: size / 2, y: size / 2)
        ZStack {
            ThinkingMind(waves: waves(from: radius - line / 2, middle: middle), center: middle, radius: size * 0.315, dial: true)
            Circle().stroke(.white.opacity(0.14), lineWidth: line).padding(size / 2 - radius)
            ForEach(Array(pieces.enumerated()), id: \.offset) { _, piece in
                RingPiece(from: piece.from, to: piece.to, filled: filled)
                    .stroke(piece.color.color, lineWidth: line).padding(size / 2 - radius)
            }
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }

    private func waves(from radius: CGFloat, middle: CGPoint) -> [ThinkingMind.Wave] {
        let pieces = pieces
        // Two sparks to a piece, each carrying half the source's weight, so the globe's colours stay in the same shares.
        return sources.enumerated().flatMap { i, source in
            [0.3, 0.7].map { place in
                guard pieces.indices.contains(i) else { return .init(points: [], color: source.color, weight: source.weight / 2) }
                let angle = (pieces[i].from + (pieces[i].to - pieces[i].from) * place - 0.25) * 2 * .pi
                let points = [1.0, 0.9, 0.8, 0.7].map { reach in
                    CGPoint(x: middle.x + cos(angle) * radius * reach, y: middle.y + sin(angle) * radius * reach)
                }
                return .init(points: points, color: source.color, weight: source.weight / 2)
            }
        }
    }
}

/// One source's piece of the ring, with a hair's gap after it.
private struct RingPiece: Shape {
    let from: Double, to: Double
    var filled: Double
    var animatableData: Double {
        get { filled }
        set { filled = newValue }
    }

    func path(in rect: CGRect) -> Path {
        let start = from * filled, sweep = (to - from) * filled
        var path = Path()
        guard sweep > 0 else { return path }
        path.addArc(center: CGPoint(x: rect.midX, y: rect.midY), radius: min(rect.width, rect.height) / 2,
                    startAngle: .degrees(start * 360 - 90), endAngle: .degrees((start + sweep - min(0.005, sweep / 3)) * 360 - 90),
                    clockwise: false)
        return path
    }
}
