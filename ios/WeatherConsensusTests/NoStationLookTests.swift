import Foundation
import SwiftUI
import Testing
@testable import WeatherConsensus

/// To-do #70 (owner, 3 Dec 2026): places with no approved station use the same layout as station places, with an
/// empty ring that says "No station" where Certainty would be, and a soft red info button that explains why.
/// Never a Certainty number, a tier or a weight bar where no station backs it (to-do #58, audit of #61).
@MainActor
struct NoStationLookTests {
    private func noStation(_ id: String = "terrace") throws -> PlaceForecast {
        var object = try Fixture.jsonObject()
        var place = object["place"] as! [String: Any]
        place["id"] = id
        place["name"] = id == "terrace" ? "Terrace" : id
        place["lat"] = 54.52167
        place["lon"] = -128.6075
        place["consensus_only"] = true
        place["truth_station"] = NSNull()
        object["place"] = place
        return try ForecastDecoder.decode(Fixture.encode(object))
    }

    // MARK: The nearest station place comes from the config

    /// `stationPlaces` must list exactly the places in `config/places.json` that have a truth station.
    @Test func stationPlacesMatchTheConfig() throws {
        let url = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appending(path: "config/places.json")
        let config = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let places = try #require(config["places"] as? [[String: Any]])
        let withStation = places.filter { !($0["truth"] is NSNull) && $0["truth"] != nil }
        #expect(withStation.map { $0["id"] as? String } == PlaceForecast.Place.stationPlaces.map(\.id))
        for (entry, known) in zip(withStation, PlaceForecast.Place.stationPlaces) {
            #expect(entry["name"] as? String == known.name)
            #expect(entry["lat"] as? Double == known.lat)
            #expect(entry["lon"] as? Double == known.lon)
        }
        // And no station place is on the decoder's no-station list.
        #expect(PlaceForecast.Place.stationPlaces.allSatisfy { !PlaceForecast.Place.noStationIDs.contains($0.id) })
    }

    @Test func nearestStationPlaceIsKitimatNearbyAndNoneFarAway() throws {
        let terrace = try noStation().place
        let nearest = try #require(terrace.nearestStationPlace())
        #expect(nearest.name == "Kitimat")
        #expect((50...55).contains(nearest.km)) // Terrace to Kitimat is about 52 km (32 mi) by great circle.
        // A station place names none; nor does a point far from every station place.
        #expect(try Fixture.forecast().place.nearestStationPlace() == nil)
        let far = PlaceForecast.Place(id: "point", name: "Current location", lat: 43.65, lon: -79.38, elevationM: nil,
                                      timezone: "America/Toronto", truthStation: nil, consensusOnly: true)
        #expect(far.nearestStationPlace() == nil)
        #expect(NoStationText.nearest(nearest.name) == "The nearest place with a station is Kitimat.")
    }

    // MARK: Same layout, no invented numbers

    @Test func weatherTabHasNoExtraStatusCardAtANoStationPlace() throws {
        let f = try noStation()
        #expect(!StatusCard.isNeeded(forecast: f, now: f.issuedAt, problemNote: nil))
        #expect(StatusCard.isNeeded(forecast: f, now: f.issuedAt, problemNote: "Offline."))
    }

    @Test func emptyRingSaysNoStationAndNeverANumber() throws {
        let f = try noStation()
        #expect(f.days.allSatisfy { $0.certainty == nil && $0.certaintyTier == nil })
        #expect(CertaintyText.noStationRing == "No\nstation")
        for day in f.days {
            let spoken = CertaintyText.ringLabel(day, noStation: true)
            #expect(spoken == "No weather station here, so no Certainty")
            let row = DayRowText.label(day, units: .metric, noStation: true)
            #expect(row.hasSuffix("No weather station here, so no Certainty."))
            #expect(!row.contains("Certainty not available"))
            #expect(!row.contains("percent"))
        }
        // A station place still reads its Certainty.
        let kitimat = try Fixture.forecast().days[0]
        #expect(CertaintyText.ringLabel(kitimat, noStation: false) == "Certainty 91 percent, High tier")
        #expect(ConsensusText.diagramLabel(f.days[0], noStation: true).hasSuffix("No weather station here, so no Certainty."))
        #expect(PlacesText.cardLabel(f, units: .metric).hasSuffix("No weather station here, so no Certainty."))
    }

    @Test func consensusStepsSayWhatIsDifferentWithoutWeightsOrScores() throws {
        let f = try noStation()
        let facts = ConsensusFacts(f)
        #expect(facts.noStation)
        #expect(!ConsensusFacts(try Fixture.forecast()).noStation)
        let hero = ConsensusText.heroBody(placeName: "Terrace", consensusOnly: true)
        #expect(hero.contains("every model counts the same"))
        #expect(!hero.contains("borrowed"))
        #expect(!hero.contains("how sure we are"))
        #expect(ConsensusText.homeworkText(f.place) ==
                "Terrace has no weather station of its own, so the models' forecasts can't be checked against local readings here.")
        #expect(ConsensusText.habitsText(placeName: "Terrace", noStation: true).hasPrefix("Habit fixes need a local station's readings"))
        #expect(ConsensusText.habitsText(placeName: "Kitimat", noStation: false) == ConsensusText.habitsText(placeName: "Kitimat"))
        #expect(ConsensusText.noStationWeightText.contains("every model counts the same"))
        #expect(ConsensusText.noStationSureText(.fahrenheit).contains("3.6\u{00A0}°F"))
        #expect(NoStationText.modelsHead(8) == "HOW 8 MODELS WERE BLENDED")
        #expect(NoStationText.modelsHead(1) == "HOW 1 MODEL WAS BLENDED")
        // None of the no-station words carry a percentage.
        for text in [hero, ConsensusText.noStationWeightText, ConsensusText.noStationSureText(), NoStationText.body(8),
                     NoStationText.certaintyWhy, NoStationText.plainAverage, CertaintyText.noStationHead, CertaintyText.noStationNote] {
            #expect(!text.contains("%"), "\(text)")
        }
    }

    @Test func placesCardSaysNoStationInsteadOfADash() throws {
        let f = try noStation()
        #expect(PlacesText.checkPill(f.place) == "Consensus only")
        #expect(CertaintyText.noStationHead == "Certainty not measured")
    }

    // MARK: The info button

    /// Soft rose red with a navy "i": far from the deep red of an ECCC warning, and the "i" keeps 4.5:1.
    @Test func infoRedIsSoftAndNotTheWarningRed() {
        let info = Palette.noStationInfo
        let warning = AlertLevel.red.fill
        #expect(info != warning)
        #expect(info.luminance > warning.luminance * 2)
        #expect(Palette.ink.contrast(with: info) >= 4.5)
        // The glyph stands out from the card it sits beside (graphics need 3:1).
        #expect(info.contrast(with: Palette.card) >= 3)
    }

    @Test func infoTextIsInTheStringCatalog() throws {
        let url = URL(filePath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appending(path: "WeatherConsensus/Localizable.xcstrings")
        let catalog = try #require(try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as? [String: Any])
        let keys = Set(try #require(catalog["strings"] as? [String: Any]).keys)
        for key in ["No local weather station", "Explains what is different at a place with no weather station",
                    "There's no weather station here, so the forecast blends %@ as a plain average, without local scoring. Certainty can't be measured without a station, so each day shows an empty ring instead of a number.",
                    "The nearest place with a station is %@.", "No\nstation", "No weather station here, so no Certainty",
                    "Certainty not measured", "No weather station here to check against", "plain average",
                    "How %lld models were blended", "Nearest place with a station", "No station here"] {
            #expect(keys.contains(key), "\(key)")
        }
        // The old wording that said weights were borrowed is gone (the backend uses a plain average).
        #expect(!keys.contains { $0.contains("borrowed") })
    }
}
