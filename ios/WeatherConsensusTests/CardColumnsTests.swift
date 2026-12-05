import CoreGraphics
import Testing
@testable import WeatherConsensus

/// The Weather tab's lower cards (Mac redesign, 4 Dec 2026): two columns side by side when wide, one under the other
/// when narrow. A column with nothing in it (a place whose file has no hours or next-day card yet) takes no width
/// and no spacing, so the other never sits off centre or under a gap.
struct CardColumnsTests {
    @Test func wideSplitsEvenly() {
        let plan = CardColumns.Plan(width: 816, leftHeight: 900, rightHeight: 950, wide: true, columnSpacing: 16, rowSpacing: 14)
        #expect(plan.left == CGRect(x: 0, y: 0, width: 400, height: 900))
        #expect(plan.right == CGRect(x: 416, y: 0, width: 400, height: 950))
        #expect(plan.size == CGSize(width: 816, height: 950))
    }

    @Test func wideWithAnEmptyLeftGivesTheRightTheWholeWidth() {
        let plan = CardColumns.Plan(width: 816, leftHeight: 0, rightHeight: 950, wide: true, columnSpacing: 16, rowSpacing: 14)
        #expect(plan.left == nil)
        #expect(plan.right == CGRect(x: 0, y: 0, width: 816, height: 950))
    }

    @Test func narrowStacksWithSpacingOnlyBetweenNonEmptyColumns() {
        let both = CardColumns.Plan(width: 370, leftHeight: 700, rightHeight: 950, wide: false, columnSpacing: 16, rowSpacing: 14)
        #expect(both.left == CGRect(x: 0, y: 0, width: 370, height: 700))
        #expect(both.right == CGRect(x: 0, y: 714, width: 370, height: 950))
        #expect(both.size == CGSize(width: 370, height: 1664))
        let rightOnly = CardColumns.Plan(width: 370, leftHeight: 0, rightHeight: 950, wide: false, columnSpacing: 16, rowSpacing: 14)
        #expect(rightOnly.left == nil)
        #expect(rightOnly.right == CGRect(x: 0, y: 0, width: 370, height: 950))
        #expect(rightOnly.size.height == 950)
    }
}

/// The 14 days in two halves on a wide window: the first week on the left, in order down each half.
struct ForecastHalvesTests {
    @Test func fourteenDaysSplitSevenAndSeven() {
        let halves = ForecastCard.halves(14)
        #expect(halves.first == 0..<7 && halves.second == 7..<14)
    }

    @Test func anOddCountPutsTheExtraDayOnTheLeft() {
        let halves = ForecastCard.halves(15)
        #expect(halves.first == 0..<8 && halves.second == 8..<15)
    }
}

/// Halves only on a window wide enough that each half is as wide as the phone's list (not a phone in landscape).
struct ForecastHalvesWidthTests {
    @Test func macWindowGetsHalves() {
        #expect(ForecastCard.showsHalves(wide: true, accessibilitySize: false, days: 14, width: 810))
    }

    @Test func phoneLandscapeKeepsOneList() {
        #expect(!ForecastCard.showsHalves(wide: true, accessibilitySize: false, days: 14, width: 690))
    }

    @Test func narrowLargeTextOrAWeekKeepOneList() {
        #expect(!ForecastCard.showsHalves(wide: false, accessibilitySize: false, days: 14, width: 900))
        #expect(!ForecastCard.showsHalves(wide: true, accessibilitySize: true, days: 14, width: 900))
        #expect(!ForecastCard.showsHalves(wide: true, accessibilitySize: false, days: 7, width: 900))
    }
}
