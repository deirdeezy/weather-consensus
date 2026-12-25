import SwiftUI

/// The columns of Hour by hour and the 14 days (owner, 24 Dec 2026): sky, temperature, chance, snow and rain, then a ring,
/// all over one wave. They scroll sideways where they do not fit. Same look as `.ol-card` in web/css/app.css.
struct OutlookStrip<Columns: View>: View {
    let drift: PrecipDrift
    var rings = true
    @ViewBuilder let columns: Columns
    @ScaledMetric(relativeTo: .caption2) private var ringHeight: CGFloat = OutlookLook.ringHeight

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: 18, style: .continuous)
        ScrollView(.horizontal) {
            HStack(alignment: .top, spacing: 0) { columns }
                .fixedSize(horizontal: false, vertical: true)
                .overlay(alignment: .bottom) {
                    PrecipDriftView(drift: drift).frame(height: OutlookLook.waveHeight).padding(.bottom, rings ? ringHeight : 0)
                }
        }
        #if os(iOS)
        .scrollIndicators(.hidden)
        #endif
        .scrollBounceBehavior(.basedOnSize, axes: .horizontal)
        .background(Color.white.opacity(0.04))
        .clipShape(shape)
        .overlay(shape.strokeBorder(CedarSkyTheme.hairline).allowsHitTesting(false))
    }
}

/// One column: `facts` at the top, room for the wave, then the ring on a dark foot.
struct OutlookColumn<Facts: View, Ring: View>: View {
    let count: Int
    var wave = true
    var rings = true
    @ViewBuilder let facts: Facts
    @ViewBuilder let ring: Ring
    @ScaledMetric(relativeTo: .title2) private var least: CGFloat = 78
    @ScaledMetric(relativeTo: .caption2) private var ringHeight: CGFloat = OutlookLook.ringHeight

    var body: some View {
        VStack(spacing: 0) {
            facts
            Spacer(minLength: wave ? OutlookLook.waveHeight + 5 : 10)
            if rings {
                ZStack {
                    Rectangle().fill(CedarSkyTheme.navyDeep.color.opacity(0.55))
                    ring
                }
                .frame(height: ringHeight)
            }
        }
        .padding(.top, 12)
        .frame(maxHeight: .infinity, alignment: .top)
        // The columns share the card's width, and scroll once that would squeeze them.
        .containerRelativeFrame(.horizontal) { width, _ in max(least, width / CGFloat(max(count, 1))) }
    }
}

enum OutlookLook {
    nonisolated static let waveHeight: CGFloat = 66
    nonisolated static let ringHeight: CGFloat = 46

    /// A hint of the light at that time of day behind a column. `slot`: 0 night, 1 morning, 2 afternoon, 3 evening.
    static func light(_ slot: Int) -> some View {
        let (top, foot): (UInt32, UInt32) = switch slot {
        case 0: (0x060F27, 0x0A1836)
        case 1: (0x16315F, 0x112A55)
        case 2: (0x1A3C74, 0x143162)
        default: (0x122449, 0x0C1B3D)
        }
        return LinearGradient(colors: [RGB(top).color, RGB(foot).color], startPoint: .top, endPoint: .bottom)
    }
}

/// The chance, from 10% up. A lower one leaves the space empty: the amount already says Dry.
struct OutlookChance: View {
    let percent: Int?

    var body: some View {
        if let percent, percent >= 10 {
            HStack(spacing: 4) {
                Image(systemName: "cloud.rain.fill").font(.system(size: 10.5))
                Text(verbatim: ValueText.percent(percent)).font(.inter(12.5, .medium, relativeTo: .caption)).monospacedDigit()
            }
        } else {
            Color.clear.frame(width: 1, height: 1)
        }
    }
}

/// The snow and rain lines, "Dry", or a dash when the amount is unknown.
struct OutlookAmountLines: View {
    let amounts: OutlookAmounts?
    let total: Double?

    var body: some View {
        VStack(spacing: 2) {
            if let amounts {
                if let snow = amounts.snow { line("snowflake", snow, .white) }
                if let rain = amounts.rain { line("drop.fill", rain, RGB(0x8CC4FF).color) }
            } else {
                Text(verbatim: total == nil ? ValueText.missing : OutlookAmounts.dry)
                    .font(.inter(13, .medium, relativeTo: .footnote)).foregroundStyle(CedarSkyTheme.secondary)
            }
        }
    }

    private func line(_ symbol: String, _ text: String, _ color: Color) -> some View {
        HStack(spacing: 3) {
            Image(systemName: symbol).font(.system(size: 10.5, weight: .bold))
            Text(verbatim: text).font(.inter(13.5, .bold, relativeTo: .footnote)).monospacedDigit().lineLimit(1).minimumScaleFactor(0.75)
        }
        .foregroundStyle(color)
    }
}

/// Snow and rain in words. Nil when dry or unknown. Same rules as `partAmounts` and `hourAmounts` in web/js/outlook.js.
nonisolated struct OutlookAmounts: Equatable {
    static let dry = String(localized: "Dry", comment: "Next 24 hours: no precipitation in this part")
    let snow, rain: String?

    /// A part of the day or a day: whole numbers, and nothing under 1 cm or 1 mm beside more.
    init?(total: Double?, _ water: PrecipDrift.Water, unit: RainUnit) {
        guard let total, total >= PrecipDrift.trace, water.total > 0 else { return nil }
        let least = max(water.rain, water.snow) >= 1 ? 1 : PrecipDrift.trace // half a millimetre of each is not dry
        snow = water.snow >= least ? DayRowText.snowDepth(waterMM: water.snow, unit: unit) : nil
        rain = water.rain < least ? nil : unit == .inches ? ValueText.precipitation(water.rain, in: unit)
            : water.rain < 1 ? "<1\u{00A0}mm" : Int(water.rain.rounded()).formatted() + "\u{00A0}mm"
    }

    /// One hour: tenths.
    init?(hour water: PrecipDrift.Water, unit: RainUnit) {
        guard water.total > 0 else { return nil }
        func tenths(_ value: Double) -> String { value.formatted(.number.precision(.fractionLength(value < 10 ? 1 : 0))) }
        let inches = water.snow / 2.54
        snow = water.snow <= 0 ? nil : unit == .millimetres ? tenths(water.snow) + "\u{00A0}cm"
            : inches < 0.05 ? "<0.1\u{00A0}in" : tenths(inches) + "\u{00A0}in"
        rain = water.rain <= 0 ? nil : unit == .millimetres ? tenths(water.rain) + "\u{00A0}mm" : ValueText.precipitation(water.rain, in: unit)
    }

    var spoken: String {
        [snow.map { String(localized: "\($0) of snow", comment: "VoiceOver, Next 24 hours: snow depth in this part") },
         rain.map { String(localized: "\($0) of rain", comment: "VoiceOver, Next 24 hours: rain in this part") }]
            .compactMap { $0 }.joined(separator: ", ")
    }

    static func spoken(_ amounts: OutlookAmounts?, total: Double?) -> String {
        amounts?.spoken ?? (total == nil ? ValueText.missing : dry)
    }
}
