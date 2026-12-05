import SwiftUI

// Model agreement on the Next 24 hours parts and the Hour by hour tiles (to-do #93, owner decision 5 Dec 2026).
// A small badge (a ring in the tier colour and the %) that opens a popup with the basic breakdown. It says how closely
// the models match each other, never how right they are: the word Certainty and any accuracy claim stay out of it.
// Text on the badge is white on navy (4.5:1); the tier colour is on the ring only, as on the Certainty badges.

/// The badge itself: ring and "78%", on the same navy as the Next 24 hours pills.
struct AgreementBadge: View {
    let percent: Int

    var body: some View {
        HStack(spacing: 3) {
            CertaintyRing(certainty: percent, tier: Agreement.tier(percent), lineWidth: 2.4)
                .frame(width: 12, height: 12)
            Text(verbatim: ValueText.percent(percent))
                .font(.inter(10.5, .extraBold, relativeTo: .caption2))
                .foregroundStyle(.white)
                .monospacedDigit()
                .lineLimit(1)
                .minimumScaleFactor(0.8)
        }
        .padding(.horizontal, 6)
        .padding(.vertical, 3)
        .background(Capsule().fill(DayPartLook.pill.color))
        .overlay(Capsule().strokeBorder(Color.white.opacity(0.22)))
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
        .accessibilityHint(Text("Shows which models agree", comment: "VoiceOver hint on the model agreement badge"))
        .popover(isPresented: $shows) { AgreementPopup(detail: detail, units: units) }
    }
}

/// The small popup: title, the hour or part, one plain line, each model, and the footnote.
struct AgreementPopup: View {
    let detail: Agreement.Detail
    let units: UnitChoice

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text("Model agreement", comment: "Title of the popup that opens from the agreement badge")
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
            Text("Agreement shows how closely the models match each other. It is not a measure of accuracy.",
                 comment: "Model agreement popup footnote: not an accuracy, not Certainty")
                .font(.inter(12, .regular, relativeTo: .caption))
                .foregroundStyle(Color(Palette.textSecondary))
                .fixedSize(horizontal: false, vertical: true)
        }
        .foregroundStyle(.white)
        .padding(16)
        .frame(idealWidth: 320, maxWidth: 360, alignment: .leading)
        .presentationBackground(Color(Palette.card))
        .presentationCompactAdaptation(.popover)
    }

    private var list: some View {
        Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 10, verticalSpacing: 6) {
            GridRow {
                Color.clear.frame(width: 10, height: 1)
                Text("Model", comment: "Model agreement popup: column heading")
                    .gridColumnAlignment(.leading)
                Text("Temp", comment: "Model agreement popup: temperature column heading")
                    .gridColumnAlignment(.trailing)
                Text("Rain", comment: "Model agreement popup: precipitation column heading")
                    .gridColumnAlignment(.trailing)
                Color.clear.frame(width: 14, height: 1)
            }
            .font(.inter(11, .semibold, relativeTo: .caption2))
            .foregroundStyle(Color(Palette.textSecondary))
            GridRow {
                Circle().strokeBorder(Color.white, lineWidth: 1.5).frame(width: 10, height: 10)
                Text("Our number", comment: "Model agreement popup: the published value the models are compared with")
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
                        .lineLimit(2)
                        .fixedSize(horizontal: false, vertical: true)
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

    /// A check for a model within 1 degree of our number; nothing for the others (the count above says the rest).
    @ViewBuilder private func mark(_ model: Agreement.Model) -> some View {
        if model.within == true {
            Image(systemName: "checkmark").font(.system(size: 11, weight: .bold))
                .foregroundStyle(Color(Palette.tierHigh))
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
            ? String(localized: "Within \(Agreement.threshold(units.temperature)) of our number.", comment: "VoiceOver, agreement popup row: this model agrees")
            : ""
        return String(localized: "\(model.label): \(temp), rain \(rain). \(near)", comment: "VoiceOver, agreement popup row: model, temperature, rain, whether within the distance")
    }
}

#if DEBUG
#Preview("Agreement popup, SAMPLE values") {
    let models = [
        Agreement.Model(id: "ecmwf_ifs", label: "ECMWF IFS", temp: 5.2, precipMM: 0.4, within: true),
        Agreement.Model(id: "gfs_seamless", label: "NOAA GFS", temp: 6.4, precipMM: 1.1, within: false),
        Agreement.Model(id: "icon_seamless", label: "DWD ICON", temp: 4.9, precipMM: 0.0, within: true),
    ]
    AgreementPopup(detail: Agreement.Detail(title: "SAMPLE · Afternoon", percent: 67, published: 5.3, publishedPrecipMM: 0.5, models: models),
                   units: .metric)
        .background(Color(Palette.card))
}
#endif
