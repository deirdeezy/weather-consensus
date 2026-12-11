import Foundation
import Testing
@testable import WeatherConsensus

@Suite("Questions and answers")
struct FAQTests {
    @Test func seventeenQuestionsInFiveGroups() {
        #expect(FAQText.groups.count == 5)
        #expect(FAQText.allItems.count == 17)
        #expect(FAQText.groups.map(\.items.count) == [7, 3, 3, 1, 3])
        #expect(Set(FAQText.groups.map(\.id)).count == 5)
        #expect(Set(FAQText.allItems.map(\.id)).count == 17)
        #expect(FAQText.groups.map(\.title) == [
            "The forecast",
            "Warnings",
            "Places, widgets and units",
            "Marine",
            "Privacy and data",
        ])
    }

    @Test func emptySearchShowsAll() {
        #expect(FAQText.filtered(query: "") == FAQText.groups)
        #expect(FAQText.filtered(query: "   \n\t ") == FAQText.groups)
    }

    @Test func searchMatchesQuestionAndAnswerCaseInsensitively() {
        let certainty = FAQText.filtered(query: "CERTAINTY").flatMap(\.items)
        #expect(certainty.contains { $0.id == "certainty" })
        #expect(certainty.contains { $0.id == "empty-ring" })

        let answerOnly = FAQText.filtered(query: "weather.gc.ca").flatMap(\.items)
        #expect(answerOnly.map(\.id) == ["warning-reliability"])

        let mixedCase = FAQText.filtered(query: "OpEn-MeTeO").flatMap(\.items)
        #expect(Set(mixedCase.map(\.id)) == ["location-sent", "data-source"])

        let normal = FAQText.filtered(query: "1991 TO 2020").flatMap(\.items)
        #expect(normal.map(\.id) == ["normal"])

        let marine = FAQText.filtered(query: "navigate").flatMap(\.items)
        #expect(marine.map(\.id) == ["marine-navigate"])

        #expect(FAQText.filtered(query: "no-matching-term-xyz").isEmpty)
    }

    @Test func noEmDashDoubleHyphenOrBreakableUnitsInAnyFAQString() {
        var strings: [String] = [
            FAQText.title,
            FAQText.searchPrompt,
            FAQText.noMatches,
            FAQText.expandedState,
            FAQText.collapsedState,
            FAQText.actionTitle(.credits),
            FAQText.actionTitle(.privacy),
            FAQText.actionTitle(.consensus),
        ]
        for group in FAQText.groups {
            strings.append(group.title)
            for item in group.items {
                strings.append(item.question)
                strings.append(item.answer)
            }
        }
        for text in strings {
            #expect(!text.contains("\u{2014}"), "Em dash in FAQ string: \(text)")
            #expect(!text.contains("--"), "Double hyphen in FAQ string: \(text)")
            #expect(UnitSpacingTests.offenders(in: text).isEmpty, "Breakable unit spacing in FAQ string: \(text)")
        }
    }

    @Test func certaintyAnswerKeepsBandAndHundredPercentWording() throws {
        let item = try #require(FAQText.allItems.first { $0.id == "certainty" })
        #expect(item.question == "What is Certainty?")
        #expect(item.answer.contains("2\u{00A0}°C (3.6\u{00A0}°F)"))
        #expect(item.answer.contains("High is 75% and up, Medium 50 to 74%, Low under 50%."))
        #expect(item.answer.contains("It never shows 100%, because no forecast is a sure thing."))
    }

    @Test func answersNamingScreensLinkToTheirDestinations() throws {
        let accuracy = try #require(FAQText.allItems.first { $0.id == "accuracy" })
        #expect(accuracy.action == .consensus)
        let tracking = try #require(FAQText.allItems.first { $0.id == "tracking" })
        #expect(tracking.action == .privacy)
        let location = try #require(FAQText.allItems.first { $0.id == "location-sent" })
        #expect(location.action == .privacy)
        let sources = try #require(FAQText.allItems.first { $0.id == "data-source" })
        #expect(sources.action == .credits)
    }

    @Test func aboutHowItWorksCountsModels() {
        #expect(AboutText.gatherSubtitle(modelCount: 9) == "9 forecasts")
        #expect(AboutText.gatherSubtitle(modelCount: 1) == "1 forecast")
        #expect(AboutText.gatherSubtitle(modelCount: nil) == "Many forecasts")
        #expect(AboutText.gatherSubtitle(modelCount: 0) == "Many forecasts")
    }
}
