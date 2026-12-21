import SwiftUI
import WidgetKit

/// Test-only hook for measuring element frames inside `WidgetFace.boundsSpace`. Nil in production widgets.
@MainActor
final class WidgetBoundsCollector {
    var frames: [String: CGRect] = [:]
}

extension EnvironmentValues {
    @Entry var widgetBoundsCollector: WidgetBoundsCollector? = nil
}

struct WidgetFace: View {
    let entry: WidgetForecast
    @Environment(\.widgetRenderingMode) private var mode
    @Environment(\.showsWidgetContainerBackground) private var showsBackground
    @ScaledMetric(relativeTo: .body) private var stripHeight: CGFloat = 25

    nonisolated static let boundsSpace = "widgetFaceBounds"
    /// Largest Dynamic Type size Home Screen and desktop widgets scale up to without clipping.
    nonisolated static let maxDynamicTypeSize: DynamicTypeSize = .xLarge

    private var fullColor: Bool { mode == .fullColor && showsBackground }

    /// Compact tile water fill height using `DayPartLook.fillFraction` (the app's square-root scale).
    nonisolated static func tileWaterHeight(amount: Double, tileHeight: CGFloat) -> CGFloat {
        guard amount >= 0.05, tileHeight > 0 else { return 0 }
        return max(CGFloat(DayPartLook.fillFraction(amount)) * tileHeight * 0.48, 3)
    }

    var body: some View {
        switch entry.layout {
        #if os(iOS)
        case .inline:
            WidgetInlineView(entry: entry)
        case .circular:
            WidgetCircularView(entry: entry)
        case .rectangular:
            WidgetRectangularView(entry: entry, isFullColorMode: mode == .fullColor)
        #endif
        default:
            homeContent
                .foregroundStyle(fullColor ? .white : .primary)
                .tint(WidgetSkyLook.accent.color)
                .padding(homePadding)
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                .dynamicTypeSize(...Self.maxDynamicTypeSize)
                .environment(\.cedarTheme, entry.sky.theme)
                .environment(\.colorScheme, .dark)
        }
    }

    @ViewBuilder
    private var homeContent: some View {
        if entry.freshness == nil {
            WidgetUnavailableFace(entry: entry, fullColor: fullColor)
        } else {
            switch entry.layout {
            case .small:
                WidgetSmallFace(entry: entry, fullColor: fullColor, isFullColorMode: mode == .fullColor)
            case .medium:
                WidgetMediumFace(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: mode == .fullColor)
            case .large:
                WidgetLargeFace(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: mode == .fullColor)
            case .portrait:
                WidgetPortraitFace(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: mode == .fullColor)
            #if os(macOS)
            case .extraLarge:
                WidgetExtraLargeFace(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: mode == .fullColor)
            #else
            case .inline, .circular, .rectangular:
                EmptyView()
            #endif
            }
        }
    }

    private var homePadding: EdgeInsets {
        switch entry.layout {
        case .small: EdgeInsets(top: 10, leading: 10, bottom: 9, trailing: 10)
        case .medium: EdgeInsets(top: 10, leading: 12, bottom: 9, trailing: 12)
        case .large: EdgeInsets(top: 10, leading: 13, bottom: 9, trailing: 13)
        default: EdgeInsets(top: 11, leading: 13, bottom: 10, trailing: 13)
        }
    }
}

// MARK: Per-family shallow Home Screen and desktop layouts

private struct WidgetUnavailableFace: View {
    let entry: WidgetForecast
    let fullColor: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            WidgetPlaceLine(entry: entry, size: 16)
            Text(entry.isPoint ? "Choose a place in the widget settings." : "Forecast unavailable")
                .font(.inter(12.5))
            Spacer(minLength: 0)
            WidgetLabel(value: entry.age, size: 10, weight: .semibold)
                .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
        }
    }
}

private struct WidgetSmallFace: View {
    let entry: WidgetForecast
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        let hasAlert = entry.alert != nil || entry.checkNote != nil
        VStack(alignment: .leading, spacing: hasAlert ? 2.5 : 3.5) {
            if let event = entry.alert {
                WidgetAlertStrip(
                    event: event, extraCount: max(0, entry.alerts.count - 1),
                    checkNote: entry.checkNote, compact: true, isFullColorMode: isFullColorMode
                )
                .background { WidgetBoundsReader(key: "warning-0") }
            } else if let note = entry.checkNote {
                WidgetNotCheckedStrip(note: note, compact: true, fullColor: fullColor, isFullColorMode: isFullColorMode)
                    .background { WidgetBoundsReader(key: "not-checked") }
            }
            WidgetTopLine(entry: entry, placeSize: hasAlert ? 13 : 14, staleSize: 8.5,
                          infoSize: 12, fullColor: fullColor, spacing: 3.5)
            smallHero(hasAlert: hasAlert)
            if entry.leadDay == nil && !entry.compactExtrema.isEmpty {
                WidgetLabel(value: entry.compactExtrema, size: 10, weight: .semibold)
                    .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
            }
            Spacer(minLength: 2)
            WidgetLabel(value: "Open-Meteo.com", size: 8.5, weight: .medium)
                .foregroundStyle(fullColor ? CedarSkyTheme.secondary : .primary)
                .background { WidgetBoundsReader(key: "credit") }
        }
    }

    private func smallHero(hasAlert: Bool) -> some View {
        HStack(alignment: .center, spacing: 4) {
            if let lead = entry.leadDay {
                WidgetLeadDaySmall(entry: entry, item: lead, fullColor: fullColor)
            } else {
                if let c = entry.condition {
                    ConditionIcon(condition: c, night: entry.night, size: hasAlert ? 18 : 21)
                }
                if entry.current != nil {
                    WidgetBigTemperature(text: entry.temp(entry.current), size: hasAlert ? 24 : 29)
                }
            }
            Spacer(minLength: 2)
            if let c = entry.todayCertainty {
                WidgetCertaintyBadge(
                    entry: entry, certainty: c, tier: entry.todayCertaintyTier,
                    size: hasAlert ? 28 : 32, fontSize: hasAlert ? 8.5 : 9.5,
                    fullColor: fullColor, showLabel: false
                )
                .fixedSize()
            }
        }
        .background { WidgetBoundsReader(key: "hero") }
    }
}

private struct WidgetMediumFace: View {
    let entry: WidgetForecast
    let stripHeight: CGFloat
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            WidgetTopLine(entry: entry, placeSize: 13.5, staleSize: 9.5, infoSize: 13.5, fullColor: fullColor)
            WidgetHeroLine(entry: entry, icon: 24, temp: 27, word: 11, detail: 9.5,
                           ring: 30, ringFont: 9, ringLabel: 8, fullColor: fullColor)
            middleContent
            WidgetFooter(fullColor: fullColor)
        }
    }

    @ViewBuilder
    private var middleContent: some View {
        if let event = entry.alert {
            WidgetAlertStrip(
                event: event, extraCount: max(0, entry.alerts.count - 1),
                checkNote: entry.checkNote, compact: false, isFullColorMode: isFullColorMode
            )
            .frame(maxWidth: .infinity, minHeight: stripHeight, maxHeight: stripHeight)
            .background { WidgetBoundsReader(key: "warning-0") }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .center)
        } else if let note = entry.checkNote {
            WidgetNotCheckedStrip(note: note, compact: false, fullColor: fullColor, isFullColorMode: isFullColorMode)
                .frame(maxWidth: .infinity, minHeight: stripHeight, maxHeight: stripHeight)
                .background { WidgetBoundsReader(key: "not-checked") }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .center)
        } else if !entry.dayParts.isEmpty {
            WidgetDayPartsRow(entry: entry, compact: true, fullColor: fullColor)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .background { WidgetBoundsReader(key: "day-parts") }
        } else {
            Spacer(minLength: 0)
        }
    }
}

private struct WidgetLargeFace: View {
    let entry: WidgetForecast
    let stripHeight: CGFloat
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            WidgetTopLine(entry: entry, placeSize: 15.5, staleSize: 10, infoSize: 15.5, fullColor: fullColor)
            WidgetHeroLine(entry: entry, icon: 30, temp: 34, word: 12.5, detail: 10.5,
                           ring: 36, ringFont: 10.5, ringLabel: 8.5, fullColor: fullColor)
            WidgetMiddleStrip(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: isFullColorMode)
            if !entry.dayParts.isEmpty {
                WidgetDayPartsRow(entry: entry, compact: false, fullColor: fullColor)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background { WidgetBoundsReader(key: "day-parts") }
            }
            if !entry.days.isEmpty {
                WidgetDaysPanel(entry: entry, items: Array(entry.days.prefix(3)), fullColor: fullColor)
                    .background { WidgetBoundsReader(key: "day-rows") }
            }
            if entry.dayParts.isEmpty { Spacer(minLength: 0) }
            WidgetFooter(fullColor: fullColor)
        }
    }
}

private struct WidgetPortraitFace: View {
    let entry: WidgetForecast
    let stripHeight: CGFloat
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            WidgetTopLine(entry: entry, placeSize: 17, staleSize: 10.5, infoSize: 16.5, fullColor: fullColor)
            WidgetHeroLine(entry: entry, icon: 32, temp: 38, word: 13.5, detail: 11,
                           ring: 38, ringFont: 11, ringLabel: 8.5, fullColor: fullColor)
            WidgetMiddleStrip(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: isFullColorMode)
            if !entry.dayParts.isEmpty {
                WidgetDayPartsRow(entry: entry, compact: false, fullColor: fullColor)
                    .frame(maxWidth: .infinity, minHeight: 118, maxHeight: 150)
                    .background { WidgetBoundsReader(key: "day-parts") }
            }
            if !entry.days.isEmpty {
                WidgetTwoColumnDaysPanel(entry: entry, items: entry.days, fullColor: fullColor)
                    .background { WidgetBoundsReader(key: "day-rows") }
            }
            Spacer(minLength: 0)
            WidgetFooter(fullColor: fullColor)
        }
    }
}

#if os(macOS)
private struct WidgetExtraLargeFace: View {
    let entry: WidgetForecast
    let stripHeight: CGFloat
    let fullColor: Bool
    let isFullColorMode: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .top, spacing: 12) {
                VStack(alignment: .leading, spacing: 7) {
                    WidgetTopLine(entry: entry, placeSize: 16, staleSize: 10, infoSize: 16, fullColor: fullColor)
                    WidgetHeroLine(entry: entry, icon: 32, temp: 36, word: 13, detail: 10.5,
                                   ring: 38, ringFont: 11, ringLabel: 8.5, fullColor: fullColor)
                    WidgetMiddleStrip(entry: entry, stripHeight: stripHeight, fullColor: fullColor, isFullColorMode: isFullColorMode)
                    if !entry.dayParts.isEmpty {
                        WidgetDayPartsRow(entry: entry, compact: false, fullColor: fullColor)
                            .frame(maxWidth: .infinity, maxHeight: .infinity)
                            .background { WidgetBoundsReader(key: "day-parts") }
                    } else {
                        Spacer(minLength: 0)
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                if !entry.days.isEmpty {
                    WidgetTwoColumnDaysPanel(entry: entry, items: entry.days, fullColor: fullColor)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                        .background { WidgetBoundsReader(key: "day-rows") }
                }
            }
            WidgetFooter(fullColor: fullColor)
        }
    }
}
#endif
