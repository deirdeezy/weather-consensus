#if os(iOS)
import SwiftUI
import XCTest
@testable import WeatherConsensus

/// Words on every sky painting (owner, 23 Dec 2026): the worst 12 pt patch behind titles, and anywhere on a sheet.
final class SkyContrastTests: XCTestCase {
    private static let skies = SkyWeather.allCases.flatMap { w in [SkyStyle(time: .day, weather: w), SkyStyle(time: .night, weather: w)] }

    @MainActor func testTitlesReadOnEverySky() throws {
        for sky in Self.skies {
            for height in [500.0, 780] { // the page's sky, and Weather's taller one
                let view = BlueSky(style: sky).frame(width: 402, height: height)
                let worst = try patches(view, CGRect(x: 16, y: 82, width: 200, height: 230)).map { contrast(1, $0) }.min()!
                XCTAssertGreaterThanOrEqual(worst, 4.5, "\(sky.painting(wide: false) ?? "") at \(height)")
            }
        }
    }

    @MainActor func testGreyWordsReadAnywhereOnASheet() throws {
        for sky in Self.skies {
            let worst = try patches(SheetSky(style: sky).frame(width: 402, height: 700), CGRect(x: 0, y: 0, width: 402, height: 700))
                .map { contrast($0 * 0.28 + 0.72, $0) }.min()! // white at 72% over the patch, close enough in light
            XCTAssertGreaterThanOrEqual(worst, 4.5, sky.painting(wide: false) ?? "")
        }
    }

    @MainActor func testLinksReadOnGlassOverWhiteCloud() {
        let glass = CedarSkyTheme.navy.over(RGB(0xFFFFFF), alpha: 0.76)
        XCTAssertGreaterThanOrEqual(CedarSkyTheme.link.contrast(with: glass), 4.5)
    }

    private func contrast(_ a: Double, _ b: Double) -> Double { (max(a, b) + 0.05) / (min(a, b) + 0.05) }

    /// Mean relative luminance of each 12 pt patch in `area`.
    @MainActor private func patches(_ view: some View, _ area: CGRect) throws -> [Double] {
        let renderer = ImageRenderer(content: view)
        renderer.scale = 1
        let image = try XCTUnwrap(renderer.cgImage), w = image.width, h = image.height
        var bytes = [UInt8](repeating: 0, count: w * h * 4)
        let context = try XCTUnwrap(CGContext(data: &bytes, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                                              space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue))
        context.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
        let linear = (0...255).map { v -> Double in let c = Double(v) / 255; return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4) }
        return stride(from: Int(area.minY), to: Int(area.maxY) - 11, by: 12).flatMap { y in
            stride(from: Int(area.minX), to: Int(area.maxX) - 11, by: 12).map { x in
                var sum = 0.0
                for j in y..<(y + 12) { for i in x..<(x + 12) {
                    let o = (j * w + i) * 4
                    sum += 0.2126 * linear[Int(bytes[o])] + 0.7152 * linear[Int(bytes[o + 1])] + 0.0722 * linear[Int(bytes[o + 2])]
                } }
                return sum / 144
            }
        }
    }
}

/// The live globe finds its place in the real tab bar, and moves.
final class LiveTabGlobeTests: XCTestCase {
    @MainActor func testGlobeCoversTheConsensusTab() async throws {
        let scene = try XCTUnwrap(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        defer { window.isHidden = true }
        window.rootViewController = UIHostingController(rootView: ContentView(model: ForecastSample(night: false, rain: false, wide: false).model()))
        window.isHidden = false
        try await Task.sleep(for: .seconds(2))
        let pictures = LiveTabGlobe.Finder.pictures(in: window)
        XCTAssertFalse(pictures.isEmpty, "The tab bar is drawn another way now: only the still globe shows")
        for picture in pictures { XCTAssertEqual(picture.subviews.filter { $0 is MindView }.count, 1) }
        for i in 0..<3 {
            let image = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in window.drawHierarchy(in: window.bounds, afterScreenUpdates: false) }
            let attachment = XCTAttachment(image: image)
            attachment.name = "tab-\(i).png"
            attachment.lifetime = .keepAlways
            add(attachment)
            try await Task.sleep(for: .milliseconds(900))
        }
    }
}
#endif
