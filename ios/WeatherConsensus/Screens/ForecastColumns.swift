import SwiftUI

#if os(macOS)
extension EnvironmentValues {
    @Entry var wideForecastDetail = false
}
#endif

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

/// Lay out the two halves of the forecast from the parent's proposal. Reading a header's
/// measured width back into state would let a change of columns resize its own input.
struct CardColumns: Layout {
    var wide: Bool
    var accessibilitySize: Bool
    var days: Int
    private let columnSpacing: CGFloat = 24
    private let rowSpacing: CGFloat = 0

    /// Where the two columns go, from the width and each column's height at its planned width.
    struct Plan: Equatable {
        let left: CGRect?
        let right: CGRect
        let size: CGSize

        init(width: CGFloat, leftHeight: CGFloat, rightHeight: CGFloat, wide: Bool, columnSpacing: CGFloat, rowSpacing: CGFloat) {
            let hasLeft = leftHeight > 0.5
            if !hasLeft {
                left = nil
                right = CGRect(x: 0, y: 0, width: width, height: rightHeight)
                size = CGSize(width: width, height: rightHeight)
            } else if wide {
                let column = Plan.columnWidth(width, wide: true, hasLeft: true, columnSpacing: columnSpacing)
                // Both columns take the taller one's height (to-do #92).
                let tall = max(leftHeight, rightHeight)
                left = CGRect(x: 0, y: 0, width: column, height: tall)
                right = CGRect(x: column + columnSpacing, y: 0, width: column, height: tall)
                size = CGSize(width: width, height: tall)
            } else {
                left = CGRect(x: 0, y: 0, width: width, height: leftHeight)
                right = CGRect(x: 0, y: leftHeight + rowSpacing, width: width, height: rightHeight)
                size = CGSize(width: width, height: leftHeight + rowSpacing + rightHeight)
            }
        }

        static func columnWidth(_ width: CGFloat, wide: Bool, hasLeft: Bool, columnSpacing: CGFloat) -> CGFloat {
            wide && hasLeft ? max(0, (width - columnSpacing) / 2) : width
        }
    }

    private func plan(_ proposal: ProposedViewSize, _ subviews: Subviews) -> Plan? {
        guard subviews.count == 2 else { return nil }
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? 640
        let wide = ForecastCard.showsHalves(wide: self.wide, accessibilitySize: accessibilitySize,
                                            days: days, width: width)
        let half = Plan.columnWidth(width, wide: wide, hasLeft: true, columnSpacing: columnSpacing)
        let leftHeight = subviews[0].sizeThatFits(ProposedViewSize(width: half, height: nil)).height
        let rightWidth = Plan.columnWidth(width, wide: wide, hasLeft: leftHeight > 0.5, columnSpacing: columnSpacing)
        let rightHeight = subviews[1].sizeThatFits(ProposedViewSize(width: rightWidth, height: nil)).height
        return Plan(width: width, leftHeight: leftHeight, rightHeight: rightHeight, wide: wide,
                    columnSpacing: columnSpacing, rowSpacing: rowSpacing)
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        plan(proposal, subviews)?.size ?? .zero
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard let plan = plan(ProposedViewSize(width: bounds.width, height: nil), subviews) else { return }
        func place(_ view: LayoutSubview, _ frame: CGRect) {
            view.place(at: CGPoint(x: bounds.minX + frame.minX, y: bounds.minY + frame.minY), anchor: .topLeading,
                       proposal: ProposedViewSize(width: frame.width, height: frame.height))
        }
        if let left = plan.left { place(subviews[0], left) } else {
            place(subviews[0], CGRect(x: 0, y: 0, width: plan.right.width, height: 0))
        }
        place(subviews[1], plan.right)
    }
}
