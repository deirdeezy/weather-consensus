import SwiftUI
import Charts

nonisolated struct TripWindow {
    let launch: Date
    let back: Date
    var valid: Bool { back > launch }
    var elapsed: TimeInterval { back.timeIntervalSince(launch) }

    /// Model hours that overlap the trip, from the launch hour to the return hour.
    func hours(_ all: [MarineForecast.Hour]) -> [MarineForecast.Hour] {
        all.filter { $0.time <= back && $0.time.addingTimeInterval(3600) > launch }
    }
}

/// Launch and return pickers, the wind at each end, the strongest hour between them and the wind chart.
struct MarineTripCard: View {
    let area: CoastalArea
    let doc: MarineForecast?
    let now: Date
    let cached: Bool
    @Binding var launch: Date
    @Binding var back: Date
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let trip = TripWindow(launch: launch, back: back)
        let hours = trip.hours(doc?.hours(at: now) ?? [])
        let peak = hours.filter { $0.wind != nil }.max { $0.wind! < $1.wind! }
        MarineCard(title: "Trip planner", icon: "sailboat", beta: true) {
            pickers
            if !trip.valid {
                MarineEmpty(icon: "arrow.uturn.backward", text: String(localized: "Choose a return time after the launch."))
            } else {
                ends(trip)
                if let peak {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Strongest model wind").font(.inter(12.5, .bold, relativeTo: .caption))
                            .foregroundStyle(Color(Palette.textSecondary))
                        let value = Text(verbatim: MarineFormat.wind(peak.wind, direction: peak.direction))
                            .font(.inter(22, .extraBold, relativeTo: .title3))
                        ViewThatFits(in: .horizontal) {
                            HStack(alignment: .firstTextBaseline, spacing: 8) {
                                value
                                LevelPills(windKmh: peak.wind, gustKmh: hours.compactMap(\.gust).max())
                            }
                            VStack(alignment: .leading, spacing: 4) {
                                value
                                LevelPills(windKmh: peak.wind, gustKmh: hours.compactMap(\.gust).max())
                            }
                        }
                        Text("\(MarineFormat.clock(peak.time, now: now, area.zone))\(gustText(hours))")
                            .font(.inter(13.5, .semibold, relativeTo: .subheadline))
                            .foregroundStyle(Color(Palette.textBody))
                    }
                    .fixedSize(horizontal: false, vertical: true)
                }
                if hours.isEmpty {
                    MarineEmpty(icon: "clock.badge.exclamationmark", text: String(localized: "No model wind for these times."))
                } else {
                    MarineWindChart(hours: hours, zone: area.zone,
                                    markers: [.init(date: launch, label: String(localized: "Launch")),
                                              .init(date: back, label: String(localized: "Return"))])
                    MarineChartKey()
                }
                warningNote
            }
            MarineModelCredit()
        }
    }

    private var pickers: some View {
        VStack(spacing: 0) {
            picker("Launch", $launch)
            Divider().overlay(Color.white.opacity(0.12))
            picker("Return", $back)
        }
        .padding(.horizontal, 12)
        .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Color(Palette.heroPanel)))
    }

    /// One row per end: the name on the left, date and time on the right; stacked at large text.
    private func picker(_ title: LocalizedStringKey, _ value: Binding<Date>) -> some View {
        let layout = typeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
            : AnyLayout(HStackLayout(spacing: 8))
        return layout {
            Text(title)
                .font(.inter(15, .bold, relativeTo: .body))
                .foregroundStyle(.white)
                .lineLimit(1)
                .layoutPriority(1)
            if !typeSize.isAccessibilitySize { Spacer(minLength: 0) }
            DatePicker(selection: value, displayedComponents: [.date, .hourAndMinute]) { Text(title) }
                .labelsHidden()
                .datePickerStyle(.compact)
                .environment(\.colorScheme, .dark)
                .tint(Color(Palette.link))
        }
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func ends(_ trip: TripWindow) -> some View {
        let layout = typeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(spacing: 8))
            : AnyLayout(HStackLayout(alignment: .top, spacing: 8))
        return layout {
            end(String(localized: "At launch"), trip.launch)
            end(String(localized: "At return"), trip.back)
        }
        .fixedSize(horizontal: false, vertical: true)
    }

    private func end(_ title: String, _ date: Date) -> some View {
        let hour = doc?.hour(for: date, now: now)
        return MarineTile(title: title, icon: "clock",
                          value: MarineFormat.wind(hour?.wind, direction: hour?.direction),
                          notes: [MarineFormat.clock(date, now: now, area.zone),
                                  hour?.gust == nil ? String(localized: "No model hour") : String(localized: "Gusts \(MarineWind.knotsText(hour?.gust))")],
                          strength: MarineStrength(kmh: hour?.wind),
                          gust: MarineStrength.gustCaution(gustKmh: hour?.gust, windKmh: hour?.wind))
    }

    private func gustText(_ hours: [MarineForecast.Hour]) -> String {
        guard let g = hours.compactMap(\.gust).max() else { return "" }
        return String(localized: " · gusts to \(MarineWind.knotsText(g)) in this trip")
    }

    @ViewBuilder private var warningNote: some View {
        if let b = doc?.official, b.warningsVerified(at: now, cached: cached), !b.events.isEmpty {
            Label {
                Text("ECCC lists a marine warning. See the top of this tab.")
            } icon: { Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(Color(AlertLevel.orange.fill)) }
            .font(.inter(13.5, .bold, relativeTo: .subheadline))
        } else {
            Text("Recheck ECCC's forecast and warnings before each leg.")
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// Tides: the official CHS prediction by link only. The app copies no CHS values.
struct MarineTideCard: View {
    let area: CoastalArea
    let launch: Date
    let back: Date
    #if DEBUG
    @State private var showExample = false
    #endif

    var body: some View {
        MarineCard(title: "Tides", icon: "water.waves.and.arrow.trianglehead.up") {
            VStack(alignment: .leading, spacing: 3) {
                Text("\(area.tideStationName) · CHS station \(area.station)").font(.inter(16, .extraBold, relativeTo: .headline))
                Text("Heights above Chart Datum").font(.inter(12.5, .semibold, relativeTo: .caption))
                    .foregroundStyle(Color(Palette.textSecondary))
            }
            Link(destination: area.tideURL) {
                HStack(spacing: 10) {
                    Image(systemName: "chart.xyaxis.line").font(.system(size: 16, weight: .semibold))
                    VStack(alignment: .leading, spacing: 1) {
                        Text("Open the official tide prediction").font(.inter(15, .extraBold, relativeTo: .body))
                        Text("Highs, lows and the curve on tides.gc.ca").font(.inter(12.5, .medium, relativeTo: .caption))
                    }
                    .multilineTextAlignment(.leading)
                    .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 0)
                    Image(systemName: "arrow.up.right").font(.system(size: 13, weight: .bold))
                }
                .foregroundStyle(Color(Palette.cardInner))
                .padding(.horizontal, 14).padding(.vertical, 11)
                .frame(maxWidth: .infinity, minHeight: 52, alignment: .leading)
                .background(RoundedRectangle(cornerRadius: 16, style: .continuous).fill(Color(Palette.link)))
            }
            .accessibilityHint(Text("Opens in your browser"))
            Text("Tide times and heights come from the Canadian Hydrographic Service. This app links to them and does not copy them.")
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
            Text(verbatim: area.tideNote)
                .font(.inter(12.5, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
            #if DEBUG
            Toggle("Show SAMPLE tide timeline (Debug only)", isOn: $showExample)
                .font(.inter(13, .semibold, relativeTo: .footnote))
                .tint(Color(Palette.link))
            let trip = TripWindow(launch: launch, back: back)
            if showExample && trip.valid { SampleTideChart(trip: trip, zone: area.zone) }
            #endif
        }
    }
}

#if DEBUG
/// Synthetic gauge, deliberately independent of the CHS station and its predictions.
enum SampleTide {
    static func height(at date: Date) -> Double {
        let seconds = date.timeIntervalSince1970.truncatingRemainder(dividingBy: 43200)
        return 2 - cos(2 * .pi * seconds / 43200)
    }

    static func trend(at date: Date) -> String {
        let slope = sin(2 * .pi * date.timeIntervalSince1970.truncatingRemainder(dividingBy: 43200) / 43200)
        if abs(slope) < 0.000001 { return String(localized: "Turning") }
        return slope > 0 ? String(localized: "Rising") : String(localized: "Falling")
    }
}

struct SampleTideChart: View {
    let trip: TripWindow
    var zone = TimeZone(identifier: "America/Vancouver")!
    @State private var feet = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack { Text("SAMPLE · fictional gauge").bold(); BetaPill() }
            Text("Illustration only · synthetic Chart Datum")
            Toggle("Show heights in feet", isOn: $feet)
            let cycle = floor(trip.launch.timeIntervalSince1970 / 43200) * 43200
            let start = Date(timeIntervalSince1970: cycle)
            let points = (0...72).map { i in start.addingTimeInterval(Double(i) * 1800) }
            let end = points.last!
            Chart {
                ForEach(points, id: \.self) { date in
                    LineMark(x: .value("Time", date), y: .value("Height", SampleTide.height(at: date) * (feet ? 1 / 0.3048 : 1)))
                        .foregroundStyle(.cyan)
                }
                RuleMark(x: .value("Launch", trip.launch)).annotation { Text("Launch").font(.caption) }
                if trip.back <= end {
                    RuleMark(x: .value("Return", trip.back)).annotation { Text("Return").font(.caption) }
                }
            }.chartYAxisLabel(feet ? String(localized: "SAMPLE ft") : String(localized: "SAMPLE m"))
                .frame(height: 140).environment(\.colorScheme, .dark)
            ForEach([trip.launch, trip.back], id: \.self) { date in
                if date <= end {
                    let trend = SampleTide.trend(at: date)
                    Text("SAMPLE · \(MarineFormat.time(date, zone)) · \(MarineFormat.height(SampleTide.height(at: date), feet: feet)) · \(trend)")
                } else { Text("Return outside SAMPLE tide coverage.") }
            }
            ForEach([0, 6, 12, 18, 24, 30, 36], id: \.self) { h in
                let date = start.addingTimeInterval(Double(h) * 3600)
                let type = h.isMultiple(of: 12) ? String(localized: "Low") : String(localized: "High")
                Text("SAMPLE \(type) · \(MarineFormat.time(date, zone)) · \(MarineFormat.height(SampleTide.height(at: date), feet: feet))")
            }
        }.font(.footnote)
    }
}
#endif
