import SwiftUI

/// Environment Canada alerts between the hero and readings.
/// - Each event in effect: a banner with ECCC's description exactly
///   as sent. Tap opens the details: the description, type, issue and expiry times, ECCC's link and the credit.
/// - The last check is old or missing: a plain warning that alerts were not checked since then, with ECCC's page, so
///   the screen never implies "no alerts" (safety rule).
/// - Checked recently, completely and verified, with nothing in effect: nothing at all, to save space (owner, to-do #68).
/// Not ours and not official: credited to ECCC, no ECCC names, logos or crests, no "official" wording.
struct AlertsSection: View {
    let alerts: EcccAlerts
    let now: Date
    let timeZone: TimeZone
    /// The alert whose details are open, by id. The sheet always shows the event as it is in the current file and
    /// closes when the event ends, expires or is gone (to-do #56).
    @State private var opened: OpenedAlert?

    struct OpenedAlert: Identifiable, Equatable {
        let id: String
    }

    /// Whether Weather shows anything about alerts: an event in effect, or a check that is not complete, recent and
    /// verified. A good check with nothing in effect shows nothing (owner, to-do #68); there is no all-clear line.
    static func isShown(_ alerts: EcccAlerts, now: Date) -> Bool {
        !alerts.active(now: now).isEmpty || showsNotChecked(alerts, now: now)
    }

    /// Whether the screen shows "Alerts not checked ... may be in effect": any check that is not complete, recent
    /// and verified. Shown alongside any warnings that could be read.
    static func showsNotChecked(_ alerts: EcccAlerts, now: Date) -> Bool {
        !alerts.isCheckGood(now: now)
    }

    /// The event an open sheet should show now: the same alert in the current file, still in effect; nil closes it.
    static func current(_ id: String?, in alerts: EcccAlerts, now: Date) -> EcccAlerts.Event? {
        guard let id else { return nil }
        return alerts.active(now: now).first { $0.id == id }
    }

    var body: some View {
        let active = alerts.active(now: now)
        VStack(alignment: .leading, spacing: 10) {
            ForEach(active) { event in
                Button { opened = OpenedAlert(id: event.id) } label: {
                    AlertBanner(event: event, area: AlertText.area(alerts, now: now), now: now, timeZone: timeZone)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(Text(verbatim: AlertText.spoken(event, area: AlertText.area(alerts, now: now),
                                                                    now: now, timeZone: timeZone)))
                .accessibilityHint(Text("Opens the alert details", comment: "VoiceOver hint on an alert banner"))
            }
            if Self.showsNotChecked(alerts, now: now) {
                NotCheckedBanner(alerts: alerts, now: now, timeZone: timeZone)
            }
        }
        .sheet(item: $opened) { item in
            if let event = Self.current(item.id, in: alerts, now: now) {
                AlertDetailSheet(event: event, alerts: alerts, now: now, timeZone: timeZone)
                    .presentationDetents([.medium, .large])
            } else {
                Color.clear.onAppear { opened = nil }
            }
        }
        .onChange(of: active.map(\.id)) { _, ids in
            if let id = opened?.id, !ids.contains(id) { opened = nil }
        }
    }
}

/// One alert: the warning colour, the description as sent, its expiry.
struct AlertBanner: View {
    let event: EcccAlerts.Event
    /// ECCC's reporting area ("Checked: Terrace"), nil when the file does not name it.
    var area: String? = nil
    let now: Date
    let timeZone: TimeZone
    /// On a wide window the banner is only as wide as its text; on a phone it fills the row.
    @Environment(\.wideForecastDetail) private var wide

    var body: some View {
        HStack(alignment: .center, spacing: 12) {
            Image(systemName: "exclamationmark.triangle.fill")
                .symbolRenderingMode(.palette)
                .foregroundStyle(event.level.chip.color, event.level.chipInk.color)
                .font(.system(size: 19, weight: .semibold))
                .frame(width: 38, height: 38)
                .background(Circle().fill(event.level.chip.color))
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                Text(verbatim: event.description ?? "")
                    .font(.inter(15.5, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
                if let from = AlertText.usSource(event, now: now, timeZone: timeZone) {
                    Text(verbatim: from)
                        .font(.inter(13, .semibold, relativeTo: .footnote))
                        .fixedSize(horizontal: false, vertical: true)
                }
                if let ends = event.endsAt {
                    Text(verbatim: AlertText.until(ends, now: now, timeZone: timeZone))
                        .font(.inter(13, .semibold, relativeTo: .footnote))
                }
                if let area {
                    Text(verbatim: area)
                        .font(.inter(13, .semibold, relativeTo: .footnote))
                }
            }
            if !wide { Spacer(minLength: 0) }
            Image(systemName: "chevron.right")
                .font(.system(size: 14, weight: .bold))
                .accessibilityHidden(true)
        }
        .foregroundStyle(.white)
        .tint(.white)
        .padding(.horizontal, 16)
        .padding(.vertical, 13)
        .frame(maxWidth: wide ? nil : .infinity, minHeight: 56, alignment: .leading)
        .background {  // the whole card in the level's colour, as on the website
            RoundedRectangle(cornerRadius: 12, style: .continuous).fill(event.level.tint.color.opacity(AlertLevel.tintOpacity))
                .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(event.level.accent.color, lineWidth: 1.5))
        }
        .contentShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}

/// The last check of ECCC's alerts is old or missing: say so plainly and point to ECCC.
struct NotCheckedBanner: View {
    let alerts: EcccAlerts
    let now: Date
    let timeZone: TimeZone
    @Environment(\.wideForecastDetail) private var wide

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label {
                Text(verbatim: AlertText.notChecked(alerts, now: now, timeZone: timeZone))
                    .font(.inter(15, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
            } icon: {
                Image(systemName: "exclamationmark.circle.fill")
            }
            Text(verbatim: AlertText.mayBeInEffect(alerts))
                .font(.inter(13.5, .medium, relativeTo: .footnote))
                .fixedSize(horizontal: false, vertical: true)
            if let area = AlertText.area(alerts, now: now) {
                Text(verbatim: area)
                    .font(.inter(13, .semibold, relativeTo: .footnote))
            }
            if alerts.isUS {
                UsWarningsLink()
            } else if let link = EcccLink.page(alerts.pageURL) {
                Link(destination: link) {
                    Text("Open weather.gc.ca", comment: "Alerts not checked: opens Environment Canada's page for the place")
                        .font(.inter(13.5, .bold, relativeTo: .footnote))
                        .underline()
                        .frame(minHeight: 44, alignment: .leading)
                }
            }
        }
        .foregroundStyle(.white)
        .tint(.white)
        .padding(.horizontal, 16)
        .padding(.top, 13)
        .padding(.bottom, !alerts.isUS && EcccLink.page(alerts.pageURL) == nil ? 13 : 2)
        .frame(maxWidth: wide ? nil : .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(CedarSkyTheme.glass))
        .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).strokeBorder(Color.white.opacity(0.35)))
        .accessibilityElement(children: .contain)
    }
}

/// Opens the US National Weather Service's site.
struct UsWarningsLink: View {
    var body: some View {
        Link(destination: UsWarnings.site) {
            Text("Open weather.gov", comment: "US warnings: opens the US National Weather Service's site")
                .font(.inter(13.5, .bold, relativeTo: .footnote))
                .underline()
                .frame(minHeight: 44, alignment: .leading)
        }
    }
}

/// The app has no warnings for this place: one quiet line, with the reason behind the i button.
struct WarningsNotCovered: View {
    var body: some View {
        HStack(spacing: 6) {
            Text(verbatim: AlertText.notCovered)
                .font(.inter(13.5, .semibold, relativeTo: .footnote))
                .fixedSize(horizontal: false, vertical: true)
            CardInfoButton(info: CardInfo(
                title: String(localized: "Warnings", comment: "Title of the popover about a place without warnings"),
                accessibilityLabel: String(localized: "About warnings here", comment: "VoiceOver: the i button next to 'Warnings are not covered here yet'"),
                lines: AlertText.notCoveredInfo
            ))
        }
        .foregroundStyle(.white)
    }
}

/// The details: everything ECCC's city page gives for the alert, as sent, and its link.
struct AlertDetailSheet: View {
    @Environment(\.forecastSky) private var sky
    let event: EcccAlerts.Event
    let alerts: EcccAlerts
    let now: Date
    let timeZone: TimeZone
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    HStack(alignment: .top, spacing: 10) {
                        RoundedRectangle(cornerRadius: 3).fill(event.level.fill.color).frame(width: 6)
                            .accessibilityHidden(true)
                        Text(verbatim: event.description ?? "")
                            .font(.inter(20, .extraBold, relativeTo: .title3))
                            .fixedSize(horizontal: false, vertical: true)
                            .textSelection(.enabled)
                    }
                    .fixedSize(horizontal: false, vertical: true)
                    VStack(alignment: .leading, spacing: 8) {
                        if let us = event.us {
                            if let office = us.office {
                                row(String(localized: "Issued by", comment: "US warning details: the issuing office"), office)
                            }
                        } else if let type = event.type?.trimmingCharacters(in: .whitespacesAndNewlines), !type.isEmpty {
                            row(String(localized: "Type", comment: "Alert details: ECCC's alert type, as sent (warning, watch, advisory, statement)"), type)
                        }
                        if let issued = event.issuedAt {
                            row(String(localized: "Issued", comment: "Alert details: when ECCC issued the alert"),
                                AlertText.issued(issued, now: now, timeZone: timeZone))
                        }
                        if let us = event.us {
                            if let ends = us.endsAt {
                                row(String(localized: "Ends", comment: "US warning details: when the weather ends"),
                                    AlertText.issued(ends, now: now, timeZone: timeZone))
                            }
                            if let severity = us.severity {
                                row(String(localized: "Severity", comment: "US warning details: the service's own word, as sent"), severity)
                            }
                        } else if let expires = event.expiresAt {
                            row(String(localized: "Expires", comment: "Alert details: when ECCC's alert expires"),
                                AlertText.issued(expires, now: now, timeZone: timeZone))
                        }
                    }
                    if let us = event.us {
                        if let area = event.area { row(String(localized: "Area"), area) }
                        ForEach([us.headline, event.text, us.instruction].compactMap { $0 }, id: \.self) { words in
                            Text(verbatim: words)
                                .font(.inter(15, .regular, relativeTo: .body))
                                .fixedSize(horizontal: false, vertical: true)
                                .textSelection(.enabled)
                        }
                        UsWarningsLink()
                    } else if let text = event.text, !text.isEmpty {
                        if let impact = event.impact { row(String(localized: "Impact"), impact) }
                        if let confidence = event.confidence { row(String(localized: "Confidence"), confidence) }
                        if let area = event.area { row(String(localized: "Area"), area) }
                        Text(verbatim: text)
                            .font(.inter(15, .regular, relativeTo: .body))
                            .fixedSize(horizontal: false, vertical: true)
                            .textSelection(.enabled)
                    } else {
                        Text(verbatim: AlertText.fullText)
                            .font(.inter(14, .regular, relativeTo: .callout))
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    if !alerts.isUS, let link = EcccLink.page(event.url) ?? EcccLink.page(alerts.pageURL) {
                        Link(destination: link) {
                            Label {
                                Text("Read the full alert on weather.gc.ca", comment: "Alert details: opens ECCC's page for the alert")
                            } icon: {
                                Image(systemName: "arrow.up.right.square")
                            }
                            .font(.inter(event.text == nil ? 15 : 13, event.text == nil ? .bold : .medium, relativeTo: .body))
                            .frame(minHeight: 44, alignment: .leading)
                        }
                    }
                    Divider()
                    VStack(alignment: .leading, spacing: 6) {
                        Text(verbatim: AlertText.independence(alerts))
                        Text(verbatim: alerts.credit)
                        Text(verbatim: [AlertText.checked(alerts, now: now, timeZone: timeZone),
                                        AlertText.area(alerts, now: now, plain: true),
                                        alerts.isCheckGood(now: now) ? nil : AlertText.mayBeInEffect(alerts)]
                            .compactMap { $0 }.joined(separator: " · "))
                    }
                    .font(.inter(12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(CedarSkyTheme.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                }
                .padding(20)
            }
            .background { SheetSky(style: sky) }
            .navigationTitle(Text("Alert", comment: "Alert details: sheet title"))
            #if os(iOS)
            .navigationBarTitleDisplayMode(.inline)
            #endif
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button { dismiss() } label: { Text("Done", comment: "Closes a sheet") }
                }
            }
        }
    }

    private func row(_ label: String, _ value: String) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(verbatim: label).foregroundStyle(CedarSkyTheme.secondary).frame(minWidth: 72, alignment: .leading)
            Text(verbatim: value).fixedSize(horizontal: false, vertical: true)
        }
        .font(.inter(15, .medium, relativeTo: .body))
        .accessibilityElement(children: .combine)
    }
}

#if DEBUG
/// SAMPLE for previews and the `-sampleAlerts` debug run only: a real Kitimat file published 30 Nov 2026 from the
/// `data` branch with a SAMPLE `alerts` block. Every description starts "SAMPLE"; they are not Environment Canada
/// alerts for Kitimat. File: `PreviewContent/preview-sample-alerts-kitimat-2026-11-30.json`.
enum AlertsPreview {
    /// `incomplete`: the same SAMPLE file with the second event's expiry not a time, so the check is incomplete
    /// (`preview-sample-alerts-incomplete-kitimat-2026-11-30.json`, debug run `-sampleAlertsIncomplete`).
    static func model(incomplete: Bool = false) -> ForecastScreenModel {
        ForecastScreenModel.previewFile(incomplete ? "preview-sample-alerts-incomplete-kitimat-2026-11-30"
                                                   : "preview-sample-alerts-kitimat-2026-11-30")
    }
    /// Real data: Lakelse Lake's file from the to-do #56 proof (new backend code, `data` branch of 1 Dec 2026, clock
    /// 15:05 UTC). Lakelse Lake reads Terrace's city page; nothing was in effect. Debug run `-lakelseAlerts`.
    static func lakelseLake() -> ForecastScreenModel {
        ForecastScreenModel.previewFile("preview-lakelse-lake-2026-12-01T1505Z")
    }
    /// 1 Dec 2026 15:10 UTC, five minutes after the Lakelse Lake file's check.
    static let lakelseClock = ISO8601DateFormatter().date(from: "2026-12-01T15:10:00Z")!
    /// 30 Nov 2026 18:20 UTC, 11:20 AM in Kitimat, 24 minutes after the sample's last check.
    static let clock = ISO8601DateFormatter().date(from: "2026-11-30T18:20:00Z")!
    /// Three hours later: the last check is old.
    static let staleClock = ISO8601DateFormatter().date(from: "2026-11-30T21:20:00Z")!
}

#Preview("SAMPLE alerts: Weather tab") {
    WeatherScreen(model: AlertsPreview.model())
        .environment(\.nowOverride, AlertsPreview.clock)
}

#Preview("SAMPLE alerts: check is old") {
    WeatherScreen(model: AlertsPreview.model())
        .environment(\.nowOverride, AlertsPreview.staleClock)
}

#Preview("SAMPLE alerts: check incomplete") {
    WeatherScreen(model: AlertsPreview.model(incomplete: true))
        .environment(\.nowOverride, AlertsPreview.clock)
}

#Preview("Lakelse Lake: good check, no alerts line") {
    WeatherScreen(model: AlertsPreview.lakelseLake())
        .environment(\.nowOverride, AlertsPreview.lakelseClock)
}

#Preview("SAMPLE alert details") {
    let alerts = AlertsPreview.model().forecast!.alerts!
    AlertDetailSheet(event: alerts.events[0], alerts: alerts, now: AlertsPreview.clock,
                     timeZone: TimeZone(identifier: "America/Vancouver")!)
}

#Preview("SAMPLE alerts, largest text") {
    let alerts = AlertsPreview.model().forecast!.alerts!
    ScrollView {
        AlertsSection(alerts: alerts, now: AlertsPreview.clock, timeZone: TimeZone(identifier: "America/Vancouver")!)
            .padding(16)
    }
    .background { SkyView(style: SkyStyle(time: .day, weather: .cloudy)) }
    .dynamicTypeSize(.accessibility2)
}
#endif
