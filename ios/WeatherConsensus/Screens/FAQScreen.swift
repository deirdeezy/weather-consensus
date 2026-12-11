import Foundation
import SwiftUI

/// Questions and answers, pushed from Settings or About.
/// Grouped navy cards on the living sky, one expandable row open at a time, searchable across questions and answers.
struct FAQScreen: View {
    let model: ForecastScreenModel
    var openConsensus: () -> Void = {}

    @State private var query = ""
    @State private var expandedID: String?

    init(model: ForecastScreenModel, expandedID: String? = nil, openConsensus: @escaping () -> Void = {}) {
        self.model = model
        self.openConsensus = openConsensus
        _expandedID = State(initialValue: expandedID)
    }

    var body: some View {
        let filtered = FAQText.filtered(query: query)
        let split = filtered.count == 1 ? 1 : filtered.count / 2
        SkyPage(model: model) {
            if filtered.isEmpty {
                Card(padding: EdgeInsets(top: 18, leading: 16, bottom: 18, trailing: 16)) {
                    Text(verbatim: FAQText.noMatches)
                        .font(.inter(15, .regular, relativeTo: .body))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .fixedSize(horizontal: false, vertical: true)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
            } else {
                ForEach(filtered.prefix(split)) { topic in
                    topicCard(topic)
                }
            }
        } right: {
            ForEach(filtered.dropFirst(split)) { topic in
                topicCard(topic)
            }
        }
        .navigationTitle(Text("Questions and answers"))
        .modifier(NavyBar())
        .searchable(text: $query, prompt: Text("Search questions and answers"))
    }

    private func topicCard(_ topic: FAQText.Topic) -> some View {
        SectionCard(title: topic.title) {
            ForEach(Array(topic.items.enumerated()), id: \.element.id) { index, item in
                if index > 0 { RowDivider() }
                DisclosureGroup(isExpanded: binding(for: item.id)) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(verbatim: item.answer)
                            .font(.inter(15, .regular, relativeTo: .body))
                            .lineSpacing(15 * 0.3)
                            .foregroundStyle(Color(Palette.textSecondary))
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        if let action = item.action {
                            actionLink(action)
                        }
                    }
                    .padding(.bottom, 12)
                } label: {
                    Text(verbatim: item.question)
                }
                .disclosureGroupStyle(FAQDisclosureStyle())
            }
        }
    }

    private func binding(for id: String) -> Binding<Bool> {
        Binding(
            get: { expandedID == id },
            set: { open in expandedID = open ? id : (expandedID == id ? nil : expandedID) }
        )
    }

    @ViewBuilder
    private func actionLink(_ action: FAQText.Action) -> some View {
        switch action {
        case .credits:
            NavigationLink(value: SettingsPage.credits) {
                FAQLinkLabel(title: FAQText.actionTitle(action))
            }
            .buttonStyle(.plain)
        case .privacy:
            NavigationLink(value: SettingsPage.privacy) {
                FAQLinkLabel(title: FAQText.actionTitle(action))
            }
            .buttonStyle(.plain)
        case .consensus:
            Button { openConsensus() } label: {
                FAQLinkLabel(title: FAQText.actionTitle(action))
            }
            .buttonStyle(.plain)
            .accessibilityHint(Text("Opens the Consensus tab"))
        }
    }
}

/// Expandable FAQ row styled like the app's settings rows: Inter 16 semibold question, rotating chevron,
/// VoiceOver button with expanded/collapsed value, and full answer read outside the button.
private struct FAQDisclosureStyle: DisclosureGroupStyle {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func makeBody(configuration: Configuration) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Button {
                if reduceMotion {
                    configuration.isExpanded.toggle()
                } else {
                    withAnimation(.snappy(duration: 0.2)) {
                        configuration.isExpanded.toggle()
                    }
                }
            } label: {
                HStack(spacing: 12) {
                    configuration.label
                        .font(.inter(16, .semibold, relativeTo: .body))
                        .foregroundStyle(.white)
                        .multilineTextAlignment(.leading)
                        .fixedSize(horizontal: false, vertical: true)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Image(systemName: "chevron.right")
                        .font(.system(size: 14, weight: .bold))
                        .foregroundStyle(Color(Palette.textSecondary))
                        .rotationEffect(.degrees(configuration.isExpanded ? 90 : 0))
                        .accessibilityHidden(true)
                }
                .padding(.vertical, 12)
                .frame(minHeight: 48)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityValue(Text(verbatim: configuration.isExpanded ? FAQText.expandedState : FAQText.collapsedState))

            if configuration.isExpanded {
                configuration.content
            }
        }
    }
}

/// CardLink-style in-app navigation label used inside FAQ answers that name another screen.
private struct FAQLinkLabel: View {
    let title: String

    var body: some View {
        HStack(spacing: 6) {
            Text(verbatim: title)
                .font(.inter(15, .bold, relativeTo: .body))
                .multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
            Image(systemName: "chevron.right")
                .font(.system(size: 12, weight: .bold))
                .accessibilityHidden(true)
        }
        .foregroundStyle(Color(Palette.link))
        .frame(minHeight: 44, alignment: .leading)
        .contentShape(Rectangle())
    }
}

/// Every question, answer, topic heading and accessibility label for the Questions and answers screen.
nonisolated enum FAQText {
    nonisolated enum Action: Hashable, Sendable {
        case credits
        case privacy
        case consensus
    }

    nonisolated struct Item: Identifiable, Equatable, Sendable {
        let id: String
        let question: String
        let answer: String
        var action: Action? = nil
    }

    nonisolated struct Topic: Identifiable, Equatable, Sendable {
        let id: String
        let title: String
        let items: [Item]
    }

    static let title = String(localized: "Questions and answers",
                              comment: "Questions and answers screen title and entry row")
    static let searchPrompt = String(localized: "Search questions and answers",
                                     comment: "Search field prompt on the Questions and answers screen")
    static let noMatches = String(localized: "No matching questions",
                                  comment: "Shown on Questions and answers when a search matches nothing")
    static let expandedState = String(localized: "Expanded",
                                      comment: "VoiceOver state for an expanded question row")
    static let collapsedState = String(localized: "Collapsed",
                                       comment: "VoiceOver state for a collapsed question row")

    static func actionTitle(_ action: Action) -> String {
        switch action {
        case .credits:
            String(localized: "Data and credits", comment: "FAQ answer link to Data and credits")
        case .privacy:
            String(localized: "Privacy policy", comment: "FAQ answer link to Privacy policy")
        case .consensus:
            String(localized: "How Consensus works", comment: "FAQ answer link to the Consensus tab")
        }
    }

    static let groups: [Topic] = [
        Topic(
            id: "forecast",
            title: String(localized: "The forecast", comment: "FAQ topic heading"),
            items: [
                Item(
                    id: "different",
                    question: String(localized: "How is this different from other weather apps?",
                                     comment: "FAQ question 1"),
                    answer: String(localized: "Most apps show one forecast model or a private blend. Weather Consensus blends several public forecast models, checks each against what really happened at a local weather station, and gives the ones doing best lately the biggest say.",
                                   comment: "FAQ answer 1")
                ),
                Item(
                    id: "certainty",
                    question: String(localized: "What is Certainty?",
                                     comment: "FAQ question 2"),
                    answer: String(localized: "The chance that the day's high lands within 2\u{00A0}°C (3.6\u{00A0}°F) of our number, shown as a ring and 10 dots. High is 75% and up, Medium 50 to 74%, Low under 50%. It never shows 100%, because no forecast is a sure thing.",
                                   comment: "FAQ answer 2")
                ),
                Item(
                    id: "empty-ring",
                    question: String(localized: "Why is the Certainty ring empty at some places?",
                                     comment: "FAQ question 3"),
                    answer: String(localized: "Certainty needs a record of how our forecast did against a local station. Places without one, including searched towns and your current location, show a plain average of the models with no Certainty.",
                                   comment: "FAQ answer 3")
                ),
                Item(
                    id: "weights",
                    question: String(localized: "How do you decide which forecasts count more?",
                                     comment: "FAQ question 4"),
                    answer: String(localized: "Each source's usual error over the last 30 days is taken out first (its habit). Then each source is weighted by how close it came over the last 60 days. No source drops below 2% or goes above 35%, so one model never takes over.",
                                   comment: "FAQ answer 4")
                ),
                Item(
                    id: "normal",
                    question: String(localized: "Why does the forecast lean toward normal after a week?",
                                     comment: "FAQ question 5"),
                    answer: String(localized: "From day 8, the 1991 to 2020 normal for the date joins as one more source. Models lose skill further out, and the normal keeps the far days sensible.",
                                   comment: "FAQ answer 5")
                ),
                Item(
                    id: "accuracy",
                    question: String(localized: "How accurate is it?",
                                     comment: "FAQ question 6"),
                    answer: String(localized: "See \"Tested on real Kitimat weather\" on the Consensus tab. Every number there comes from our published test against station records, not from a guess.",
                                   comment: "FAQ answer 6"),
                    action: .consensus
                ),
                Item(
                    id: "beta",
                    question: String(localized: "What does Beta mean?",
                                     comment: "FAQ question 7"),
                    answer: String(localized: "Parts marked Beta are new and not yet scored against station records, so we make no accuracy claim for them.",
                                   comment: "FAQ answer 7")
                ),
            ]
        ),
        Topic(
            id: "warnings",
            title: String(localized: "Warnings", comment: "FAQ topic heading"),
            items: [
                Item(
                    id: "warning-source",
                    question: String(localized: "Where do warnings come from?",
                                     comment: "FAQ question 8"),
                    answer: String(localized: "Environment and Climate Change Canada (ECCC). We show them as issued, with ECCC's link.",
                                   comment: "FAQ answer 8")
                ),
                Item(
                    id: "warning-reliability",
                    question: String(localized: "Can I rely on warning notifications?",
                                     comment: "FAQ question 9"),
                    answer: String(localized: "Notifications can arrive late or not at all. No notification does not mean no warning. ECCC is the official source: check weather.gc.ca before you go out.",
                                   comment: "FAQ answer 9")
                ),
                Item(
                    id: "warning-setup",
                    question: String(localized: "How do I get warning notifications?",
                                     comment: "FAQ question 10"),
                    answer: String(localized: "In Settings, under Notifications, turn on the places you want. You need to be signed in to iCloud. You can choose the warning colours and whether to hear when a warning ends.",
                                   comment: "FAQ answer 10")
                ),
            ]
        ),
        Topic(
            id: "places-widgets-units",
            title: String(localized: "Places, widgets and units", comment: "FAQ topic heading"),
            items: [
                Item(
                    id: "add-place",
                    question: String(localized: "How do I add a place?",
                                     comment: "FAQ question 11"),
                    answer: String(localized: "Open the Places tab and search for a town, or use your current location. Turn on Place search and location in Settings first if it is off.",
                                   comment: "FAQ answer 11")
                ),
                Item(
                    id: "widget-behind",
                    question: String(localized: "Why is my widget behind?",
                                     comment: "FAQ question 12"),
                    answer: String(localized: "iOS decides how often widgets refresh. Opening the app updates them. A widget shows Stale when its data is old.",
                                   comment: "FAQ answer 12")
                ),
                Item(
                    id: "change-units",
                    question: String(localized: "How do I change units?",
                                     comment: "FAQ question 13"),
                    answer: String(localized: "Settings, under Units: °C or °F, mm or in, km/h or mph, kPa or inHg.",
                                   comment: "FAQ answer 13")
                ),
            ]
        ),
        Topic(
            id: "marine",
            title: String(localized: "Marine", comment: "FAQ topic heading"),
            items: [
                Item(
                    id: "marine-navigate",
                    question: String(localized: "Can I use Marine to navigate?",
                                     comment: "FAQ question 14"),
                    answer: String(localized: "No. Marine is for trip planning only. Use official charts, forecasts and warnings on the water.",
                                   comment: "FAQ answer 14")
                ),
            ]
        ),
        Topic(
            id: "privacy-data",
            title: String(localized: "Privacy and data", comment: "FAQ topic heading"),
            items: [
                Item(
                    id: "tracking",
                    question: String(localized: "Do you track me?",
                                     comment: "FAQ question 15"),
                    answer: String(localized: "No ads, no tracking, no account. Your places are saved on this device.",
                                   comment: "FAQ answer 15"),
                    action: .privacy
                ),
                Item(
                    id: "location-sent",
                    question: String(localized: "Is my location sent anywhere?",
                                     comment: "FAQ question 16"),
                    answer: String(localized: "Only if you use current location or search. The app then asks Open-Meteo for the forecast at a point rounded to about 1 km (0.6 mi), and town search goes to Apple Maps. Nothing is sent to us.",
                                   comment: "FAQ answer 16"),
                    action: .privacy
                ),
                Item(
                    id: "data-source",
                    question: String(localized: "Where does the data come from?",
                                     comment: "FAQ question 17"),
                    answer: String(localized: "Forecast models from national weather agencies, delivered by Open-Meteo.com. Station readings, warnings and normals from Environment and Climate Change Canada, and nearby station data from the Government of British Columbia. See Data and credits for every source and licence.",
                                   comment: "FAQ answer 17"),
                    action: .credits
                ),
            ]
        ),
    ]

    static var allItems: [Item] {
        groups.flatMap(\.items)
    }

    static func filtered(query: String) -> [Topic] {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return groups }
        return groups.compactMap { topic in
            let matches = topic.items.filter {
                $0.question.localizedCaseInsensitiveContains(trimmed)
                    || $0.answer.localizedCaseInsensitiveContains(trimmed)
            }
            return matches.isEmpty ? nil : Topic(id: topic.id, title: topic.title, items: matches)
        }
    }
}

#if DEBUG && os(iOS)
#Preview("Questions and answers") {
    NavigationStack {
        FAQScreen(model: .previewFixture(), expandedID: FAQText.groups.first?.items.first?.id)
    }
    .environment(\.nowOverride, PreviewClock.afternoon)
}

#Preview("Questions and answers, largest text") {
    NavigationStack {
        FAQScreen(model: .previewFixture(), expandedID: FAQText.groups.first?.items.first?.id)
    }
    .environment(\.nowOverride, PreviewClock.afternoon)
    .dynamicTypeSize(.accessibility5)
}

#Preview("Questions and answers, iPhone Duo unfolded", traits: .fixedLayout(width: 951, height: 669)) {
    NavigationStack {
        FAQScreen(model: .previewFixture(), expandedID: FAQText.groups.first?.items.first?.id)
    }
    .environment(\.nowOverride, PreviewClock.afternoon)
    .environment(\.horizontalSizeClass, .regular)
}
#endif
