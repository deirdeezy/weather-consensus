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

/// Wide Weather has one continuous daily list. Omit columns with no data.
struct CardColumns: Layout {
    let parts: Bool
    let hours: Bool

    nonisolated static func widths(_ width: CGFloat, parts: Bool, hours: Bool) -> [CGFloat] {
        var result = [CGFloat]()
        if parts { result.append((width * 0.32).rounded()) }
        if hours { result.append((width * 0.24).rounded()) }
        result.append(width - result.reduce(0, +))
        return result
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? 800
        let widths = Self.widths(width, parts: parts, hours: hours)
        let heights = zip(subviews, widths).map { view, width in
            view.sizeThatFits(ProposedViewSize(width: width, height: nil)).height
        }
        return CGSize(width: width, height: heights.max() ?? 0)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = bounds.minX
        for (view, width) in zip(subviews, Self.widths(bounds.width, parts: parts, hours: hours)) {
            view.place(at: CGPoint(x: x, y: bounds.minY), anchor: .topLeading,
                       proposal: ProposedViewSize(width: width, height: bounds.height))
            x += width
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
