#if os(iOS)
import SwiftUI
import Testing
@testable import WeatherConsensus

/// The mind must really move on screen, inside a scrolling page and out of one, at a small cost.
@Suite("The thinking mind moves")
struct ThinkingMindMotionTests {
    @MainActor @Test(arguments: [false, true]) func moves(scrolling: Bool) async throws {
        try #require(!UIAccessibility.isReduceMotionEnabled && !ProcessInfo.processInfo.isLowPowerModeEnabled)
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        defer { window.isHidden = true }
        let waves = (0..<9).map { i in
            ThinkingMind.Wave(points: [CGPoint(x: 8, y: 8 * i), CGPoint(x: 60, y: 8 * i), CGPoint(x: 90, y: 40),
                                       CGPoint(x: 130, y: 40)], color: RGB(0xFF5A5F), weight: 1.0 / 9)
        }
        let mind = ThinkingMind(waves: waves, center: CGPoint(x: 160, y: 40), radius: 26).frame(width: 190, height: 80)
        window.rootViewController = UIHostingController(rootView: ZStack {
            if scrolling { ScrollView { mind.padding(.top, 200) } } else { mind }
        })
        window.isHidden = false
        func picture() -> Data? {
            UIGraphicsImageRenderer(bounds: window.bounds).image { _ in
                window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
            }.pngData()
        }
        try await Task.sleep(for: .seconds(1.5))
        let first = picture()
        try await Task.sleep(for: .milliseconds(400))
        #expect(first != picture())
    }
}
#endif
