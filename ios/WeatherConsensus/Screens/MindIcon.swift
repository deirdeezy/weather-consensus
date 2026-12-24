import SwiftUI

/// The live globe at icon size, for the Consensus tab (owner, 23 Dec 2026). Its colours are tomorrow's real source weights.
struct MindIcon: View {
    static let size: CGFloat = 28
    let waves: [ThinkingMind.Wave]

    var body: some View {
        FrameClock(make: { MindView() }) { $0.scene = Self.scene(waves) }
            .background { Circle().fill(Self.back.color).padding(1) }
            .frame(width: Self.size, height: Self.size)
    }

    /// Deep blue behind the globe, so its colours read on the bar's glass and on the selected blue.
    static let back = RGB(0x081C50)

    static func scene(_ waves: [ThinkingMind.Wave]) -> MindScene {
        MindScene(waves: waves, center: CGPoint(x: size / 2, y: size / 2), radius: 10.5, icon: true)
    }

    /// Tomorrow's sources and weights, or every source alike until there is a forecast.
    static func waves(_ forecast: PlaceForecast?, now: Date = .now) -> [ThinkingMind.Wave] {
        if let forecast, let day = forecast.upcomingDays(at: now).first(where: { $0.date == .tomorrow(at: now, in: forecast.place.timeZone) }),
           !day.weights.isEmpty {
            return day.weights.map { .init(points: [], color: Palette.source($0.id), weight: $0.weight) }
        }
        return [0x5B8DEF, 0x9B7BFF, 0xFFC531, 0xFF6B6B, 0x4FD18B, 0x3FC8F0].map { .init(points: [], color: RGB($0), weight: 1) }
    }
}

#if os(iOS)
extension MindIcon {
    private static var made: (waves: [ThinkingMind.Wave], image: UIImage)?

    /// The globe standing still: what the tab bar holds, and all it shows if the live one finds no place.
    static func still(_ waves: [ThinkingMind.Wave]) -> UIImage {
        if let made, made.waves == waves { return made.image }
        let stage = CALayer(), box = CGRect(x: 0, y: 0, width: size, height: size)
        scene(waves).build(in: stage, moving: false)
        let image = UIGraphicsImageRenderer(bounds: box).image { context in
            UIColor(back.color).setFill()
            context.cgContext.fillEllipse(in: box.insetBy(dx: 1, dy: 1))
            stage.render(in: context.cgContext)
        }.withRenderingMode(.alwaysOriginal)
        made = (waves, image)
        return image
    }
}

/// Lays the live globe over the still one in the tab bar, which takes only pictures. It looks for the picture through
/// ordinary view lists; if a later iOS draws the bar another way, nothing is found and the still globe stays.
struct LiveTabGlobe: UIViewRepresentable {
    let waves: [ThinkingMind.Wave]
    let selection: String
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func makeUIView(context: Context) -> Finder { Finder() }
    func updateUIView(_ view: Finder, context: Context) {
        view.waves = waves
        view.still = reduceMotion || ProcessInfo.processInfo.isLowPowerModeEnabled
        view.look()
    }

    final class Finder: UIView {
        var waves: [ThinkingMind.Wave] = []
        var still = false
        private var search: Task<Void, Never>?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            look()
        }

        /// The bar rebuilds its pictures a moment after a change, so look a few times.
        func look() {
            search?.cancel()
            guard window != nil else { return }
            search = Task { [weak self] in
                for wait in [0, 250, 900, 2500] {
                    try? await Task.sleep(for: .milliseconds(wait))
                    guard !Task.isCancelled, let self, let window else { return }
                    for picture in Self.pictures(in: window) { cover(picture) }
                }
            }
        }

        static func pictures(in view: UIView, bar: Bool = false) -> [UIImageView] {
            let bar = bar || view is UITabBar
            if bar, let picture = view as? UIImageView, let image = picture.image, image.renderingMode == .alwaysOriginal,
               abs(image.size.width - MindIcon.size) < 0.5 { return [picture] }
            return view.subviews.flatMap { pictures(in: $0, bar: bar) }
        }

        private func cover(_ picture: UIImageView) {
            let globe = picture.subviews.lazy.compactMap { $0 as? MindView }.first ?? {
                let made = MindView(frame: CGRect(x: 0, y: 0, width: MindIcon.size, height: MindIcon.size))
                made.layer.cornerRadius = MindIcon.size / 2
                made.backgroundColor = UIColor(MindIcon.back.color) // hides the still globe under it
                picture.addSubview(made)
                return made
            }()
            globe.center = CGPoint(x: picture.bounds.midX, y: picture.bounds.midY)
            globe.still = still
            globe.scene = MindIcon.scene(waves)
        }
    }
}
#endif
