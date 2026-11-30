import SwiftUI

/// Environment Canada's alerts at the top of the Weather tab, above the Now card (owner decision, 30 Nov 2026).
/// - Each event in effect: a banner in ECCC's own colour level (yellow, orange, red) with ECCC's description exactly
///   as sent. Tap opens the details: the description, type, issue and expiry times, ECCC's link and the credit.
/// - The last check is old or missing: a plain warning that alerts were not checked since then, with ECCC's page, so
///   the screen never implies "no alerts" (safety rule).
/// - Checked recently and nothing in effect: one quiet line saying so, with the check time.
/// Not ours and not official: credited to ECCC, no ECCC names, logos or crests, no "official" wording.
struct AlertsSection: View {
    let alerts: EcccAlerts
    let now: Date
    let timeZone: TimeZone
    @State private var opened: EcccAlerts.Event?

    var body: some View {
        let active = alerts.active(now: now)
        let stale = alerts.isStale(now: now)
        VStack(spacing: 10) {
            ForEach(active) { event in
                Button { opened = event } label: { AlertBanner(event: event, now: now, timeZone: timeZone) }
                    .buttonStyle(.plain)
                    .accessibilityLabel(Text(verbatim: AlertText.spoken(event, now: now, timeZone: timeZone)))
                    .accessibilityHint(Text("Opens the alert details", comment: "VoiceOver hint on an alert banner"))
            }
            if stale {
                NotCheckedBanner(alerts: alerts, now: now, timeZone: timeZone)
            } else if active.isEmpty {
                NoAlertsLine(text: AlertText.none(alerts, now: now, timeZone: timeZone))
            }
        }
        .sheet(item: $opened) { event in
            AlertDetailSheet(event: event, alerts: alerts, now: now, timeZone: timeZone)
                .presentationDetents([.medium, .large])
        }
    }
}

/// One alert: ECCC's colour level as the fill, the description as sent, its expiry.
struct AlertBanner: View {
    let event: EcccAlerts.Event
    let now: Date
    let timeZone: TimeZone

    var body: some View {
        let level = event.level
        HStack(alignment: .center, spacing: 12) {
            Image(systemName: "exclamationmark.triangle.fill")
                .font(.system(size: 20, weight: .semibold))
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                Text(verbatim: event.description ?? "")
                    .font(.inter(15.5, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
                if let expires = event.expiresAt {
                    Text(verbatim: AlertText.until(expires, now: now, timeZone: timeZone))
                        .font(.inter(13, .semibold, relativeTo: .footnote))
                }
            }
            Spacer(minLength: 0)
            Image(systemName: "chevron.right")
                .font(.system(size: 14, weight: .bold))
                .accessibilityHidden(true)
        }
        .foregroundStyle(level.text.color)
        .padding(.horizontal, 16)
        .padding(.vertical, 13)
        .frame(maxWidth: .infinity, minHeight: 56, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(level.fill.color))
        .shadow(color: Color(Palette.ink).opacity(0.22), radius: 10, y: 8)
        .contentShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
    }
}

/// The last check of ECCC's alerts is old or missing: say so plainly and point to ECCC.
struct NotCheckedBanner: View {
    let alerts: EcccAlerts
    let now: Date
    let timeZone: TimeZone

    var body: some View {
        let level = AlertLevel.other
        VStack(alignment: .leading, spacing: 6) {
            Label {
                Text(verbatim: AlertText.notChecked(alerts, now: now, timeZone: timeZone))
                    .font(.inter(15, .extraBold, relativeTo: .headline))
                    .fixedSize(horizontal: false, vertical: true)
            } icon: {
                Image(systemName: "exclamationmark.circle.fill")
            }
            Text(verbatim: AlertText.mayBeInEffect)
                .font(.inter(13.5, .medium, relativeTo: .footnote))
                .fixedSize(horizontal: false, vertical: true)
            if let link = alerts.pageURL.flatMap(URL.init(string:)) {
                Link(destination: link) {
                    Text("Open weather.gc.ca", comment: "Alerts not checked: opens Environment Canada's page for the place")
                        .font(.inter(13.5, .bold, relativeTo: .footnote))
                        .underline()
                        .frame(minHeight: 44, alignment: .leading)
                }
            }
        }
        .foregroundStyle(level.text.color)
        .padding(.horizontal, 16)
        .padding(.top, 13)
        .padding(.bottom, alerts.pageURL == nil ? 13 : 2)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 22, style: .continuous).fill(level.fill.color))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).strokeBorder(Color.white.opacity(0.35)))
        .accessibilityElement(children: .contain)
    }
}

/// Nothing in effect at the last (recent) check.
struct NoAlertsLine: View {
    let text: String

    var body: some View {
        Label {
            Text(verbatim: text).fixedSize(horizontal: false, vertical: true)
        } icon: {
            Image(systemName: "checkmark.shield")
        }
        .font(.inter(13, .semibold, relativeTo: .footnote))
        .foregroundStyle(.white)
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
        .background(Capsule().fill(Color(Palette.cardInner).opacity(0.82)))
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// The details: everything ECCC's city page gives for the alert, as sent, and its link.
struct AlertDetailSheet: View {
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
                        if let type = event.type {
                            row(String(localized: "Type", comment: "Alert details: ECCC's alert type, as sent (warning, watch, advisory, statement)"), type)
                        }
                        if let issued = event.issuedAt {
                            row(String(localized: "Issued", comment: "Alert details: when ECCC issued the alert"),
                                AlertText.issued(issued, now: now, timeZone: timeZone))
                        }
                        if let expires = event.expiresAt {
                            row(String(localized: "Expires", comment: "Alert details: when ECCC's alert expires"),
                                AlertText.issued(expires, now: now, timeZone: timeZone))
                        }
                    }
                    Text(verbatim: AlertText.fullText)
                        .font(.inter(14, .regular, relativeTo: .callout))
                        .fixedSize(horizontal: false, vertical: true)
                    if let link = event.url.flatMap(URL.init(string:)) ?? alerts.pageURL.flatMap(URL.init(string:)) {
                        Link(destination: link) {
                            Label {
                                Text("Read the full alert on weather.gc.ca", comment: "Alert details: opens ECCC's page for the alert")
                            } icon: {
                                Image(systemName: "arrow.up.right.square")
                            }
                            .font(.inter(15, .bold, relativeTo: .body))
                            .frame(minHeight: 44, alignment: .leading)
                        }
                    }
                    Divider()
                    VStack(alignment: .leading, spacing: 6) {
                        Text(verbatim: AlertText.independence)
                        Text(verbatim: alerts.credit)
                        Text(verbatim: AlertText.checked(alerts, now: now, timeZone: timeZone)
                             + (alerts.isStale(now: now) ? " · " + AlertText.mayBeInEffect : ""))
                    }
                    .font(.inter(12.5, .regular, relativeTo: .caption))
                    .foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                }
                .padding(20)
            }
            .navigationTitle(Text("Alert", comment: "Alert details: sheet title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button { dismiss() } label: { Text("Done", comment: "Closes a sheet") }
                }
            }
        }
    }

    private func row(_ label: String, _ value: String) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(verbatim: label).foregroundStyle(.secondary).frame(minWidth: 72, alignment: .leading)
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
    static func model() -> ForecastScreenModel {
        ForecastScreenModel.previewFile("preview-sample-alerts-kitimat-2026-11-30")
    }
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
