#if os(iOS)
import SwiftUI
import Testing
@testable import WeatherConsensus

/// The mind and the moon must really move on screen, inside a scrolling page and out of one.
@Suite("The thinking mind and the moon move")
struct ThinkingMindMotionTests {
    @MainActor @Test(arguments: [false, true]) func moves(scrolling: Bool) async throws {
        let waves = (0..<9).map { i in
            ThinkingMind.Wave(points: [CGPoint(x: 8, y: 8 * i), CGPoint(x: 60, y: 8 * i), CGPoint(x: 90, y: 40),
                                       CGPoint(x: 130, y: 40)], color: RGB(0xFF5A5F), weight: 1.0 / 9)
        }
        try await expectMotion(scrolling: scrolling,
                               ThinkingMind(waves: waves, center: CGPoint(x: 160, y: 40), radius: 26).frame(width: 190, height: 80))
    }

    @MainActor @Test(arguments: [false, true]) func moonTurns(scrolling: Bool) async throws {
        try await expectMotion(scrolling: scrolling, TurningMoon(elongation: 180).frame(width: 72, height: 72))
    }

    @MainActor private func expectMotion(scrolling: Bool, _ mind: some View) async throws {
        try #require(!UIAccessibility.isReduceMotionEnabled && !ProcessInfo.processInfo.isLowPowerModeEnabled)
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        defer { window.isHidden = true }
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
