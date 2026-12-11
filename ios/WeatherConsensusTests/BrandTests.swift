import Foundation
import Testing
@testable import WeatherConsensus

@Suite("Brand pieces")
struct BrandTests {
    @Test func brandLoaderUsesStillCirclesUnderReduceMotion() {
        #expect(!BrandLoader.animates(reduceMotion: true))
        #expect(BrandLoader.animates(reduceMotion: false))

        // Under Reduce Motion, offsetScale stays fixed at 1.0 at every phase.
        for phase in [0.0, 0.2, 0.4, 0.8, 1.2, 1.6] {
            #expect(BrandLoader.offsetScale(phase: phase, reduceMotion: true) == 1.0)
        }

        // Without Reduce Motion, circles drift smoothly between min and max over the 1.6 s cycle.
        #expect(BrandLoader.cycleDuration == 1.6)
        let start = BrandLoader.offsetScale(phase: 0.0, reduceMotion: false)
        let half = BrandLoader.offsetScale(phase: BrandLoader.cycleDuration / 2, reduceMotion: false)
        let full = BrandLoader.offsetScale(phase: BrandLoader.cycleDuration, reduceMotion: false)
        #expect(abs(start - BrandLoader.minOffsetScale) < 1e-12)
        #expect(abs(half - BrandLoader.maxOffsetScale) < 1e-12)
        #expect(abs(full - BrandLoader.minOffsetScale) < 1e-12)
        #expect(half > start)
    }

    @Test func brandLoaderAccessibilityLabelUsesCaptionOrFallback() {
        #expect(BrandLoader.accessibilityLabel(caption: "Loading marine data") == "Loading marine data")
        #expect(BrandLoader.accessibilityLabel(caption: nil) == "Loading")
        #expect(BrandLoader.accessibilityLabel(caption: "   ") == "Loading")
    }

    @Test func brandEmptyStateCombinesTitleAndMessageAsOneElementPlusButton() {
        #expect(BrandEmptyState.accessibilityLabel(title: "No forecast yet", message: "Pull down to try again.")
                == "No forecast yet. Pull down to try again.")
        #expect(BrandEmptyState.accessibilityLabel(title: "Radar is offline.", message: "Try again later.")
                == "Radar is offline. Try again later.")
        #expect(BrandEmptyState.accessibilityLabel(title: "", message: "No buoy reading in the latest marine file.")
                == "No buoy reading in the latest marine file.")
        #expect(BrandEmptyState.accessibilityLabel(title: "No matching questions", message: "")
                == "No matching questions")

        // One element for combined title + message, plus the button when present.
        #expect(BrandEmptyState.voiceOverElementCount(hasAction: false) == 1)
        #expect(BrandEmptyState.voiceOverElementCount(hasAction: true) == 2)
    }

    @Test func brandCirclesUseExactBrandColours() {
        #expect(BrandCircles.yellow == RGB(0xFFC531))
        #expect(BrandCircles.coral == RGB(0xFF6B6B))
        #expect(BrandCircles.cyan == RGB(0x3FC8F0))
    }

    @Test func brandAndConsensusStrengthStringsAreInStringCatalog() throws {
        let url = URL(filePath: #filePath)
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .appending(path: "WeatherConsensus/Localizable.xcstrings")
        let catalog = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let strings = try #require(catalog["strings"] as? [String: Any])
        let keys = Set(strings.keys)

        for required in [
            "Consensus strength",
            "Shows how closely the sources agree",
            "Consensus strength shows how closely the forecast sources match each other. It is not a measure of accuracy.",
            "Consensus strength %lld percent, %@",
            "Sources agree closely.",
            "Sources agree in part, so some change is possible.",
            "Sources disagree, so expect changes.",
            "%lld of %lld sources within %@ of our number. %@",
            "Each hour is tuned from the same forecast models as the days, with no habit fix and no Certainty.",
            "Loading",
            "Loading forecast",
            "Opens About",
            "About Hour by hour",
            "About location and Follow me",
            "How to read the wind bars",
            "Radar coverage",
            "About radar coverage",
        ] {
            #expect(keys.contains(required), "Missing catalog string: \(required)")
        }

        for removed in [
            "Model agreement",
            "Model agreement %lld percent, %@",
            "Shows which models agree",
            "Agreement shows how closely the models match each other. It is not a measure of accuracy.",
            "Models agree closely.",
            "Models agree in part, so some change is possible.",
            "Models disagree, so expect changes.",
            "New. Each hour blends the same sources as the days.",
        ] {
            #expect(!keys.contains(removed), "Old catalog string still present: \(removed)")
        }
    }
}
