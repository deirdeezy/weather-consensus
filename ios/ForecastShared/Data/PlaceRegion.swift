import Foundation

/// Which country's rules a place uses, from its time zone (a time zone belongs to one country).
///
/// Mirrors `backend/wxc/region.py` and `web/js/region.js`; `tests/fixtures/region/zones.json` keeps them equal.
nonisolated enum PlaceRegion {
    private static let usZones: Set<String> = [
        "America/Adak", "America/Anchorage", "America/Atka", "America/Boise", "America/Chicago", "America/Denver",
        "America/Detroit", "America/Fort_Wayne", "America/Indianapolis", "America/Juneau", "America/Knox_IN",
        "America/Los_Angeles", "America/Louisville", "America/Menominee", "America/Metlakatla", "America/New_York",
        "America/Nome", "America/Phoenix", "America/Puerto_Rico", "America/Shiprock", "America/Sitka",
        "America/St_Thomas", "America/Virgin", "America/Yakutat", "Navajo", "Pacific/Guam", "Pacific/Honolulu",
        "Pacific/Johnston", "Pacific/Midway", "Pacific/Pago_Pago", "Pacific/Saipan", "Pacific/Samoa", "Pacific/Wake",
    ]
    private static let usPrefixes: [String] = ["America/Indiana/", "America/Kentucky/", "America/North_Dakota/", "US/"]

    private static let bcZones: Set<String> = [
        "America/Creston", "America/Dawson_Creek", "America/Fort_Nelson", "America/Vancouver", "Canada/Pacific",
    ]

    /// True in British Columbia, apart from the south east corner on Alberta's time.
    static func isBC(_ timeZone: String) -> Bool { bcZones.contains(timeZone) }

    /// True in the United States and its territories, where the National Weather Service issues forecasts.
    static func isUS(_ timeZone: String?) -> Bool {
        guard let timeZone else { return false }
        return usZones.contains(timeZone) || usPrefixes.contains { timeZone.hasPrefix($0) }
    }

    static func isUS(_ timeZone: TimeZone) -> Bool { isUS(timeZone.identifier) }
}
