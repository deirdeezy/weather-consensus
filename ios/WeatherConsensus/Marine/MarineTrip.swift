#if os(iOS)
import SwiftUI
import Charts

nonisolated struct TripWindow {
    let launch: Date
    let back: Date
    var valid: Bool { back > launch }
    var elapsed: TimeInterval { back.timeIntervalSince(launch) }
}

struct MarineTrip: View {
    let area: CoastalArea
    let placeID: String
    @Environment(\.marineWindUnit) private var windUnit
    let doc: MarineForecast?
    let now: Date
    let cached: Bool
    @Binding var launch: Date
    @Binding var back: Date
    #if DEBUG
    @State var showExample = false
    #endif

    var body: some View {
        MarineCard(title: "Launch and return") {
            Text("Kitimat local time").font(.footnote)
            timePicker("Launch", $launch)
            timePicker("Return", $back)
        }
        let trip = TripWindow(launch: launch, back: back)
        if trip.valid {
            MarineCard(title: "Trip timeline", beta: true) {
                Text("Nanakwa Shoal atmospheric grid · wind and gusts by forecast hour")
                let hours = (doc?.hours(at: now) ?? []).filter {
                    $0.time <= back && $0.time.addingTimeInterval(3600) > launch
                }
                if !hours.isEmpty {
                    Chart {
                        ForEach(hours) { hour in
                            if let v = hour.wind {
                                PointMark(x: .value("Time", max(launch, hour.time)), y: .value("Knots", v / 1.852))
                                    .foregroundStyle(.cyan).symbol(.circle)
                            }
                            if let v = hour.gust {
                                PointMark(x: .value("Time", max(launch, hour.time)), y: .value("Knots", v / 1.852))
                                    .foregroundStyle(.orange).symbol(.diamond)
                            }
                        }
                        RuleMark(x: .value("Launch", launch)).foregroundStyle(.secondary)
                        RuleMark(x: .value("Return", back)).foregroundStyle(.secondary)
                    }
                    .chartXScale(domain: launch...back)
                    .chartYAxisLabel(String(localized: "Wind (kt)"))
                    .frame(height: 130).environment(\.colorScheme, .dark)
                    HStack(spacing: 10) {
                        Label("Wind", systemImage: "circle.fill").foregroundStyle(.cyan)
                        Label("Gusts", systemImage: "diamond.fill").foregroundStyle(.orange)
                        Text("kt")
                    }.font(.footnote)
                }
                tripRow("Launch", launch)
                Divider()
                tripRow("Return", back)
                if let b = doc?.official, b.warningsVerified(at: now, cached: cached), !b.events.isEmpty {
                    Text("ECCC at \(MarineFormat.time(b.checked, area.zone))").bold()
                    ForEach(Array(b.events.enumerated()), id: \.offset) { _, e in
                        Text(verbatim: "\(e.location) · \(e.name) · \(e.status)")
                    }
                }
                if MarineWarning.isShown(doc?.official, now: now, cached: cached) {
                    Text("The warning check below describes its check time. Recheck before each leg.").font(.footnote)
                }
                MarineModelCredit()
            }
            MarineWarning(area: area, bulletin: doc?.official, now: now, cached: cached)
        } else { Text("Choose a return date and time after launch.").marineBanner() }

        MarineCard(title: "Station tides") {
            Text("Kitimat · CHS 09140 · Chart Datum").font(.headline)
            if placeID == "mk-bay-marina" {
                Text("Kitimat station is across the upper arm from MK Bay Marina. Ramp heights and time offsets are unverified.")
            } else {
                Text("Reference for the head of Kitimat Arm. Choose the station for your launch farther down-channel.")
            }
            Link("Open CHS tide curve, highs and lows", destination: area.tideURL).foregroundStyle(.cyan).multilineTextAlignment(.leading)
            Text("In-app heights and tide movement unavailable. Current and slack predictions unavailable at this launch.")
            #if DEBUG
            Toggle("Show SAMPLE tide timeline", isOn: $showExample)
            if showExample && trip.valid { SampleTideChart(trip: trip) }
            #endif
        }
    }

    private func timePicker(_ title: LocalizedStringKey, _ value: Binding<Date>) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).bold()
            DatePicker(selection: value) { Text(title) }.labelsHidden()
        }.frame(maxWidth: .infinity, alignment: .leading)
    }

    private func tripRow(_ title: LocalizedStringKey, _ date: Date) -> some View {
        let hour = doc?.hour(for: date, now: now)
        return VStack(alignment: .leading, spacing: 4) {
            HStack { Text(title).bold(); Spacer(); Text(verbatim: MarineFormat.time(date, area.zone) + " " + (area.zone.abbreviation(for: date) ?? "")) }
            Text("Wind \(MarineFormat.wind(hour?.wind, direction: hour?.direction, unit: windUnit)) · Gust \(MarineFormat.wind(hour?.gust, unit: windUnit))")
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
    @State private var feet = false
    private let zone = TimeZone(identifier: "America/Vancouver")!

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
#endif
