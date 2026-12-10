import Foundation
import Testing
@testable import WeatherConsensus

/// To-do #63: links and downloads taken from outside the app are checked once, in code shared by the app and the
/// widget extension. Place-file links open only on Environment Canada's site; downloads must end on the app's
/// GitHub Pages folder (no redirects); widget URLs and saved widget settings are validated before use.
struct LinkSafetyTests {
    // MARK: Place-file links (AlertViews, FogViews)

    @Test(arguments: [
        "https://weather.gc.ca/warnings/report_e.html?bcrm30",
        "https://weather.gc.ca/en/location/index.html?coords=54.054,-128.634",
        "https://www.weather.gc.ca/warnings/report_f.html?bcrm30",
        "HTTPS://WEATHER.GC.CA/warnings/report_e.html",
    ])
    func environmentCanadaPagesOpen(_ text: String) throws {
        let url = try #require(EcccLink.page(text))
        #expect(url.scheme?.lowercased() == "https")
        #expect(url.host()?.lowercased().hasSuffix("weather.gc.ca") == true)
    }

    @Test(arguments: [
        "http://weather.gc.ca/warnings/report_e.html",
        "https://evil.example/weather.gc.ca",
        "https://weather.gc.ca.evil.example/",
        "https://notweather.gc.ca/",
        "https://weather.gc.ca@evil.example/",
        "https://user:pass@weather.gc.ca/",
        "https://weather.gc.ca:8443/",
        "https://weather.gc.ca./",
        "https://.weather.gc.ca/",
        "https://a..weather.gc.ca/",
        "https://weather%2Egc%2Eca/",
        "javascript:alert(1)",
        "tel:5551234",
        "weatherconsensus://forecast/kitimat",
        "file:///etc/hosts",
        "//weather.gc.ca/",
        "weather.gc.ca/warnings",
        "",
    ])
    func everythingElseShowsNoLink(_ text: String) {
        #expect(EcccLink.page(text) == nil)
    }

    @Test func missingLinkShowsNoLink() {
        #expect(EcccLink.page(nil) == nil)
    }

    // MARK: Downloads (ForecastLoader.liveFetch: place files, places.json, backtests; app and widget)

    @Test func downloadFromThePagesFolderStillWorks() async throws {
        let fetch = ForecastLoader.liveFetch(protocolClasses: [PagesStub.self])
        let data = try await fetch(ForecastEndpoint.base.appending(path: "kitimat.json"))
        #expect(data == PagesStub.body)
    }

    @Test(arguments: ["moved-away.json", "moved-sideways.json", "redirect-away.json", "redirect-inside.json"])
    func anAnswerFromAnywhereElseIsRefused(_ name: String) async {
        let fetch = ForecastLoader.liveFetch(protocolClasses: [PagesStub.self])
        await #expect(throws: LoadProblem.self) {
            _ = try await fetch(ForecastEndpoint.base.appending(path: name))
        }
    }

    @Test(arguments: ["http://deirdeezy.github.io/weather-consensus/kitimat.json",
                      "https://evil.example/weather-consensus/kitimat.json",
                      "https://deirdeezy.github.io/other/kitimat.json",
                      "https://deirdeezy.github.io:444/weather-consensus/kitimat.json"])
    func requestsOutsideThePagesFolderAreNeverSent(_ text: String) async throws {
        let fetch = ForecastLoader.liveFetch(protocolClasses: [PagesStub.self])
        await #expect(throws: LoadProblem.self) {
            _ = try await fetch(try #require(URL(string: text)))
        }
    }

    // MARK: Widget URLs (weatherconsensus://) and widget settings

    @Test func widgetRoutesRoundTripAndAcceptLegacyAlertQuery() throws {
        let route = WidgetRoute(placeID: "kitimat")
        let url = try #require(route.url)
        #expect(url.absoluteString == "weatherconsensus://forecast/kitimat")
        #expect(WidgetRoute(url) == route)

        // Legacy widget URLs carrying `?alert=` still open the right place and omit `?alert=` when re-emitted.
        let legacy = try #require(URL(string: "weatherconsensus://forecast/mk-bay-marina?alert=SAMPLE%20-%20ORANGE%20WARNING%20-%20SNOWFALL-1796000000.0-https://weather.gc.ca/warnings/report_e.html?bcrm30"))
        let parsed = try #require(WidgetRoute(legacy))
        #expect(parsed == WidgetRoute(placeID: "mk-bay-marina"))
        #expect(parsed.url?.absoluteString == "weatherconsensus://forecast/mk-bay-marina")
    }

    @Test(arguments: [
        "weatherconsensus://forecast/a/b",
        "weatherconsensus://forecast/Kitimat",
        "weatherconsensus://forecast/",
        "weatherconsensus://other/kitimat",
        "weatherconsensus://user:pass@forecast/kitimat",
        "weatherconsensus://forecast:80/kitimat",
        "weatherconsensus://forecast/kitimat#x",
        "weatherconsensus://forecast/kitimat?alert=a&alert=b",
        "weatherconsensus://forecast/kitimat?next=https://evil.example",
        "weatherconsensus://forecast/kitimat?alert=",
        "weatherconsensus://forecast/kitimat?alert=a%0Ab",
        "weatherconsensus://forecast/\(String(repeating: "a", count: 65))",
        "weatherconsensus://forecast/kitimat?alert=\(String(repeating: "a", count: 1025))",
        "https://forecast/kitimat",
    ])
    func malformedWidgetURLsAreIgnored(_ text: String) throws {
        #expect(WidgetRoute(try #require(URL(string: text))) == nil)
    }

    @Test func savedWidgetSettingsWithBadPlacesFallBack() throws {
        let json = #"{"selected":{"id":"../../x","name":"X"},"places":[{"id":"kitimat","name":"Kitimat"},{"id":"a/b","name":"Bad"},{"id":"terrace","name":"Terrace"}],"temperature":"celsius","rain":"millimetres","livingSky":true}"#
        let prefs = WidgetPreferences.decode(Data(json.utf8))
        #expect(prefs.selected == .kitimat)
        #expect(prefs.places.map(\.id) == ["kitimat", "terrace"])
        // A map point (no id) stays a map point: the widget asks for a published place.
        let point = WidgetPreferences.decode(try JSONEncoder().encode(
            WidgetPreferences(selected: WidgetPlace(id: nil, name: "54.05, -128.63"))))
        #expect(point.selected.id == nil)
    }

    @Test func aConfiguredPlaceMustBeAValidPublishedID() {
        let prefs = WidgetPreferences(selected: WidgetPlace(id: "terrace", name: "Terrace"))
        #expect(prefs.place(configured: WidgetPlace(id: "kitimat", name: "Kitimat")).id == "kitimat")
        #expect(prefs.place(configured: nil).id == "terrace")
        #expect(prefs.place(configured: WidgetPlace(id: "../kitimat", name: "Kitimat")).id == "terrace")
        #expect(prefs.place(configured: WidgetPlace(id: nil, name: "Point")).id == "terrace")
    }
}

/// Stands in for GitHub Pages. `moved-*` answers as if the request had ended somewhere else; `redirect-*` sends a
/// real redirect, to another host or to another file in the same folder.
nonisolated final class PagesStub: URLProtocol {
    static let body = Data(#"{"stub":true}"#.utf8)

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}

    override func startLoading() {
        guard let url = request.url, let client else { return }
        let name = url.lastPathComponent
        func answer(_ from: URL, _ status: Int = 200) {
            let response = HTTPURLResponse(url: from, statusCode: status, httpVersion: "HTTP/1.1", headerFields: nil)!
            client.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client.urlProtocol(self, didLoad: Self.body)
            client.urlProtocolDidFinishLoading(self)
        }
        func redirect(_ target: URL) {
            let response = HTTPURLResponse(url: url, statusCode: 302, httpVersion: "HTTP/1.1",
                                           headerFields: ["Location": target.absoluteString])!
            client.urlProtocol(self, wasRedirectedTo: URLRequest(url: target), redirectResponse: response)
            client.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client.urlProtocolDidFinishLoading(self)
        }
        switch name {
        case "moved-away.json": answer(URL(string: "https://evil.example/weather-consensus/kitimat.json")!)
        case "moved-sideways.json": answer(URL(string: "https://deirdeezy.github.io/elsewhere/kitimat.json")!)
        case "redirect-away.json": redirect(URL(string: "https://evil.example/weather-consensus/kitimat.json")!)
        case "redirect-inside.json": redirect(ForecastEndpoint.base.appending(path: "kitimat.json"))
        default: answer(url)
        }
    }
}
