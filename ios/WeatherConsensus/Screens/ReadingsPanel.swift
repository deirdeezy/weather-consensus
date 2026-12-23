import SwiftUI

/// Instruments (Last hour, Wind, Humidity, Pressure) and a Sun & Moon panel replacing the old readings strip.
struct ReadingsPanel: View {
    /// Nil where no station reports: the dials then show `hour`, marked Forecast.
    var observation: StationObservation? = nil
    let place: PlaceForecast.Place
    let now: Date
    var hour: ForecastHour? = nil

    @Environment(\.wideForecastDetail) private var wideForecastDetail
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.unitChoice) private var units

    private var isWide: Bool { wideForecastDetail && dynamicTypeSize < .xxLarge }
    private var isLargeType: Bool { dynamicTypeSize >= .xxLarge }
    private var isCompact: Bool { !isWide }

    var body: some View {
        if isWide {
            ReadingsWideLayout(spacing: 14) {
                instrumentsPanel
                sunMoonPanel
            }
        } else {
            VStack(spacing: 10) {
                instrumentsPanel
                sunMoonPanel
            }
        }
    }

    // MARK: - Panels

    @ViewBuilder private var instrumentsPanel: some View {
        if let observation {
            stationPanel(observation)
        } else if let hour {
            forecastPanel(hour)
        }
    }

    private func stationPanel(_ observation: StationObservation) -> some View {
        let dialSize: CGFloat = isCompact ? 66 : 80
        let rainValue = ReadingsText.split(ReadingsText.amount(observation.precip1hMM, snowCM: observation.snow1hCM, unit: units.rain))
        let rainFact = ReadingsText.precipFact(observation, unit: units.rain, now: now, timeZone: place.timeZone)
        let rainSpoken = NowText.spokenPrecip(observation, unit: units.rain, now: now, timeZone: place.timeZone)

        let wind = ReadingsText.wind(observation, hour: hour, unit: units.wind)

        let humText = ValueText.percent(observation.humidity.map { Int($0.rounded()) })
        let humFact = NowText.dewNote(observation.dewPoint, unit: units.temperature)
        let humSpoken = ReadingsText.spokenHumidity(observation, unit: units.temperature)

        let presValue = ReadingsText.split(ValueText.pressure(observation.pressureKPA, in: units.pressure))
        let presFraction = ReadingsText.pressureFraction(observation.pressureKPA)
        let presTrend = ReadingsText.pressureTrend(observation.pressureTendency)
        let presFact = NowText.tendency(observation.pressureTendency)
        let presSpoken = ReadingsText.spokenPressure(observation, unit: units.pressure)

        let rainView = InstrumentColumn(
            title: String(localized: "Last hour"),
            fact: rainFact,
            compact: isCompact,
            spoken: rainSpoken
        ) {
            RainDial(
                fraction: ReadingsText.waterFraction(observation.snow1hCM ?? observation.precip1hMM),
                value: rainValue.value,
                unit: rainValue.unit,
                snow: observation.snow1hCM != nil,
                size: dialSize
            )
        }

        let windView = InstrumentColumn(
            title: String(localized: "Wind"),
            fact: wind.fact,
            compact: isCompact,
            spoken: wind.spoken
        ) {
            WindDial(
                value: wind.value,
                unit: wind.unit,
                arrowDegrees: wind.arrowDegrees,
                size: dialSize
            )
        }

        let humidityView = InstrumentColumn(
            title: String(localized: "Humidity"),
            fact: humFact,
            compact: isCompact,
            spoken: humSpoken
        ) {
            HumidityDial(
                fraction: ReadingsText.humidityFraction(observation.humidity),
                value: humText,
                size: dialSize
            )
        }

        let pressureView = InstrumentColumn(
            title: String(localized: "Pressure"),
            fact: presFact,
            compact: isCompact,
            spoken: presSpoken
        ) {
            PressureGaugeDial(
                fraction: presFraction,
                trend: presTrend,
                value: presValue.value,
                unit: presValue.unit,
                size: dialSize
            )
        }

        return instrumentGrid(rainView, windView, humidityView, pressureView)
    }

    /// Where no station reports, this hour's forecast in the same four dials, each marked Forecast.
    private func forecastPanel(_ hour: ForecastHour) -> some View {
        let dialSize: CGFloat = isCompact ? 66 : 80
        let forecast = String(localized: "Forecast", comment: "Readings panel, under a dial that shows this hour's forecast")
        let snowCM = hour.condition == .snow ? hour.snowCM : nil
        let rainText = ReadingsText.amount(hour.precipMM, snowCM: snowCM, unit: units.rain)
        let rain = ReadingsText.split(rainText)
        let wind = ReadingsText.wind(nil, hour: hour, unit: units.wind)
        let chance = ValueText.percent(hour.precipChance)
        let cloud = ValueText.percent(hour.cloudPct)
        let chanceTitle = String(localized: "Rain or snow", comment: "Readings panel: chance of rain or snow this hour")
        let cloudTitle = String(localized: "Cloud", comment: "Readings panel: cloud cover this hour")
        return instrumentGrid(
            InstrumentColumn(title: ModelNowText.thisHour, fact: forecast, compact: isCompact,
                             spoken: "\(ModelNowText.thisHour), \(forecast), \(rainText)") {
                RainDial(fraction: ReadingsText.waterFraction(snowCM ?? hour.precipMM), value: rain.value, unit: rain.unit,
                         snow: snowCM != nil, size: dialSize)
            },
            InstrumentColumn(title: String(localized: "Wind"), fact: wind.fact, compact: isCompact, spoken: wind.spoken) {
                WindDial(value: wind.value, unit: wind.unit, arrowDegrees: wind.arrowDegrees, size: dialSize)
            },
            InstrumentColumn(title: chanceTitle, fact: String(localized: "Forecast chance", comment: "Readings panel, under the Rain or snow dial"),
                             compact: isCompact, spoken: "\(chanceTitle), \(forecast), \(chance)") {
                HumidityDial(fraction: ReadingsText.humidityFraction(hour.precipChance.map(Double.init)), value: chance, size: dialSize)
            },
            InstrumentColumn(title: cloudTitle, fact: forecast, compact: isCompact, spoken: "\(cloudTitle), \(forecast), \(cloud)") {
                HumidityDial(fraction: ReadingsText.humidityFraction(hour.cloudPct.map(Double.init)), value: cloud, size: dialSize)
            })
    }

    private func instrumentGrid(_ rainView: some View, _ windView: some View,
                                _ humidityView: some View, _ pressureView: some View) -> some View {
        Group {
            if isLargeType {
                Grid(horizontalSpacing: 12, verticalSpacing: 14) {
                    GridRow {
                        rainView
                        windView
                    }
                    GridRow {
                        humidityView
                        pressureView
                    }
                }
                .padding(.vertical, 16)
                .padding(.horizontal, 12)
            } else {
                HStack(alignment: .top, spacing: isCompact ? 2 : 6) {
                    rainView
                    windView
                    humidityView
                    pressureView
                }
                .padding(isCompact
                         ? EdgeInsets(top: 14, leading: 6, bottom: 13, trailing: 6)
                         : EdgeInsets(top: 18, leading: 10, bottom: 16, trailing: 10))
            }
        }
        .frame(maxWidth: .infinity, maxHeight: isWide ? .infinity : nil, alignment: .center)
        .readingsGlassPanel()
    }

    private var sunMoonPanel: some View {
        let solar = SolarTimes(date: now, latitude: place.lat, longitude: place.lon, timeZone: place.timeZone)
        let moon = MoonPhase(date: now)
        let sunView = SunSection(solar: solar, now: now, timeZone: place.timeZone, compact: isCompact)
        let moonView = MoonSection(moon: moon, compact: isCompact)

        return Group {
            if isLargeType {
                VStack(spacing: 14) {
                    sunView
                    moonView
                }
                .padding(14)
            } else {
                HStack(alignment: .center, spacing: isCompact ? 4 : 8) {
                    sunView
                        .frame(maxWidth: .infinity)
                    moonView
                        .frame(width: isCompact ? 88 : 104)
                }
                .padding(isCompact
                         ? EdgeInsets(top: 10, leading: 6, bottom: 10, trailing: 10)
                         : EdgeInsets(top: 14, leading: 12, bottom: 12, trailing: 18))
            }
        }
        .frame(maxWidth: .infinity, maxHeight: isWide ? .infinity : nil, alignment: .center)
        .readingsGlassPanel()
    }
}

// MARK: - Panel surface & wide layout

extension View {
    func readingsGlassPanel() -> some View {
        background(
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .fill(CedarSkyTheme.glass)
        )
        .overlay(
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .strokeBorder(Color.white.opacity(0.13), lineWidth: 1)
        )
    }
}

/// Side-by-side equal-height layout on wide Mac: Sun & Moon up to 500 pt, instruments take the rest.
private struct ReadingsWideLayout: Layout {
    let spacing: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard subviews.count == 2 else { return .zero }
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? 852
        let widths = ReadingsText.wideWidths(totalWidth: width, spacing: spacing)
        let h0 = subviews[0].sizeThatFits(ProposedViewSize(width: widths.instruments, height: nil)).height
        let h1 = subviews[1].sizeThatFits(ProposedViewSize(width: widths.sunMoon, height: nil)).height
        return CGSize(width: width, height: max(h0, h1))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard subviews.count == 2 else { return }
        let widths = ReadingsText.wideWidths(totalWidth: bounds.width, spacing: spacing)
        subviews[0].place(at: CGPoint(x: bounds.minX, y: bounds.minY), anchor: .topLeading,
                          proposal: ProposedViewSize(width: widths.instruments, height: bounds.height))
        subviews[1].place(at: CGPoint(x: bounds.minX + widths.instruments + spacing, y: bounds.minY), anchor: .topLeading,
                          proposal: ProposedViewSize(width: widths.sunMoon, height: bounds.height))
    }
}

// MARK: - Shared instrument column & dial palette

private enum ReadingsPalette {
    static let dialFill = RGB(0x0C1838).color.opacity(0.65)
    static let unitInk = RGB(0xC9D6EA).color
    static let waterTop = RGB(0x4DA6FF).color
    static let waterBottom = RGB(0x1B62C9).color
    static let snowTop = RGB(0x9DB8E8).color
    static let snowMiddle = RGB(0x6485C6).color
    static let snowBehind = RGB(0x6E8FCB).color
    static let snowBottom = RGB(0x4668B0).color
    static let wind = RGB(0x5FE3D0).color
    static let humidity = RGB(0x8FB8FF).color
    static let pressure = RGB(0xC49BFF).color
    static let sunrise = RGB(0xFFC247).color
    static let sunset = RGB(0xFF8A5C).color
    static let moonUnlit = RGB(0x121C38).color
    static let hollowSunFill = RGB(0x0C1838).color
}

private struct InstrumentColumn<Dial: View>: View {
    let title: String
    let fact: String?
    let compact: Bool
    let spoken: String
    @ViewBuilder let dial: Dial

    var body: some View {
        VStack(spacing: 0) {
            dial
                .accessibilityHidden(true)
            Text(verbatim: title)
                .font(.inter(compact ? 13 : 14, .semibold, relativeTo: .subheadline))
                .foregroundStyle(.white)
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.top, compact ? 8 : 10)
            if let fact {
                Text(verbatim: fact)
                    .font(.inter(compact ? 11 : 12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.top, 3)
            }
        }
        .frame(maxWidth: .infinity, alignment: .top)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }
}

private func fixedInter(_ size: CGFloat, _ weight: AppFont.Weight) -> Font {
    _ = AppFont.registered
    return .custom(weight.rawValue, fixedSize: size)
}

// MARK: - 1. Rain ("Last hour") dial

private struct RainDial: View {
    let fraction: Double
    let value: String
    let unit: String?
    /// Snow alone fell: a drift and flakes in place of the water (owner, 23 Dec 2026).
    var snow = false
    let size: CGFloat

    /// Flakes above the drift: x, share of the space above it, size.
    private static let flakes: [(CGFloat, CGFloat, CGFloat)] = [(19, 0.62, 1.5), (29, 0.24, 1.2), (42, 0.1, 1.5), (54, 0.3, 1.2), (63, 0.58, 1.6)]

    private func drawSnow(_ context: GraphicsContext, _ canvasSize: CGSize, scale: CGFloat) {
        let top = 74 - 68 * CGFloat(fraction)
        func at(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
            CGPoint(x: canvasSize.width / 2 + (x - 40) * scale, y: canvasSize.height / 2 + (y - 40) * scale)
        }
        // Two drifts, one behind the other; their white crests fade behind the number.
        var back = Path()
        back.move(to: at(0, top + 5))
        back.addCurve(to: at(54, top - 7), control1: at(20, top + 6), control2: at(34, top - 7))
        back.addCurve(to: at(80, top + 1), control1: at(74, top - 7), control2: at(74, top - 1))
        var front = Path()
        front.move(to: at(0, top - 2))
        front.addCurve(to: at(40, top + 6), control1: at(12, top - 4), control2: at(26, top + 3))
        front.addCurve(to: at(80, top + 5), control1: at(54, top + 9), control2: at(68, top + 9))
        func filled(_ crest: Path) -> Path {
            var path = crest
            path.addLine(to: at(80, 80))
            path.addLine(to: at(0, 80))
            path.closeSubpath()
            return path
        }
        let snowFill = Gradient(stops: [.init(color: ReadingsPalette.snowTop, location: 0), .init(color: ReadingsPalette.snowMiddle, location: 0.45),
                                        .init(color: ReadingsPalette.snowBottom, location: 1)])
        let white = Gradient(stops: [.init(color: .white, location: 0), .init(color: .white.opacity(0.12), location: 0.3),
                                     .init(color: .white.opacity(0.12), location: 0.7), .init(color: .white, location: 1)])
        context.drawLayer { layer in
            let from = at(6, 6), to = at(74, 74)
            layer.clip(to: Path(ellipseIn: CGRect(x: from.x, y: from.y, width: to.x - from.x, height: to.y - from.y)))
            layer.fill(filled(back), with: .color(ReadingsPalette.snowBehind))
            layer.fill(filled(front), with: .linearGradient(snowFill, startPoint: at(40, top - 3), endPoint: at(40, 80)))
            for crest in [back, front] {
                layer.stroke(crest, with: .linearGradient(white, startPoint: at(6, 40), endPoint: at(74, 40)), lineWidth: 2.6 * scale)
            }
            guard fraction < 0.9 else { return }
            for (x, share, r) in Self.flakes {
                let c = at(x, 7 + (top - 9) * share)
                layer.fill(Path(ellipseIn: CGRect(x: c.x - r * scale, y: c.y - r * scale, width: 2 * r * scale, height: 2 * r * scale)),
                           with: .color(.white.opacity(0.85)))
            }
        }
    }

    var body: some View {
        let scale = size / 80
        ZStack {
            Canvas { context, canvasSize in
                let center = CGPoint(x: canvasSize.width / 2, y: canvasSize.height / 2)
                let outerR = 36.5 * scale
                let outerPath = Path(ellipseIn: CGRect(x: center.x - outerR, y: center.y - outerR,
                                                       width: outerR * 2, height: outerR * 2))
                context.fill(outerPath, with: .color(ReadingsPalette.dialFill))

                if fraction > 0, snow {
                    drawSnow(context, canvasSize, scale: scale)
                } else if fraction > 0 {
                    let innerR = 34 * scale
                    let clipRect = CGRect(x: center.x - innerR, y: center.y - innerR,
                                          width: innerR * 2, height: innerR * 2)
                    let clipPath = Path(ellipseIn: clipRect)
                    let topY = clipRect.maxY - CGFloat(fraction) * clipRect.height
                    // Gentle wave matching the reference SVG; flattened near full glass so 100% fills cleanly.
                    let amp = 2.5 * scale * CGFloat(min(1, (1 - fraction) * 5))
                    let seg = canvasSize.width / 4
                    var wave = Path()
                    wave.move(to: CGPoint(x: 0, y: topY))
                    wave.addQuadCurve(to: CGPoint(x: seg, y: topY),
                                      control: CGPoint(x: seg * 0.5, y: topY - amp))
                    wave.addQuadCurve(to: CGPoint(x: seg * 2, y: topY),
                                      control: CGPoint(x: seg * 1.5, y: topY + amp))
                    wave.addQuadCurve(to: CGPoint(x: seg * 3, y: topY),
                                      control: CGPoint(x: seg * 2.5, y: topY - amp))
                    wave.addQuadCurve(to: CGPoint(x: canvasSize.width, y: topY),
                                      control: CGPoint(x: seg * 3.5, y: topY + amp))
                    wave.addLine(to: CGPoint(x: canvasSize.width, y: canvasSize.height))
                    wave.addLine(to: CGPoint(x: 0, y: canvasSize.height))
                    wave.closeSubpath()

                    context.drawLayer { layer in
                        layer.clip(to: clipPath)
                        let gradient = Gradient(colors: [ReadingsPalette.waterTop, ReadingsPalette.waterBottom])
                        layer.fill(wave, with: .linearGradient(gradient,
                                                               startPoint: CGPoint(x: center.x, y: topY - amp),
                                                               endPoint: CGPoint(x: center.x, y: clipRect.maxY)))
                    }
                }

                context.stroke(outerPath, with: .color(.white.opacity(0.24)), lineWidth: 2.5 * scale)
            }

            VStack(spacing: -1) {
                Text(verbatim: value)
                    .font(fixedInter(20 * scale, .bold))
                    .monospacedDigit()
                    .foregroundStyle(.white)
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                    .shadow(color: .black.opacity(fraction > 0.35 ? 0.35 : 0), radius: 1.5)
                if let unit {
                    Text(verbatim: unit)
                        .font(fixedInter(11 * scale, .semibold))
                        .foregroundStyle(snow ? .white : ReadingsPalette.unitInk)
                        .lineLimit(1)
                        .shadow(color: .black.opacity(fraction > 0.25 ? 0.35 : 0), radius: 1.5)
                }
            }
            .padding(.horizontal, 8 * scale)
        }
        .frame(width: size, height: size)
    }
}

// MARK: - 2. Wind compass dial

private struct WindDial: View {
    let value: String
    let unit: String?
    let arrowDegrees: Double?
    let size: CGFloat

    var body: some View {
        let scale = size / 80
        let isWord = unit == nil && value != ValueText.missing
        ZStack {
            Canvas { context, canvasSize in
                let center = CGPoint(x: canvasSize.width / 2, y: canvasSize.height / 2)
                let r = 37 * scale
                let rim = Path(ellipseIn: CGRect(x: center.x - r, y: center.y - r, width: r * 2, height: r * 2))
                context.fill(rim, with: .color(ReadingsPalette.dialFill))
                context.stroke(rim, with: .color(.white.opacity(0.2)), lineWidth: 1.5 * scale)

                // 24 compass ticks (cardinals longer and brighter)
                for i in 0..<24 {
                    let cardinal = i % 6 == 0
                    let angle = Double(i) * 15 * .pi / 180
                    let outerR = 33 * scale
                    let innerR = (cardinal ? 26 : 29.5) * scale
                    var tick = Path()
                    tick.move(to: CGPoint(x: center.x + outerR * sin(angle), y: center.y - outerR * cos(angle)))
                    tick.addLine(to: CGPoint(x: center.x + innerR * sin(angle), y: center.y - innerR * cos(angle)))
                    context.stroke(tick, with: .color(.white.opacity(cardinal ? 0.85 : 0.32)), lineWidth: 1.7 * scale)
                }

                // Teal arrow at the rim pointing where the wind blows TO (arrowDegrees = 0 is North/top).
                if let arrowDegrees {
                    let rad = arrowDegrees * .pi / 180
                    var dart = Path()
                    // Drawn pointing North (top, outward) in 80x80 coords, then rotated clockwise by arrowDegrees.
                    dart.move(to: CGPoint(x: 0, y: -36.5 * scale))
                    dart.addLine(to: CGPoint(x: -5 * scale, y: -27.5 * scale))
                    dart.addQuadCurve(to: CGPoint(x: 5 * scale, y: -27.5 * scale),
                                      control: CGPoint(x: 0, y: -29.7 * scale))
                    dart.closeSubpath()

                    var transform = CGAffineTransform(translationX: center.x, y: center.y)
                    transform = transform.rotated(by: rad)
                    context.fill(dart.applying(transform), with: .color(ReadingsPalette.wind))
                }
            }

            VStack(spacing: -1) {
                Text(verbatim: value)
                    .font(fixedInter((isWord ? 15.5 : 20) * scale, .bold))
                    .monospacedDigit()
                    .foregroundStyle(.white)
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                if let unit {
                    Text(verbatim: unit)
                        .font(fixedInter(10.5 * scale, .semibold))
                        .foregroundStyle(ReadingsPalette.unitInk)
                        .lineLimit(1)
                }
            }
            .padding(.horizontal, 14 * scale)
        }
        .frame(width: size, height: size)
    }
}

// MARK: - 3. Humidity ring dial

private struct HumidityDial: View {
    let fraction: Double
    let value: String
    let size: CGFloat

    var body: some View {
        let scale = size / 80
        ZStack {
            Canvas { context, canvasSize in
                let center = CGPoint(x: canvasSize.width / 2, y: canvasSize.height / 2)
                let r = 35 * scale
                let circle = Path(ellipseIn: CGRect(x: center.x - r, y: center.y - r, width: r * 2, height: r * 2))
                context.fill(circle, with: .color(ReadingsPalette.dialFill))
                context.stroke(circle, with: .color(.white.opacity(0.15)), lineWidth: 6 * scale)

                if fraction > 0 {
                    var arc = Path()
                    arc.addArc(center: center, radius: r,
                               startAngle: .degrees(-90),
                               endAngle: .degrees(-90 + 360 * fraction),
                               clockwise: false)
                    context.stroke(arc, with: .color(ReadingsPalette.humidity),
                                   style: StrokeStyle(lineWidth: 6 * scale, lineCap: .round))
                }
            }

            Text(verbatim: value)
                .font(fixedInter(19 * scale, .bold))
                .monospacedDigit()
                .foregroundStyle(.white)
                .lineLimit(1)
                .minimumScaleFactor(0.7)
                .padding(.horizontal, 10 * scale)
        }
        .frame(width: size, height: size)
    }
}

// MARK: - 4. Pressure 270-degree dial

private struct PressureGaugeDial: View {
    let fraction: Double?
    let trend: PressureTrend?
    let value: String
    let unit: String?
    let size: CGFloat

    var body: some View {
        let scale = size / 80
        ZStack {
            Canvas { context, canvasSize in
                let center = CGPoint(x: canvasSize.width / 2, y: canvasSize.height / 2)
                let bgR = 38 * scale
                let bg = Path(ellipseIn: CGRect(x: center.x - bgR, y: center.y - bgR,
                                                width: bgR * 2, height: bgR * 2))
                context.fill(bg, with: .color(ReadingsPalette.dialFill))

                let r = 35 * scale
                let stroke = StrokeStyle(lineWidth: 6 * scale, lineCap: .round)

                var track = Path()
                track.addArc(center: center, radius: r, startAngle: .degrees(135), endAngle: .degrees(405), clockwise: false)
                context.stroke(track, with: .color(.white.opacity(0.16)), style: stroke)

                if let fraction, fraction > 0 {
                    var fill = Path()
                    fill.addArc(center: center, radius: r,
                                startAngle: .degrees(135),
                                endAngle: .degrees(135 + 270 * fraction),
                                clockwise: false)
                    context.stroke(fill, with: .color(ReadingsPalette.pressure), style: stroke)
                }

                // Trend arrow in the bottom gap (falling = down, rising = up, steady/nil = none)
                if trend == .falling || trend == .rising {
                    var arrow = Path()
                    if trend == .falling {
                        arrow.move(to: CGPoint(x: 40 * scale, y: 61 * scale))
                        arrow.addLine(to: CGPoint(x: 40 * scale, y: 72 * scale))
                        arrow.move(to: CGPoint(x: 35.5 * scale, y: 68 * scale))
                        arrow.addLine(to: CGPoint(x: 40 * scale, y: 72.5 * scale))
                        arrow.addLine(to: CGPoint(x: 44.5 * scale, y: 68 * scale))
                    } else {
                        arrow.move(to: CGPoint(x: 40 * scale, y: 72.5 * scale))
                        arrow.addLine(to: CGPoint(x: 40 * scale, y: 61.5 * scale))
                        arrow.move(to: CGPoint(x: 35.5 * scale, y: 65.5 * scale))
                        arrow.addLine(to: CGPoint(x: 40 * scale, y: 61 * scale))
                        arrow.addLine(to: CGPoint(x: 44.5 * scale, y: 65.5 * scale))
                    }
                    context.stroke(arrow, with: .color(ReadingsPalette.pressure),
                                   style: StrokeStyle(lineWidth: 2.4 * scale, lineCap: .round, lineJoin: .round))
                }
            }

            VStack(spacing: -1) {
                Text(verbatim: value)
                    .font(fixedInter(17.5 * scale, .bold))
                    .monospacedDigit()
                    .foregroundStyle(.white)
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                if let unit {
                    Text(verbatim: unit)
                        .font(fixedInter(10.5 * scale, .semibold))
                        .foregroundStyle(ReadingsPalette.unitInk)
                        .lineLimit(1)
                }
            }
            .padding(.horizontal, 12 * scale)
            .offset(y: -2 * scale)
        }
        .frame(width: size, height: size)
    }
}

// MARK: - Sun section

private struct SunSection: View {
    let solar: SolarTimes
    let now: Date
    let timeZone: TimeZone
    let compact: Bool

    var body: some View {
        let position = ReadingsText.sunPosition(solar, now: now)
        let spoken = ReadingsText.spokenSun(solar, timeZone: timeZone)

        Group {
            switch solar.kind {
            case let .normal(sunrise, sunset):
                let riseText = NowText.clock(sunrise, timeZone: timeZone)
                let setText = NowText.clock(sunset, timeZone: timeZone)
                let lengthText = ReadingsText.dayLength(solar) ?? ""
                let horizonY: CGFloat = compact ? 60 : 74
                let riseRatio: CGFloat = compact ? 0.215 : 0.205
                let labelGap: CGFloat = compact ? 9 : 11

                SunDiagramLayout(horizonY: horizonY, riseRatio: riseRatio, labelGap: labelGap) {
                    SunArcCanvas(position: position, horizonY: horizonY, riseRatio: riseRatio, compact: compact)
                        .accessibilityHidden(true)

                    VStack(spacing: 1) {
                        Text(verbatim: lengthText)
                            .font(.inter(compact ? 13 : 14, .bold, relativeTo: .subheadline))
                            .monospacedDigit()
                            .foregroundStyle(.white)
                            .lineLimit(1)
                            .minimumScaleFactor(0.8)
                        Text(verbatim: ReadingsText.ofDaylight)
                            .font(.inter(compact ? 11 : 12, .medium, relativeTo: .caption))
                            .foregroundStyle(CedarSkyTheme.secondary)
                            .lineLimit(1)
                            .minimumScaleFactor(0.8)
                    }

                    sunLabel(title: String(localized: "Sunrise"), time: riseText)
                    sunLabel(title: String(localized: "Sunset"), time: setText)
                }

            case .alwaysUp, .alwaysDown:
                let text = NowText.sun(solar, timeZone: timeZone).first?.text ?? ""
                Text(verbatim: text)
                    .font(.inter(compact ? 14 : 15, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.center)
                    .frame(maxWidth: .infinity, minHeight: compact ? 84 : 108, alignment: .center)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: spoken))
    }

    private func sunLabel(title: String, time: String) -> some View {
        VStack(spacing: 2) {
            Text(verbatim: title)
                .font(.inter(compact ? 11.5 : 12.5, .medium, relativeTo: .caption))
                .foregroundStyle(CedarSkyTheme.secondary)
                .lineLimit(1)
            Text(verbatim: time)
                .font(.inter(compact ? 14 : 16, .bold, relativeTo: .callout))
                .monospacedDigit()
                .foregroundStyle(.white)
                .lineLimit(1)
                .minimumScaleFactor(0.85)
        }
    }
}

/// Positions the canvas, daylight caption inside the arc, and Sunrise/Sunset labels centred exactly under each dot.
private struct SunDiagramLayout: Layout {
    let horizonY: CGFloat
    let riseRatio: CGFloat
    let labelGap: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard subviews.count == 4 else { return .zero }
        let width = proposal.width.flatMap { $0.isFinite ? $0 : nil } ?? 300
        let riseSize = subviews[2].sizeThatFits(.unspecified)
        let setSize = subviews[3].sizeThatFits(.unspecified)
        let totalHeight = horizonY + labelGap + max(riseSize.height, setSize.height)
        return CGSize(width: width, height: totalHeight)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard subviews.count == 4 else { return }
        let riseX = bounds.minX + bounds.width * riseRatio
        let setX = bounds.maxX - bounds.width * riseRatio
        let maxHalfLabel = max(44, (setX - riseX) * 0.48)

        // 0: Canvas
        subviews[0].place(at: bounds.origin, anchor: .topLeading,
                          proposal: ProposedViewSize(width: bounds.width, height: bounds.height))
        // 1: Daylight inside the arc, just above the horizon
        subviews[1].place(at: CGPoint(x: bounds.midX, y: bounds.minY + horizonY - 6), anchor: .bottom,
                          proposal: ProposedViewSize(width: max(60, (setX - riseX) - 24), height: nil))
        // 2: Sunrise centred exactly under sunrise dot
        subviews[2].place(at: CGPoint(x: riseX, y: bounds.minY + horizonY + labelGap), anchor: .top,
                          proposal: ProposedViewSize(width: maxHalfLabel * 2, height: nil))
        // 3: Sunset centred exactly under sunset dot
        subviews[3].place(at: CGPoint(x: setX, y: bounds.minY + horizonY + labelGap), anchor: .top,
                          proposal: ProposedViewSize(width: maxHalfLabel * 2, height: nil))
    }
}

private struct SunArcCanvas: View {
    let position: ReadingsText.SunPosition
    let horizonY: CGFloat
    let riseRatio: CGFloat
    let compact: Bool

    var body: some View {
        Canvas { context, size in
            let w = size.width
            let riseX = w * riseRatio
            let setX = w - riseX
            let midX = w / 2
            let apexY: CGFloat = compact ? 13 : 16
            let ctrlY = 2 * apexY - horizonY

            // Horizon line
            let edgeInset: CGFloat = compact ? 8 : 12
            var horizon = Path()
            horizon.move(to: CGPoint(x: edgeInset, y: horizonY))
            horizon.addLine(to: CGPoint(x: w - edgeInset, y: horizonY))
            context.stroke(horizon, with: .color(.white.opacity(0.25)), lineWidth: 1.2)

            // Dotted arc from sunrise dot to sunset dot
            var arc = Path()
            arc.move(to: CGPoint(x: riseX, y: horizonY))
            arc.addQuadCurve(to: CGPoint(x: setX, y: horizonY), control: CGPoint(x: midX, y: ctrlY))
            let arcGradient = Gradient(colors: [ReadingsPalette.sunrise, ReadingsPalette.sunset])
            context.stroke(
                arc,
                with: .linearGradient(arcGradient,
                                      startPoint: CGPoint(x: riseX, y: horizonY),
                                      endPoint: CGPoint(x: setX, y: horizonY)),
                style: StrokeStyle(lineWidth: compact ? 2.6 : 3.2, lineCap: .round, dash: [0.1, compact ? 6.5 : 7.5])
            )

            // Sunrise and sunset dots on the horizon
            let dotR: CGFloat = compact ? 4.2 : 5
            context.fill(Path(ellipseIn: CGRect(x: riseX - dotR, y: horizonY - dotR, width: dotR * 2, height: dotR * 2)),
                         with: .color(ReadingsPalette.sunrise))
            context.fill(Path(ellipseIn: CGRect(x: setX - dotR, y: horizonY - dotR, width: dotR * 2, height: dotR * 2)),
                         with: .color(ReadingsPalette.sunset))

            // Sun position
            switch position {
            case let .day(progress):
                let t = CGFloat(min(max(progress, 0), 1))
                let omt = 1 - t
                let sx = omt * omt * riseX + 2 * t * omt * midX + t * t * setX
                let sy = omt * omt * horizonY + 2 * t * omt * ctrlY + t * t * horizonY
                let haloR: CGFloat = compact ? 12 : 15
                let coreR: CGFloat = compact ? 7 : 8.5
                context.fill(Path(ellipseIn: CGRect(x: sx - haloR, y: sy - haloR, width: haloR * 2, height: haloR * 2)),
                             with: .color(ReadingsPalette.sunrise.opacity(0.22)))
                context.fill(Path(ellipseIn: CGRect(x: sx - coreR, y: sy - coreR, width: coreR * 2, height: coreR * 2)),
                             with: .color(ReadingsPalette.sunrise))

            case .afterSunset:
                let sunR: CGFloat = compact ? 5.5 : 7
                let sunX = w - (compact ? 10 : 15)
                let sunY = horizonY + (compact ? 11 : 17)
                var trail = Path()
                trail.move(to: CGPoint(x: setX + dotR + 2, y: horizonY + 0.5))
                trail.addQuadCurve(to: CGPoint(x: sunX - 1, y: sunY - 2),
                                   control: CGPoint(x: setX + (sunX - setX) * 0.65, y: horizonY + 1))
                context.stroke(trail, with: .color(.white.opacity(0.4)),
                               style: StrokeStyle(lineWidth: compact ? 1.6 : 2, lineCap: .round,
                                                  dash: [0.1, compact ? 5 : 6]))
                let sunCircle = Path(ellipseIn: CGRect(x: sunX - sunR, y: sunY - sunR, width: sunR * 2, height: sunR * 2))
                context.fill(sunCircle, with: .color(ReadingsPalette.hollowSunFill))
                context.stroke(sunCircle, with: .color(ReadingsPalette.sunrise), lineWidth: compact ? 1.8 : 2.2)

            case .beforeSunrise:
                let sunR: CGFloat = compact ? 5.5 : 7
                let sunX: CGFloat = compact ? 10 : 15
                let sunY = horizonY + (compact ? 11 : 17)
                var trail = Path()
                trail.move(to: CGPoint(x: riseX - dotR - 2, y: horizonY + 0.5))
                trail.addQuadCurve(to: CGPoint(x: sunX + 1, y: sunY - 2),
                                   control: CGPoint(x: riseX - (riseX - sunX) * 0.65, y: horizonY + 1))
                context.stroke(trail, with: .color(.white.opacity(0.4)),
                               style: StrokeStyle(lineWidth: compact ? 1.6 : 2, lineCap: .round,
                                                  dash: [0.1, compact ? 5 : 6]))
                let sunCircle = Path(ellipseIn: CGRect(x: sunX - sunR, y: sunY - sunR, width: sunR * 2, height: sunR * 2))
                context.fill(sunCircle, with: .color(ReadingsPalette.hollowSunFill))
                context.stroke(sunCircle, with: .color(ReadingsPalette.sunrise), lineWidth: compact ? 1.8 : 2.2)

            case .alwaysUp, .alwaysDown:
                break
            }
        }
    }
}

// MARK: - Moon section

private struct MoonSection: View {
    let moon: MoonPhase
    let compact: Bool

    var body: some View {
        VStack(spacing: 0) {
            MoonDisc(moon: moon)
                .frame(width: 72, height: 72)
                .accessibilityHidden(true)
            Text(verbatim: moon.name)
                .font(.inter(compact ? 13 : 14, .semibold, relativeTo: .subheadline))
                .foregroundStyle(.white)
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.top, compact ? 7 : 10)
            Text(verbatim: moon.litText)
                .font(.inter(compact ? 11 : 12.5, .regular, relativeTo: .caption))
                .foregroundStyle(CedarSkyTheme.secondary)
                .lineLimit(1)
                .padding(.top, 3)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: ReadingsText.spokenMoon(moon)))
    }
}

/// 72 pt Moon disc with the real lit shape from `MoonPhase` (northern hemisphere: waxing right, waning left).
private struct MoonDisc: View {
    let moon: MoonPhase

    var body: some View {
        Canvas { context, size in
            let s = min(size.width, size.height)
            let scale = s / 40
            let center = CGPoint(x: size.width / 2, y: size.height / 2)
            let r = 18 * scale
            let discRect = CGRect(x: center.x - r, y: center.y - r, width: r * 2, height: r * 2)
            let fullDisc = Path(ellipseIn: discRect)

            // The painting (backend/scripts/draw_moon.py), faint where the sun does not reach.
            let face = context.resolve(Image("moon"))
            context.fill(fullDisc, with: .color(ReadingsPalette.moonUnlit))
            context.drawLayer { layer in
                layer.opacity = 0.16
                layer.draw(face, in: discRect)
            }
            let f = min(max(moon.illuminated, 0), 1)
            if f > 0.005 {
                let lit = Self.litShapePath(center: center, radius: r, illuminated: f, side: ReadingsText.moonLitSide(moon))
                context.drawLayer { layer in
                    if f < 0.995 {  // a soft edge to the shadow
                        layer.clipToLayer { shade in
                            shade.addFilter(.blur(radius: 0.55 * scale))
                            shade.fill(lit, with: .color(.white))
                        }
                    }
                    layer.draw(face, in: discRect)
                }
            }
        }
        .shadow(color: Color(red: 0.84, green: 0.89, blue: 1).opacity(0.28), radius: 7)
    }

    private static func litShapePath(center: CGPoint, radius r: CGFloat, illuminated f: Double,
                                     side: ReadingsText.MoonLitSide) -> Path {
        if f >= 0.995 {
            return Path(ellipseIn: CGRect(x: center.x - r, y: center.y - r, width: r * 2, height: r * 2))
        }
        let sign: CGFloat = side == .right ? 1 : -1
        let k = CGFloat(1 - 2 * f) // +1 at new, 0 at quarter, -1 at full
        let steps = 48
        var path = Path()

        // Outer lit semicircle from top (-pi/2) to bottom (+pi/2)
        for i in 0...steps {
            let theta = -CGFloat.pi / 2 + CGFloat(i) * CGFloat.pi / CGFloat(steps)
            let pt = CGPoint(x: center.x + sign * r * cos(theta), y: center.y + r * sin(theta))
            if i == 0 { path.move(to: pt) } else { path.addLine(to: pt) }
        }
        // Terminator semi-ellipse from bottom (+pi/2) back to top (-pi/2)
        for i in 0...steps {
            let phi = CGFloat.pi / 2 - CGFloat(i) * CGFloat.pi / CGFloat(steps)
            let pt = CGPoint(x: center.x + sign * r * k * cos(phi), y: center.y + r * sin(phi))
            path.addLine(to: pt)
        }
        path.closeSubpath()
        return path
    }
}

// MARK: - Pure nonisolated text & geometry logic

nonisolated enum ReadingsText {
    /// Splits a `ValueText` string on its non-breaking space into `(value, unit)`.
    static func split(_ formatted: String) -> (value: String, unit: String?) {
        guard let idx = formatted.firstIndex(of: "\u{00A0}") else {
            return (formatted, nil)
        }
        let value = String(formatted[..<idx])
        let unit = String(formatted[formatted.index(after: idx)...])
        return (value, unit.isEmpty ? nil : unit)
    }

    /// Rain or mixed in mm; new snow in cm when snow alone fell.
    static func amount(_ mm: Double?, snowCM: Double?, unit: RainUnit) -> String {
        guard let snowCM else { return ValueText.precipitation(mm, in: unit) }
        if snowCM == 0 { return unit == .inches ? "0\u{00A0}in" : "0\u{00A0}cm" }
        return DayRowText.snowDepth(waterMM: snowCM, unit: unit)
    }

    /// Water height fraction for the Last hour dial: `min(1, sqrt(mm / 10))`; 0 at 0 or missing.
    static func waterFraction(_ mm: Double?) -> Double {
        guard let mm, mm > 0 else { return 0 }
        return min(1, sqrt(mm / 10))
    }

    /// Secondary fact under Last hour:
    /// - `"0.2 mm since 11 PM"` when `soFarSince` falls on today's local date at or after 12:00
    /// - `"4.8 mm today"` otherwise
    /// - `nil` when `precipSoFarMM` is missing
    static func precipFact(_ observation: StationObservation, unit: RainUnit, now: Date,
                           timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> String? {
        guard let total = observation.precipSoFarMM else { return nil }
        let amount = Self.amount(total, snowCM: observation.snowSoFarCM, unit: unit)
        if let since = observation.soFarSince {
            var calendar = Calendar(identifier: .gregorian)
            calendar.timeZone = timeZone
            if LocalDate.of(since, in: timeZone) == LocalDate.of(now, in: timeZone),
               calendar.component(.hour, from: since) >= 12 {
                let time = NowText.sinceTime(since, now: now, timeZone: timeZone, locale: locale)
                return String(localized: "\(amount) since \(time)",
                              comment: "Now card: precipitation so far today. Values: amount, start of the climate day")
            }
        }
        return String(localized: "\(amount) today",
                      comment: "Readings panel, under Last hour: precipitation total today. Value: formatted amount with unit")
    }

    struct WindDisplay: Equatable, Sendable {
        let value: String
        let unit: String?
        let fact: String?
        let arrowDegrees: Double?
        let isForecast: Bool
        let spoken: String
    }

    /// Station wind when present; forecast hour wind (always labelled "Forecast") when station wind is nil; missing dash otherwise.
    static func wind(_ observation: StationObservation?, hour: ForecastHour?, unit: WindUnit) -> WindDisplay {
        if let observation, let kmh = observation.windKMH {
            let whole = ValueText.windWhole(kmh, in: unit)
            if whole == 0 {
                return WindDisplay(
                    value: String(localized: "Calm", comment: "Now card: wind rounds to 0"),
                    unit: nil,
                    fact: nil,
                    arrowDegrees: nil,
                    isForecast: false,
                    spoken: NowText.spokenWind(observation, unit: unit)
                )
            }
            let parts = split(ValueText.wind(kmh, in: unit))
            let compass = observation.windDirDeg.map { ValueText.compass($0) }
            let gust = NowText.gustWhole(observation, unit: unit)
            let fact: String? = switch (compass, gust) {
            case let (c?, g?):
                "\(c) · " + String(localized: "gusts \(g)", comment: "Now card: wind gust, number only, as on the canvas")
            case let (c?, nil):
                c
            case let (nil, g?):
                String(localized: "Gusts \(g)", comment: "Readings panel, under Wind when direction is missing")
            case (nil, nil):
                nil
            }
            return WindDisplay(
                value: parts.value,
                unit: parts.unit,
                fact: fact,
                arrowDegrees: NowText.arrowDegrees(observation, unit: unit),
                isForecast: false,
                spoken: NowText.spokenWind(observation, unit: unit)
            )
        }

        if let hour, let kmh = hour.windKMH {
            let whole = ValueText.windWhole(kmh, in: unit)
            if whole == 0 {
                return WindDisplay(
                    value: String(localized: "Calm", comment: "Now card: wind rounds to 0"),
                    unit: nil,
                    fact: String(localized: "Forecast", comment: "Readings panel, under Wind when showing forecast wind without direction"),
                    arrowDegrees: nil,
                    isForecast: true,
                    spoken: String(localized: "Forecast wind, Calm", comment: "VoiceOver, Readings panel: forecast wind is calm")
                )
            }
            let formatted = ValueText.wind(kmh, in: unit)
            let parts = split(formatted)
            if let dir = hour.windDirDeg {
                let arrow = ((dir + 180).truncatingRemainder(dividingBy: 360) + 360).truncatingRemainder(dividingBy: 360)
                let compass = ValueText.compass(dir)
                return WindDisplay(
                    value: parts.value,
                    unit: parts.unit,
                    fact: String(localized: "Forecast, \(compass)",
                                 comment: "Readings panel, under Wind when showing forecast wind. Value: compass point, e.g. NE"),
                    arrowDegrees: arrow,
                    isForecast: true,
                    spoken: String(localized: "Forecast wind, \(formatted), from the \(ValueText.spokenCompass(dir))",
                                   comment: "VoiceOver, Readings panel: forecast wind with speed and direction")
                )
            }
            return WindDisplay(
                value: parts.value,
                unit: parts.unit,
                fact: String(localized: "Forecast", comment: "Readings panel, under Wind when showing forecast wind without direction"),
                arrowDegrees: nil,
                isForecast: true,
                spoken: String(localized: "Forecast wind, \(formatted)",
                               comment: "VoiceOver, Readings panel: forecast wind with speed only")
            )
        }

        return WindDisplay(
            value: ValueText.missing,
            unit: nil,
            fact: nil,
            arrowDegrees: nil,
            isForecast: false,
            spoken: observation.map { NowText.spokenWind($0, unit: unit) }
                ?? String(localized: "Wind") + ", " + ValueText.missing
        )
    }

    /// Relative humidity fill fraction, 0 to 1.
    static func humidityFraction(_ percent: Double?) -> Double {
        guard let percent else { return 0 }
        return min(max(percent / 100, 0), 1)
    }

    /// Pressure dial fill fraction: `clamp((kPa - 98) / 6, 0, 1)`, or nil when missing.
    static func pressureFraction(_ kPa: Double?) -> Double? {
        guard let kPa else { return nil }
        return min(max((kPa - 98) / 6, 0), 1)
    }

    /// Pressure tendency for the dial arrow (`.rising`, `.falling`, `.steady`, or nil).
    static func pressureTrend(_ tendency: String?) -> PressureTrend? {
        PressureTrend(tendency)
    }

    /// Length of daylight between sunrise and sunset ("7 h 22 min"), using non-breaking spaces before units.
    static func dayLength(_ solar: SolarTimes) -> String? {
        guard case let .normal(sunrise, sunset) = solar.kind else { return nil }
        let totalMinutes = max(0, Int((sunset.timeIntervalSince(sunrise) / 60).rounded()))
        let hours = totalMinutes / 60
        let minutes = totalMinutes % 60
        if hours > 0 && minutes > 0 {
            return String(localized: "\(hours)\u{00A0}h \(minutes)\u{00A0}min",
                          comment: "Sun panel: length of daylight in hours and minutes")
        }
        if hours > 0 {
            return String(localized: "\(hours)\u{00A0}h",
                          comment: "Sun panel: length of daylight in whole hours")
        }
        return String(localized: "\(minutes)\u{00A0}min",
                      comment: "Sun panel: length of daylight under an hour")
    }

    static let ofDaylight = String(localized: "of daylight",
                                   comment: "Sun panel: caption under the daylight length")

    enum SunPosition: Equatable, Sendable {
        case beforeSunrise
        case day(progress: Double)
        case afterSunset
        case alwaysUp
        case alwaysDown
    }

    /// Where the sun sits relative to the horizon arc.
    static func sunPosition(_ solar: SolarTimes, now: Date) -> SunPosition {
        switch solar.kind {
        case .alwaysUp: return .alwaysUp
        case .alwaysDown: return .alwaysDown
        case let .normal(sunrise, sunset):
            if now < sunrise { return .beforeSunrise }
            if now >= sunset { return .afterSunset }
            let progress = SunArc.progress(solar, now: now)?.progress ?? 0
            return .day(progress: progress)
        }
    }

    /// VoiceOver sentence for the sun section.
    static func spokenSun(_ solar: SolarTimes, timeZone: TimeZone, locale: Locale = .autoupdatingCurrent) -> String {
        let lines = NowText.sun(solar, timeZone: timeZone, locale: locale)
        guard case .normal = solar.kind, lines.count == 2, let length = dayLength(solar) else {
            return lines.map(\.spoken).joined(separator: ", ")
        }
        return String(localized: "\(lines[0].spoken), \(lines[1].spoken), \(length) of daylight",
                      comment: "VoiceOver, Sun panel: sunrise time, sunset time and daylight length")
    }

    enum MoonLitSide: Equatable, Sendable {
        case right
        case left
    }

    /// Lit side of the Moon disc in the northern hemisphere: waxing on the right, waning on the left.
    static func moonLitSide(_ moon: MoonPhase) -> MoonLitSide {
        moon.elongation < 180 ? .right : .left
    }

    static func spokenHumidity(_ observation: StationObservation, unit: TemperatureUnit) -> String {
        let value = ValueText.percent(observation.humidity.map { Int($0.rounded()) })
        return [String(localized: "Humidity"), value, NowText.dewNote(observation.dewPoint, unit: unit)]
            .compactMap { $0 }
            .joined(separator: ", ")
    }

    static func spokenPressure(_ observation: StationObservation, unit: PressureUnit) -> String {
        let value = ValueText.pressure(observation.pressureKPA, in: unit)
        return [String(localized: "Pressure"), value, NowText.tendency(observation.pressureTendency)]
            .compactMap { $0 }
            .joined(separator: ", ")
    }

    static func spokenMoon(_ moon: MoonPhase) -> String {
        String(localized: "Moon: \(moon.name), \(moon.litText).", comment: "VoiceOver, moon tile")
    }

    /// Panel widths in the wide Mac layout: Sun & Moon up to 500 pt, instruments take the rest.
    static func wideWidths(totalWidth: CGFloat, spacing: CGFloat = 14) -> (instruments: CGFloat, sunMoon: CGFloat) {
        let available = max(0, totalWidth - spacing)
        let sun = min(500, (available * 0.475).rounded())
        return (instruments: max(0, available - sun), sunMoon: sun)
    }
}
