import Combine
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
struct LiveTabGlobe: View {
    let waves: [ThinkingMind.Wave]
    let selection: String
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled

    var body: some View {
        Surface(waves: waves, selection: selection, still: reduceMotion || lowPower)
            // As in `FrameClock`: stops and starts with Low Power Mode at once, not at the next change of tab.
            .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)
                .receive(on: RunLoop.main)) { _ in
                lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
            }
    }

    private struct Surface: UIViewRepresentable {
        let waves: [ThinkingMind.Wave]
        let selection: String
        let still: Bool

        func makeUIView(context: Context) -> Finder { Finder() }
        func updateUIView(_ view: Finder, context: Context) { view.show(waves, selection: selection, still: still) }
    }

    final class Finder: UIView {
        private var waves: [ThinkingMind.Wave] = []
        private var selection = ""
        private var still = false
        private var search: Task<Void, Never>?

        /// The full search only for new colours, another tab or a change of motion. Any other redraw of the page leaves a
        /// running search alone, or looks once more in case the bar was rebuilt.
        func show(_ waves: [ThinkingMind.Wave], selection: String, still: Bool) {
            let changed = waves != self.waves || selection != self.selection || still != self.still
            self.waves = waves
            self.selection = selection
            self.still = still
            if changed { look() } else if search == nil { look(after: [250]) }
        }

        override func didMoveToWindow() {
            super.didMoveToWindow()
            look()
        }

        /// The bar rebuilds its pictures a moment after a change, so look a few times.
        func look(after waits: [Int] = [0, 250, 900, 2500]) {
            search?.cancel()
            search = nil
            guard window != nil else { return }
            search = Task { [weak self] in
                for wait in waits {
                    try? await Task.sleep(for: .milliseconds(wait))
                    guard !Task.isCancelled, let self, let window else { return }
                    for picture in Self.pictures(in: window) { cover(picture) }
                }
                self?.search = nil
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
