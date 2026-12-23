import Combine
import SwiftUI

#if os(iOS)
typealias PlatformView = UIView
#else
typealias PlatformView = NSView
#endif

/// A plain view with its own frame clock, for small moving pictures. A SwiftUI timeline here made the whole Weather
/// page lay itself out again on every frame (`ForecastIdleLayoutTests`); this redraws the picture alone.
class FrameClockView: PlatformView {
    var still = false { didSet { if still != oldValue { redraw(); run() } } }
    var visible = true { didSet { if visible != oldValue { run() } } }
    private var link: CADisplayLink?

    /// Frames a second. 0 for a picture that Core Animation moves by itself.
    var pace: Float { 30 }

    /// Draw the next frame.
    @objc func redraw() {}

    /// Told whenever the picture starts or stops moving.
    func moves(_ moving: Bool) {}

    /// The clock runs only while the view is on screen and allowed to move; the link holds this view until then.
    private func run() {
        let moving = window != nil && visible && !still
        moves(moving)
        if moving, pace > 0, link == nil {
            #if os(iOS)
            let made = CADisplayLink(target: self, selector: #selector(redraw))
            #else
            let made = displayLink(target: self, selector: #selector(redraw))
            #endif
            made.preferredFrameRateRange = CAFrameRateRange(minimum: min(pace, 20), maximum: pace, preferred: pace)
            made.add(to: .main, forMode: .common)
            link = made
        } else if !moving {
            link?.invalidate()
            link = nil
        }
    }

    #if os(iOS)
    override init(frame: CGRect) {
        super.init(frame: frame)
        isOpaque = false
        backgroundColor = .clear
        isUserInteractionEnabled = false
    }

    required init?(coder: NSCoder) { nil }
    override func didMoveToWindow() { super.didMoveToWindow(); redraw(); run() }
    #else
    override var isFlipped: Bool { true }
    override func viewDidMoveToWindow() { super.viewDidMoveToWindow(); redraw(); run() }
    override func hitTest(_ point: NSPoint) -> NSView? { nil }
    #endif
}

/// Shows a `FrameClockView` at the size it is given. Still under Reduce Motion or in Low Power Mode, stopped off screen.
struct FrameClock<Content: FrameClockView>: View {
    let make: () -> Content
    let update: (Content) -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var visible = true
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled

    var body: some View {
        FrameClockSurface(make: make) { view in
            update(view)
            view.still = reduceMotion || lowPower
            view.visible = visible
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .onScrollVisibilityChange(threshold: 0.05) { visible = $0 }
        .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)
            .receive(on: RunLoop.main)) { _ in
            lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
        }
    }
}

private struct FrameClockSurface<Content: FrameClockView> {
    let make: () -> Content
    let update: (Content) -> Void
}

#if os(iOS)
extension FrameClockSurface: UIViewRepresentable {
    func makeUIView(context: Context) -> Content { make() }
    func updateUIView(_ view: Content, context: Context) { update(view) }
    func sizeThatFits(_ proposal: ProposedViewSize, uiView: Content, context: Context) -> CGSize? {
        proposal.replacingUnspecifiedDimensions()
    }
}
#else
extension FrameClockSurface: NSViewRepresentable {
    func makeNSView(context: Context) -> Content { make() }
    func updateNSView(_ view: Content, context: Context) { update(view) }
    func sizeThatFits(_ proposal: ProposedViewSize, nsView: Content, context: Context) -> CGSize? {
        proposal.replacingUnspecifiedDimensions()
    }
}
#endif
