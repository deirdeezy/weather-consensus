#if os(iOS)
import SwiftUI

/// Group remaining UTC hours by the coastal calendar, including partial boundary days.
struct MarineOutlook: View {
    let hours: [MarineForecast.Hour]
    let zone: TimeZone
    @Environment(\.unitChoice) private var units
    @Environment(\.marineWindUnit) private var windUnit

    var body: some View {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = zone
        let groups = Dictionary(grouping: hours) { calendar.startOfDay(for: $0.time) }
        return MarineCard(title: "Next days", beta: true) {
            if groups.isEmpty { Text("Model outlook unavailable.") }
            ForEach(groups.keys.sorted(), id: \.self) { day in
                let rows = groups[day] ?? []
                let wind = rows.compactMap(\.wind)
                let gust = rows.compactMap(\.gust).max()
                let dates = Date.FormatStyle(date: .abbreviated, time: .omitted, timeZone: zone)
                DisclosureGroup {
                    ForEach(rows) { hour in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(verbatim: MarineFormat.time(hour.time, zone, day: false)).bold()
                            Text("Wind \(MarineFormat.wind(hour.wind, direction: hour.direction, unit: windUnit)) · Gust \(MarineFormat.wind(hour.gust, unit: windUnit))")
                            Text("Precip \(hour.rain.map { ValueText.precipitation($0, in: units.rain) } ?? MarineFormat.missing) · Visibility \(MarineFormat.visibility(hour.visibility, miles: units.rain == .inches))")
                        }.font(.footnote).frame(maxWidth: .infinity, alignment: .leading)
                    }
                } label: {
                    VStack(alignment: .leading, spacing: 3) {
                        Text(verbatim: day.formatted(dates)).bold()
                        Text("Wind \(MarineFormat.wind(wind.min(), unit: windUnit)) to \(MarineFormat.wind(wind.max(), unit: windUnit)) · Gust \(MarineFormat.wind(gust, unit: windUnit))")
                    }
                }
            }
            Text("Range across available hours. Expand a day for direction, rain and visibility.").font(.footnote)
            MarineModelCredit()
        }
    }
}
#endif
