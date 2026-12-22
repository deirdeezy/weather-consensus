import Foundation
import SwiftUI

/// The three overlapping brand circles (yellow, coral, cyan, blended with screen),
/// drawn on a 1024 grid (centres 406,418 / 618,418 / 512,602, radius 196),
/// recentred so any frame size fits cleanly without clipping.
struct BrandCircles: View {
    nonisolated static let yellow = RGB(0xFFC531)
    nonisolated static let coral = RGB(0xFF6B6B)
    nonisolated static let cyan = RGB(0x3FC8F0)

    /// Circle offsets from the bounding-box midpoint (512, 510) on the 1024 grid.
    private nonisolated static let radius = 196.0
    private nonisolated static let maxOffsetX = 106.0
    private nonisolated static let circles: [(dx: Double, dy: Double, colour: RGB)] = [
        (-106, -92, yellow),
        (106, -92, coral),
        (0, 92, cyan),
    ]

    /// Multiplier on each circle's distance from centre. `1.0` uses the original spacing.
    var offsetScale: Double = 1.0
    /// Reference offset scale used to size the circles so their radii stay fixed while `offsetScale` changes.
    var referenceScale: Double? = nil

    var monochrome = false

    @MainActor static let tabImage: Image = {
        // Owner (22 Dec): the Consensus tab shows the logo in its own colours, not tinted.
        let renderer = ImageRenderer(content: BrandCircles().frame(width: 24, height: 24))
        renderer.scale = 3
        #if os(iOS)
        return Image(uiImage: renderer.uiImage?.withRenderingMode(.alwaysOriginal) ?? UIImage()).renderingMode(.original)
        #else
        return Image(nsImage: renderer.nsImage ?? NSImage()).renderingMode(.original)
        #endif
    }()

    var body: some View {
        Canvas { context, size in
            let ref = max(referenceScale ?? offsetScale, offsetScale, 0)
            let extent = 2 * (Self.maxOffsetX * ref + Self.radius)
            let s = min(size.width, size.height) / extent
            let cx = size.width / 2
            let cy = size.height / 2
            let r = Self.radius * s

            // Isolated layer so the circles screen-blend with each other, not with the background behind them.
            context.drawLayer { layer in
                layer.blendMode = .screen
                for circle in Self.circles {
                    let x = cx + circle.dx * offsetScale * s
                    let y = cy + circle.dy * offsetScale * s
                    let rect = CGRect(x: x - r, y: y - r, width: 2 * r, height: 2 * r)
                    if monochrome {
                        layer.stroke(Path(ellipseIn: rect.insetBy(dx: 22 * s, dy: 22 * s)),
                                     with: .color(.white), lineWidth: 44 * s)
                    } else {
                        layer.fill(Path(ellipseIn: rect), with: .color(Color(circle.colour)))
                    }
                }
            }
        }
        .aspectRatio(1, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// Loading indicator using the three brand circles gently drifting together and apart on a 1.6 s cycle.
/// Under Reduce Motion, the circles stay still.
struct BrandLoader: View {
    nonisolated static let cycleDuration: TimeInterval = 1.6
    nonisolated static let minOffsetScale = 0.78
    nonisolated static let maxOffsetScale = 1.22

    var caption: String? = nil
    var size: CGFloat = 36
    var captionColor: Color = Color(Palette.textSecondary)
    var axis: Axis = .vertical

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    /// Pure decision for whether the circles animate (false when Reduce Motion is enabled).
    nonisolated static func animates(reduceMotion: Bool) -> Bool {
        !reduceMotion
    }

    /// Circle offset scale at `phase` seconds. Constant (`1.0`) when Reduce Motion is on.
    nonisolated static func offsetScale(phase: Double, reduceMotion: Bool) -> Double {
        guard animates(reduceMotion: reduceMotion) else { return 1.0 }
        let wave = 0.5 - 0.5 * cos(phase * 2 * .pi / cycleDuration)
        return minOffsetScale + (maxOffsetScale - minOffsetScale) * wave
    }

    var body: some View {
        let layout = axis == .horizontal
            ? AnyLayout(HStackLayout(spacing: 10))
            : AnyLayout(VStackLayout(spacing: 10))
        layout {
            circles
            if let caption, !caption.isEmpty {
                Text(verbatim: caption)
                    .font(.inter(13.5, .semibold, relativeTo: .footnote))
                    .foregroundStyle(captionColor)
                    .multilineTextAlignment(axis == .horizontal ? .leading : .center)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: Self.accessibilityLabel(caption: caption)))
    }

    @ViewBuilder
    private var circles: some View {
        if Self.animates(reduceMotion: reduceMotion) {
            TimelineView(.animation(minimumInterval: 1 / 60)) { context in
                BrandCircles(
                    offsetScale: Self.offsetScale(phase: context.date.timeIntervalSinceReferenceDate, reduceMotion: false),
                    referenceScale: Self.maxOffsetScale
                )
                .frame(width: size, height: size)
            }
        } else {
            BrandCircles(
                offsetScale: Self.offsetScale(phase: 0, reduceMotion: true),
                referenceScale: Self.maxOffsetScale
            )
            .frame(width: size, height: size)
        }
    }

    nonisolated static func accessibilityLabel(caption: String?) -> String {
        if let caption {
            let trimmed = caption.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty { return trimmed }
        }
        return String(localized: "Loading", comment: "VoiceOver fallback label for BrandLoader when no caption is set")
    }
}

/// Empty and error state: faded `BrandCircles` (48 pt, 60% opacity), title, message, and an optional button.
/// Title and message are combined as one VoiceOver element, followed by the button when present.
struct BrandEmptyState: View {
    struct Action {
        let title: String
        let perform: () -> Void

        init(_ title: String, perform: @escaping () -> Void) {
            self.title = title
            self.perform = perform
        }
    }

    let title: String
    let message: String
    var action: Action? = nil

    /// Combined VoiceOver label for title and message as one element.
    nonisolated static func accessibilityLabel(title: String, message: String) -> String {
        let t = title.trimmingCharacters(in: .whitespacesAndNewlines)
        let m = message.trimmingCharacters(in: .whitespacesAndNewlines)
        if t.isEmpty { return m }
        if m.isEmpty { return t }
        let endsSentence = t.hasSuffix(".") || t.hasSuffix("!") || t.hasSuffix("?")
        return t + (endsSentence ? " " : ". ") + m
    }

    /// VoiceOver elements exposed by this view: one combined text element, plus the button when an action is given.
    nonisolated static func voiceOverElementCount(hasAction: Bool) -> Int {
        hasAction ? 2 : 1
    }

    var body: some View {
        VStack(spacing: 10) {
            VStack(spacing: 8) {
                BrandCircles()
                    .frame(width: 48, height: 48)
                    .opacity(0.6)
                if !title.isEmpty {
                    Text(verbatim: title)
                        .font(.inter(18, .extraBold, relativeTo: .headline))
                        .foregroundStyle(.white)
                        .multilineTextAlignment(.center)
                        .fixedSize(horizontal: false, vertical: true)
                }
                if !message.isEmpty {
                    Text(verbatim: message)
                        .font(.inter(14, .regular, relativeTo: .subheadline))
                        .foregroundStyle(Color(Palette.textBody))
                        .multilineTextAlignment(.center)
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: Self.accessibilityLabel(title: title, message: message)))

            if let action {
                Button(action: action.perform) {
                    Text(verbatim: action.title)
                        .font(.inter(14.5, .bold, relativeTo: .subheadline))
                        .foregroundStyle(Color(Palette.link))
                        .padding(.horizontal, 18)
                        .frame(minWidth: 44, minHeight: 44)
                        .overlay(Capsule().strokeBorder(Color(Palette.link).opacity(0.5)))
                        .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .padding(.top, 2)
            }
        }
        .frame(maxWidth: .infinity)
    }
}

/// The canvas footer mountains (56 x 18), used on About and page sign-offs.
struct MountainGlyph: View {
    var body: some View {
        Canvas { context, size in
            let sx = size.width / 56, sy = size.height / 18
            var path = Path()
            let points: [(Double, Double)] = [(0, 18), (12, 7), (19, 13), (29, 2), (38, 11), (44, 7), (56, 18)]
            path.move(to: CGPoint(x: points[0].0 * sx, y: points[0].1 * sy))
            for point in points.dropFirst() { path.addLine(to: CGPoint(x: point.0 * sx, y: point.1 * sy)) }
            path.closeSubpath()
            context.fill(path, with: .color(Color(RGB(0x9FBCE0))))
        }
        .accessibilityHidden(true)
    }
}

/// Small centred page sign-off: the mountain ridge mark and app name on a quiet cedar green pill
/// so it keeps contrast over every sky.
struct BrandSignOff: View {
    var body: some View {
        HStack(spacing: 8) {
            MountainGlyph()
                .frame(width: 40, height: 13)
            Text(verbatim: "Cedar Sky")
                .font(.inter(12, .semibold, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
        .background(Capsule().fill(Color(Palette.card).opacity(0.92)))
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .combine)
    }
}

#if DEBUG
#Preview("BrandCircles", traits: .sizeThatFitsLayout) {
    HStack(spacing: 16) {
        BrandCircles().frame(width: 16, height: 16)
        BrandCircles().frame(width: 36, height: 36)
        BrandCircles().frame(width: 64, height: 64)
    }
    .padding(20)
    .background(Color(Palette.card))
}

#Preview("BrandLoader", traits: .sizeThatFitsLayout) {
    VStack(spacing: 20) {
        BrandLoader(caption: "Loading forecast")
        BrandLoader(caption: "Loading marine data", size: 24, axis: .horizontal)
    }
    .padding(24)
    .background(Color(Palette.card))
}

#Preview("BrandEmptyState", traits: .sizeThatFitsLayout) {
    VStack(spacing: 20) {
        BrandEmptyState(
            title: "No forecast yet",
            message: "Pull down to try again."
        )
        BrandEmptyState(
            title: "Radar is offline.",
            message: "Check your connection and try again.",
            action: .init("Retry") {}
        )
    }
    .padding(24)
    .frame(width: 340)
    .background(Color(Palette.card))
}

#Preview("MountainGlyph and sign-off", traits: .sizeThatFitsLayout) {
    VStack(spacing: 14) {
        MountainGlyph().frame(width: 40, height: 13)
        BrandSignOff()
    }
    .padding(20)
    .background(Color(Palette.cardInner))
}
#endif
