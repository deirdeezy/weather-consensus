import SwiftUI

@main
struct WeatherConsensusApp: App {
    @UIApplicationDelegateAdaptor(WarningDelegate.self) private var warningDelegate

    var body: some Scene {
        WindowGroup {
            #if DEBUG
            ContentView()
                .environment(\.nowOverride, DebugLaunch.now)
            #else
            ContentView()
            #endif
        }
    }
}
