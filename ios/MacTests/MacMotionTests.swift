import AppKit
import SwiftUI
import Testing
@testable import WeatherConsensus

/// The dots, the globe and the moon must move on the Mac too (owner, 23 Dec 2026). The pictures are read from the
/// layers, so this also works while the Mac's screen is locked.
@Suite("The thinking mind and the moon move on the Mac", .serialized)
@MainActor struct MacMotionTests {
    private func show(_ view: some View) async throws -> (NSWindow, FrameClockView) {
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 300, height: 200), styleMask: .borderless, backing: .buffered, defer: false)
        window.isReleasedWhenClosed = false
        let host = NSHostingView(rootView: view)
        window.contentView = host
        window.orderFront(nil)
        try await Task.sleep(for: .milliseconds(500))
        func find(_ view: NSView) -> FrameClockView? { view as? FrameClockView ?? view.subviews.lazy.compactMap(find).first }
        return (window, try #require(find(host)))
    }

    private func layers(_ layer: CALayer) -> [CALayer] { [layer] + (layer.sublayers ?? []).flatMap(layers) }

    @Test func dotsAndGlobeMove() async throws {
        let waves = (0..<9).map { i in
            ThinkingMind.Wave(points: [CGPoint(x: 8, y: 8 * i), CGPoint(x: 60, y: 8 * i), CGPoint(x: 90, y: 40), CGPoint(x: 130, y: 40)],
                              color: RGB(0xFF5A5F), weight: 1.0 / 9)
        }
        let (window, view) = try await show(ThinkingMind(waves: waves, center: CGPoint(x: 160, y: 40), radius: 26).frame(width: 190, height: 80))
        defer { window.orderOut(nil) }
        try #require(!view.still)
        let moving = layers(try #require(view.layer)).filter { $0.animation(forKey: "position") != nil }
        #expect(moving.count > 80) // 18 dots, 30 points, 39 links and the sparks on them
        // Every loop ends where it starts, or jumps back to the start of its own line, and none is worked out by the app.
        for layer in moving {
            let move = try #require(layer.animation(forKey: "position") as? CAKeyframeAnimation)
            #expect(move.repeatCount == .infinity && !move.isRemovedOnCompletion)
            #expect(move.values?.count == move.keyTimes?.count)
        }
        view.still = true
        #expect(layers(try #require(view.layer)).allSatisfy { $0.animation(forKey: "position") == nil })
    }

    @Test func sourcesCircleTheGlobe() async throws {
        let sources = [0.3, 0.2, 0.2, 0.1, 0.1, 0.1].map { OrbitScene.Source(color: RGB(0x3DD68C), weight: $0) }
        let scene = OrbitScene(sources: sources, share: 89, word: "Certainty", counts: true, zoom: 1)
        let started = ContinuousClock.now
        scene.build(in: CALayer(), moving: true)
        #expect(ContinuousClock.now - started < .milliseconds(250)) // built once, so the page opens without a stall
        let (window, view) = try await show(FrameClock(make: { LayerSceneView<OrbitScene>() }) { $0.scene = scene }
            .frame(width: OrbitScene.size.width, height: 190))
        defer { window.orderOut(nil) }
        try #require(!view.still)
        func turning() throws -> Int { layers(try #require(view.layer)).filter { $0.animation(forKey: "transform.rotation.z") != nil }.count }
        #expect(try turning() >= sources.count + 3) // each source's dot, the ring's two layers and the tag's rim
        #expect(layers(try #require(view.layer)).contains { $0.animation(forKey: "zPosition") != nil }) // links pass the number
        view.still = true
        #expect(try turning() == 0)
    }

    @Test func moonTurns() async throws {
        let (window, view) = try await show(TurningMoon(elongation: 180).frame(width: 72, height: 72))
        defer { window.orderOut(nil) }
        func picture() throws -> CFData {
            view.redraw()
            let image = try #require(view.layer?.contents as! CGImage?)
            return try #require(image.dataProvider?.data)
        }
        let first = try picture()
        try await Task.sleep(for: .milliseconds(400))
        #expect(try picture() != first)
    }
}
