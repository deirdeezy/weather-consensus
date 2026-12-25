import AppKit
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// The columns of Hour by hour and the 14 days scroll sideways, so they must not trap the page's own scrolling.
@MainActor
final class MacOutlookTests: XCTestCase {
    func testTheWheelOverTheColumnsStillScrollsThePage() async throws {
        let forecast = try ForecastDecoder.decode(AgreementFixture.data())
        let page = ScrollView {
            VStack(spacing: 0) {
                HourlyCard(forecast: forecast, now: forecast.issuedAt)
                Color.clear.frame(height: 2000)
            }
        }
        .frame(width: 500, height: 500)
        let host = NSHostingView(rootView: page)
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 500, height: 500), styleMask: .borderless, backing: .buffered, defer: false)
        window.contentView = host
        window.orderFront(nil)
        defer { window.orderOut(nil) }
        try await Task.sleep(for: .milliseconds(500))
        let scrolls = scrollViews(host)
        let outer = try XCTUnwrap(scrolls.first { ($0.documentView?.frame.height ?? 0) > 1500 })
        let strip = try XCTUnwrap(scrolls.first { ($0.documentView?.frame.width ?? 0) > 1500 }, "24 columns are wider than the window")

        func wheel(_ dy: Int32, _ dx: Int32, at point: NSPoint) async throws {
            let target = try XCTUnwrap(host.hitTest(XCTUnwrap(host.superview).convert(point, from: nil)))
            for _ in 0..<5 {
                let event = try XCTUnwrap(CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 2, wheel1: dy, wheel2: dx, wheel3: 0))
                target.scrollWheel(with: try XCTUnwrap(NSEvent(cgEvent: event)))
            }
            try await Task.sleep(for: .milliseconds(400))
        }
        func position() -> CGFloat { outer.contentView.bounds.origin.y }

        // macOS scrolls nothing behind a locked screen, so first see that the empty part of the page moves at all.
        let start = position()
        try await wheel(-40, 0, at: NSPoint(x: 250, y: 20))
        try XCTSkipUnless(abs(position() - start) > 50, "This Mac is not scrolling windows now (is the screen locked?)")
        try await wheel(40, 0, at: NSPoint(x: 250, y: 20))

        let columns = strip.convert(NSPoint(x: strip.bounds.midX, y: strip.bounds.midY), to: nil)
        let top = position()
        try await wheel(-40, 0, at: columns)
        XCTAssertGreaterThan(abs(position() - top), 50, "The page did not move")
        let left = strip.contentView.bounds.origin.x
        try await wheel(0, -40, at: strip.convert(NSPoint(x: strip.bounds.midX, y: strip.bounds.midY), to: nil))
        XCTAssertGreaterThan(abs(strip.contentView.bounds.origin.x - left), 50, "The columns did not move")
    }

    private func scrollViews(_ view: NSView) -> [NSScrollView] {
        ((view as? NSScrollView).map { [$0] } ?? []) + view.subviews.flatMap(scrollViews)
    }
}
