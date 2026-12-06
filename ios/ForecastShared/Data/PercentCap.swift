import Foundation

/// Maximum published and shown percentage for Certainty and model Agreement
/// (owner decision 6 Dec 2026, to-do #100): no forecast is certain.
/// Precipitation chance and cloud cover are not capped here.
nonisolated enum PercentCap {
    static let max = 99

    static func cap(_ value: Int) -> Int {
        Swift.min(value, max)
    }

    static func cap(_ value: Int?) -> Int? {
        value.map { Swift.min($0, max) }
    }
}
