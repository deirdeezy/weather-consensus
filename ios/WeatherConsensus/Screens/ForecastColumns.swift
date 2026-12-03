import SwiftUI

#if os(macOS)
extension EnvironmentValues {
    @Entry var wideForecastDetail = false
}
#endif

@propertyWrapper
struct ForecastColumns: DynamicProperty {
    #if os(macOS)
    @Environment(\.wideForecastDetail) private var wide
    var wrappedValue: Bool { wide }
    #else
    @Environment(\.horizontalSizeClass) private var horizontal
    @Environment(\.verticalSizeClass) private var vertical
    var wrappedValue: Bool { horizontal == .regular || vertical == .compact }
    #endif
}
