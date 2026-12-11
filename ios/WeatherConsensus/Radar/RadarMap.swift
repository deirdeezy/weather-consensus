#if os(iOS)
import SwiftUI
import MapKit
import ImageIO

enum RadarMapState: Equatable { case loading, ready, failed }

/// Only the current pair of overlays can issue requests. MapKit can ask for adjacent
/// tiles as an optimization, so intersect its requests with the actual viewport.
private nonisolated final class RadarTileOverlay: MKTileOverlay {
    nonisolated let layer: RadarWMS.Layer
    nonisolated let frame: Date
    @MainActor weak var coordinator: RadarMap.Coordinator?

    @MainActor init(layer: RadarWMS.Layer, frame: Date, coordinator: RadarMap.Coordinator) {
        self.layer = layer
        self.frame = frame
        self.coordinator = coordinator
        super.init(urlTemplate: nil)
    }

    nonisolated override func url(forTilePath path: MKTileOverlayPath) -> URL {
        RadarWMS.tile(layer, x: path.x, y: path.y, z: path.z, frame: frame)
    }

    // MapKit may call this on a drawing thread. Each reply is transferred to one main-actor task.
    private nonisolated struct Reply: @unchecked Sendable {
        let finish: (Data?, (any Error)?) -> Void
    }

    nonisolated override func loadTile(at path: MKTileOverlayPath, result: @escaping (Data?, (any Error)?) -> Void) {
        let reply = Reply(finish: result)
        Task { @MainActor in
            guard let coordinator else { reply.finish(nil, URLError(.cancelled)); return }
            coordinator.load(self, path: path, result: reply.finish)
        }
    }
}

private final class RadarMapView: MKMapView {
    var sizeChanged: (() -> Void)?
    private var lastSize = CGSize.zero

    override func layoutSubviews() {
        super.layoutSubviews()
        guard bounds.size != lastSize else { return }
        lastSize = bounds.size
        sizeChanged?()
    }
}

struct RadarMap: UIViewRepresentable {
    let place: ForecastChoice
    let frame: Date
    let accessibilityTitle: String
    let stateChanged: (RadarMapState) -> Void

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> MKMapView {
        let map = RadarMapView()
        map.sizeChanged = { [weak coordinator = context.coordinator] in coordinator?.scheduleUpdate() }
        map.isPitchEnabled = false
        map.isRotateEnabled = false
        map.delegate = context.coordinator
        context.coordinator.map = map
        return map
    }

    func updateUIView(_ map: MKMapView, context: Context) {
        let coordinator = context.coordinator
        coordinator.stateChanged = stateChanged
        map.accessibilityLabel = accessibilityTitle
        coordinator.place = place
        coordinator.frame = frame
        coordinator.scheduleUpdate()
    }

    static func dismantleUIView(_ map: MKMapView, coordinator: Coordinator) {
        map.delegate = nil
        coordinator.clear()
        coordinator.map = nil
    }

    final class Coordinator: NSObject, MKMapViewDelegate {
        fileprivate weak var map: MKMapView?
        fileprivate var frame: Date?
        fileprivate var place: ForecastChoice?
        fileprivate var stateChanged: ((RadarMapState) -> Void)?
        private var overlays: [RadarTileOverlay] = []
        private var centeredPlace: ForecastChoice?
        private var deadline: Task<Void, Never>?
        private var viewport = MKMapRect.null
        private var moving = false
        private var tasks: [UUID: Task<Void, Never>] = [:]
        private var update: Task<Void, Never>?
        private var state: RadarMapState = .loading
        private var loaded: [RadarWMS.Layer: Set<Tile>] = [:]

        private struct Tile: Hashable {
            let x, y, z: Int
        }

        fileprivate func clear() {
            deadline?.cancel()
            update?.cancel()
            for task in tasks.values { task.cancel() }
            tasks.removeAll()
            map?.removeOverlays(overlays)
            overlays = []
            loaded = [:]
        }

        private func center(_ map: MKMapView, on place: ForecastChoice) {
            let coordinate = CLLocationCoordinate2D(latitude: place.latitude, longitude: place.longitude)
            let pin = MKPointAnnotation()
            pin.coordinate = coordinate
            pin.title = place.name
            map.removeAnnotations(map.annotations)
            map.addAnnotation(pin)
            let mapLatitude = min(85.05112878, max(-85.05112878, coordinate.latitude))
            let center = MKMapPoint(CLLocationCoordinate2D(latitude: mapLatitude, longitude: coordinate.longitude))
            let width = 250_000 * MKMapPointsPerMeterAtLatitude(mapLatitude)
            map.setVisibleMapRect(MKMapRect(x: center.x - width / 2, y: center.y - 0.5,
                                           width: width, height: 1), animated: false)
        }

        fileprivate func scheduleUpdate() {
            update?.cancel()
            update = Task { @MainActor in
                guard !Task.isCancelled, !moving, let map, let frame, let place,
                      map.bounds.width > 0, map.bounds.height > 0 else { return }
                if centeredPlace != place {
                    centeredPlace = place
                    center(map, on: place)
                    if moving { return }
                }
                let rect = map.visibleMapRect
                guard !rect.isNull, !rect.isEmpty else { return }
                guard overlays.first?.frame != frame || !MKMapRectEqualToRect(viewport, rect) else { return }
                clear()
                viewport = rect
                state = .loading
                stateChanged?(.loading)
                overlays = [.rain, .gaps].map { RadarTileOverlay(layer: $0, frame: frame, coordinator: self) }
                map.addOverlays(overlays, level: .aboveRoads)
                deadline = Task { @MainActor in
                    do { try await Task.sleep(for: .seconds(30)) } catch { return }
                    if state == .loading { fail() }
                }
            }
        }

        func mapView(_ mapView: MKMapView, regionWillChangeAnimated animated: Bool) {
            moving = true
            clear()
            state = .loading
            Task { @MainActor in if moving, map != nil { stateChanged?(.loading) } }
        }

        func mapView(_ mapView: MKMapView, regionDidChangeAnimated animated: Bool) {
            moving = false
            scheduleUpdate()
        }

        func mapView(_ mapView: MKMapView, rendererFor overlay: any MKOverlay) -> MKOverlayRenderer {
            if let tiles = overlay as? MKTileOverlay { return MKTileOverlayRenderer(tileOverlay: tiles) }
            return MKOverlayRenderer(overlay: overlay)
        }

        private func fail() {
            deadline?.cancel()
            state = .failed
            for task in tasks.values { task.cancel() }
            stateChanged?(.failed)
        }

        /// The integer tile range that intersects the view. Wrap x at the date line and clip y at the poles.
        private func visibleTiles(at z: Int, in rect: MKMapRect) -> Set<Tile> {
            let n = 1 << z
            let span = MKMapRect.world.size.width / Double(n)
            let west = Int(floor(rect.minX / span))
            let east = min(west + n - 1, Int(floor(rect.maxX.nextDown / span)))
            let north = max(0, Int(floor(rect.minY / span)))
            let south = min(n - 1, Int(floor(rect.maxY.nextDown / span)))
            // Discard obsolete zoom levels during a large camera change.
            guard west <= east, north <= south, east - west < 64, south - north < 64 else { return [] }
            var tiles: Set<Tile> = []
            for y in north...south {
                for x in west...east { tiles.insert(Tile(x: (x % n + n) % n, y: y, z: z)) }
            }
            return tiles
        }

        fileprivate func load(_ overlay: RadarTileOverlay, path: MKTileOverlayPath,
                              result: @escaping (Data?, (any Error)?) -> Void) {
            let tile = Tile(x: path.x, y: path.y, z: path.z)
            guard (0...30).contains(path.z), state != .failed, frame == overlay.frame, overlays.contains(where: { $0 === overlay }),
                  let map, visibleTiles(at: path.z, in: map.visibleMapRect).contains(tile) else {
                result(nil, URLError(.cancelled))
                return
            }
            let id = UUID()
            tasks[id] = Task { @MainActor in
                defer { tasks[id] = nil }
                do {
                    try Task.checkCancellation()
                    let data = try await RadarWMS.fetch(overlay.url(forTilePath: path))
                    try Task.checkCancellation()
                    // WMS errors may have HTTP 200 and XML, or a truncated PNG.
                    guard let source = CGImageSourceCreateWithData(data as CFData, nil),
                          CGImageSourceGetType(source) as String? == "public.png",
                          CGImageSourceGetStatus(source) == .statusComplete,
                          let image = CGImageSourceCreateImageAtIndex(source, 0, nil),
                          image.width == 256, image.height == 256 else { throw URLError(.cannotDecodeContentData) }
                    result(data, nil)
                    loaded[overlay.layer, default: []].insert(tile)
                    let needed = visibleTiles(at: path.z, in: viewport)
                    if state == .loading, !needed.isEmpty,
                       needed.isSubset(of: loaded[.rain] ?? []), needed.isSubset(of: loaded[.gaps] ?? []) {
                        deadline?.cancel()
                        state = .ready
                        stateChanged?(.ready)
                    }
                } catch {
                    result(nil, error)
                    if !Task.isCancelled, overlays.contains(where: { $0 === overlay }), state != .failed {
                        fail()
                    }
                }
            }
        }
    }
}
#endif
