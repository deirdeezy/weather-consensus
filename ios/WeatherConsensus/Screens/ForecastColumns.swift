import SwiftUI

extension EnvironmentValues {
    /// Set by the Mac window; always false on iPhone and iPad.
    @Entry var wideForecastDetail = false
}

@propertyWrapper
struct ForecastColumns: DynamicProperty {
    #if os(macOS)
    @Environment(\.wideForecastDetail) private var wide
    var wrappedValue: Bool { wide }
    #else
    @Environment(\.horizontalSizeClass) private var horizontal
    @Environment(\.verticalSizeClass) private var vertical
    var wrappedValue: Bool { horizontal == .regular || vertical == .compact }
    #endif
}

/// A wide window: Next 24 hours beside Hour by hour, equally tall. Either alone takes the whole width.
struct CardColumns: Layout {
    nonisolated static let gap: CGFloat = 22

    nonisolated static func widths(_ width: CGFloat, count: Int) -> [CGFloat] {
        guard count == 2 else { return Array(repeating: width, count: count) }
        let first = max(312, ((width - gap) / 3.1).rounded())
        return [first, width - gap - first]
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? 800
        let widths = Self.widths(width, count: subviews.count)
        let heights = zip(subviews, widths).map { view, width in
            view.sizeThatFits(ProposedViewSize(width: width, height: nil)).height
        }
        return CGSize(width: width, height: heights.max() ?? 0)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = bounds.minX
        for (view, width) in zip(subviews, Self.widths(bounds.width, count: subviews.count)) {
            view.place(at: CGPoint(x: x, y: bounds.minY), anchor: .topLeading,
                       proposal: ProposedViewSize(width: width, height: bounds.height))
            x += width + Self.gap
        }
    }
}

struct ForecastRule: View {
    var vertical = false
    var body: some View {
        Rectangle().fill(CedarSkyTheme.hairline)
            .frame(width: vertical ? 1 : nil, height: vertical ? nil : 1)
            .accessibilityHidden(true)
    }
}
