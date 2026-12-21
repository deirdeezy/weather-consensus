import SwiftUI

/// A neutral outline keeps model agreement separate from the daily Certainty colours.
struct AgreementBadge: View {
    let percent: Int

    @ScaledMetric(relativeTo: .caption2) private var size: CGFloat = 34

    var body: some View {
        Text(verbatim: "\(percent)")
            .font(.inter(12, .extraBold, relativeTo: .caption2))
            .foregroundStyle(ForecastInk())
            .monospacedDigit()
            .frame(width: size, height: size)
            .overlay(Circle().strokeBorder(ForecastInk().opacity(0.28), lineWidth: 2))
    }
}

/// The badge as a button (tap on iPhone, click on Mac) with its popup. A comfortable hit area, same look.
struct AgreementButton: View {
    let detail: Agreement.Detail
    @State private var shows = false
    @Environment(\.unitChoice) private var units

    var body: some View {
        Button { shows = true } label: {
            AgreementBadge(percent: detail.percent)
                .padding(.vertical, 9)
                .contentShape(Rectangle())
                .padding(.vertical, -9)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(verbatim: Agreement.spoken(detail.percent)))
        .accessibilityHint(Text("Shows how closely the sources agree", comment: "VoiceOver hint on the Consensus strength badge"))
        .popover(isPresented: $shows) { AgreementPopup(detail: detail, units: units) }
    }
}

/// The small popup: title, the hour or part, one plain line, each source, and the footnote.
struct AgreementPopup: View {
    let detail: Agreement.Detail
    let units: UnitChoice

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Consensus strength", comment: "Title of the popup that opens from the Consensus strength badge")
                    .font(.inter(17, .extraBold, relativeTo: .headline))
                    .accessibilityAddTraits(.isHeader)
                Text(verbatim: detail.title)
                    .font(.inter(13, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Color(Palette.textSecondary))
            }
            HStack(alignment: .top, spacing: 10) {
                AgreementBadge(percent: detail.percent).accessibilityHidden(true)
                Text(verbatim: Agreement.line(detail, unit: units.temperature))
                    .font(.inter(15, .regular, relativeTo: .body))
                    .foregroundStyle(Color(Palette.textBody))
                    .fixedSize(horizontal: false, vertical: true)
            }
            if !detail.models.isEmpty { list }
            Text("Consensus strength shows how closely the forecast sources match each other. It is not a measure of accuracy.",
                 comment: "Consensus strength popup footnote: not an accuracy, not Certainty")
                .font(.inter(12, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
        }
        .foregroundStyle(.white)
        .padding(16)
        .frame(idealWidth: 340, maxWidth: 380, alignment: .leading)
        .environment(\.cedarTheme, nil)
        .presentationBackground(Color(Palette.card))
        .presentationCompactAdaptation(.popover)
    }

    private var list: some View {
        Grid(alignment: .leading, horizontalSpacing: 10, verticalSpacing: 4) {
            GridRow {
                Color.clear.frame(width: 10, height: 1)
                Text("Source", comment: "Consensus strength popup: column heading")
                    .gridColumnAlignment(.leading)
                Text("Temp", comment: "Consensus strength popup: temperature column heading")
                    .gridColumnAlignment(.trailing)
                Text("Rain", comment: "Consensus strength popup: precipitation column heading")
                    .gridColumnAlignment(.trailing)
                Color.clear.frame(width: 14, height: 1)
            }
            .font(.inter(11, .semibold, relativeTo: .caption2))
            .foregroundStyle(Color(Palette.textSecondary))
            GridRow {
                Circle().strokeBorder(Color.white, lineWidth: 1.5).frame(width: 10, height: 10)
                Text("Our number", comment: "Consensus strength popup: our forecast value the sources are compared with")
                    .font(.inter(13, .extraBold, relativeTo: .footnote))
                Text(verbatim: ValueText.temperature(detail.published, in: units.temperature))
                Text(verbatim: ValueText.precipitation(detail.publishedPrecipMM, in: units.rain))
                Color.clear.frame(width: 14, height: 1)
            }
            .font(.inter(13, .extraBold, relativeTo: .footnote))
            ForEach(detail.models) { model in
                GridRow {
                    Circle().fill(Color(Palette.source(model.id))).frame(width: 10, height: 10)
                        .accessibilityHidden(true)
                    Text(verbatim: model.label)
                        .lineLimit(1)
                        .minimumScaleFactor(0.8)
                    Text(verbatim: ValueText.temperature(model.temp, in: units.temperature))
                    Text(verbatim: ValueText.precipitation(model.precipMM, in: units.rain))
                    mark(model)
                }
                .font(.inter(13, .regular, relativeTo: .footnote))
                .accessibilityElement(children: .combine)
                .accessibilityLabel(Text(verbatim: spoken(model)))
            }
        }
        .monospacedDigit()
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Color(Palette.cardInner)))
    }

    /// A check for a source within 2 degrees of our number; nothing for the others (the count above says the rest).
    @ViewBuilder private func mark(_ model: Agreement.Model) -> some View {
        if model.within == true {
            Image(systemName: "checkmark").font(.system(size: 11, weight: .bold))
                .foregroundStyle(Color(Palette.textBody))
                .frame(width: 14)
                .accessibilityHidden(true)
        } else {
            Color.clear.frame(width: 14, height: 1)
        }
    }

    private func spoken(_ model: Agreement.Model) -> String {
        let temp = ValueText.temperature(model.temp, in: units.temperature)
        let rain = ValueText.precipitation(model.precipMM, in: units.rain)
        let near = model.within == true
            ? String(localized: "Within \(Agreement.threshold(units.temperature)) of our number.", comment: "VoiceOver, Consensus strength popup row: this source agrees")
            : ""
        return String(localized: "\(model.label): \(temp), rain \(rain). \(near)", comment: "VoiceOver, Consensus strength popup row: source, temperature, rain, whether within the distance")
    }
}

#if DEBUG
#Preview("Consensus strength badges", traits: .sizeThatFitsLayout) {
    HStack(spacing: 10) {
        AgreementBadge(percent: 99)
        AgreementBadge(percent: 78)
        AgreementBadge(percent: 60)
        AgreementBadge(percent: 40)
    }
    .padding(16)
    .background(Color(Palette.card))
}

#Preview("Consensus strength popup, SAMPLE values") {
    let models = [
        Agreement.Model(id: "ecmwf_ifs", label: "ECMWF IFS", temp: 5.2, precipMM: 0.4, within: true),
        Agreement.Model(id: "gfs_seamless", label: "NOAA GFS", temp: 7.8, precipMM: 1.1, within: false),
        Agreement.Model(id: "icon_seamless", label: "DWD ICON", temp: 4.9, precipMM: 0.0, within: true),
    ]
    AgreementPopup(detail: Agreement.Detail(title: "SAMPLE · Afternoon", percent: 67, published: 5.3, publishedPrecipMM: 0.5, models: models),
                   units: .metric)
        .background(Color(Palette.card))
}
#endif
