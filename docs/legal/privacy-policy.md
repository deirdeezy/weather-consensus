# Weather Consensus Privacy Policy

> Draft for owner review before publishing. Statements that could not be confirmed from the app's source code are marked `(CHECK)`.

**Operator:** [SELLER NAME] `(CHECK)`
**Last updated:** [LAST UPDATED DATE] `(CHECK)`

## In short

Weather Consensus has no user accounts, no ads, no analytics, and no tracking. You can view forecasts for published places without granting location access.

## What the app collects

Weather Consensus does not collect personal information on a developer-run server. The app has no login, no user profile, and no third-party advertising, analytics, or crash-reporting SDK.

When you use optional features, the app sends limited request data directly to third-party services so those features can work:

- **Approximate location (optional):** If you tap **Use current location** or turn on **Follow me** in Places, the app asks iOS or macOS for When In Use location access with reduced accuracy by default (kilometre-level desired accuracy). It requests one location fix on demand; **Follow me** also requests one fix when the app returns to the foreground on iPhone or when the forecast window becomes active on Mac. Raw location coordinates stay on your device.
  - On **iPhone**, the app rounds your coordinates to a grid cell of 0.01 degrees latitude (about 1 km, or 0.6 mi), with a wider longitude step at higher latitudes, and sends only that rounded grid point to Open-Meteo to fetch a forecast. No place name or account identifier is sent.
  - On **Mac**, the app matches the rounded area locally against the saved list of published places and selects the nearest published place. The Mac app does not send coordinates to Open-Meteo.
- **Town search (optional, iPhone):** Typing in the Places search box filters the saved list of published places on your device. Only when you press Search on the keyboard or tap **Search Apple Maps** does the app send the text you entered to Apple via MapKit (`MKLocalSearch`). The app adds no device location, map region, or user identifier to that search.
- **Local diagnostic logs:** The app writes basic error messages (such as a place ID, backtest file path, or network failure reason) to Apple's on-device system log (`os.Logger`). The app does not upload these logs.
- **Apple crash reports and TestFlight:** Apple manages optional App Store analytics and crash sharing in device settings (on iPhone: **Settings > Privacy & Security > Analytics & Improvements**). TestFlight beta builds separately send crash reports and optional tester feedback to Apple and the developer. How any reports made available through App Store Connect are handled or retained by [SELLER NAME] is outside the app's code `(CHECK)`.

## What the app stores and where

All data saved by Weather Consensus stays on your device:

- **Preferences (`UserDefaults`, on-device only, not synced to iCloud):**
  - Unit choices (temperature, rain, wind, and pressure) and the **Living sky** setting.
  - Your selected place (for a current-location or uncatalogued town on iPhone, only the rounded ~1 km grid cell is saved, never raw GPS coordinates), the **Follow me** toggle, the **Place search and location** toggle, and the last downloaded catalogue of published places.
  - On Mac, your list of saved published places in the sidebar.
  - The currently open tab in scene storage.
  - Device backups of app settings are controlled by iOS or macOS.
- **Forecast and widget files:**
  - Downloaded forecast JSON files for published places are stored in the App Group container shared with the app's widgets (or in the app's Application Support folder if the App Group is unavailable). Each save atomically replaces the file for that place and deletes older copies so storage does not grow over time. This folder is excluded from device backup.
  - Widget display preferences (selected place, saved published places, temperature and rain units, and the Living sky setting) are saved in the App Group container so widgets can read them.
  - Historical test-result (backtest) JSON files are stored per place in the app's Application Support folder, replaced when their SHA-256 hash changes, and excluded from device backup.
  - Marine forecast JSON files are stored per coastal area in the app's Application Support folder.
  - Forecasts fetched for uncatalogued towns or current location on iPhone are held in memory only and are not saved to disk.

### Controlling and removing your data

- Turn off **Follow me** in Places to stop automatic foreground location checks.
- Select a published place to replace a saved rounded location area.
- Revoke location permission at any time in iOS **Settings** or macOS **System Settings**.
- Delete the app to remove all local settings and cached files stored by Weather Consensus.

## What the app sends

All automatic network requests made by Weather Consensus use HTTPS over ephemeral `URLSession` configurations with cookies disabled. Requests to GitHub Pages also refuse all HTTP redirects.

The exact hosts that appear in the app's network code are:

1. **`deirdeezy.github.io`** (`https://deirdeezy.github.io/weather-consensus/`): Contacted by the iPhone app, Mac app, and widgets to download public static JSON files:
   - `places.json` (the catalogue of published places)
   - `<place id>.json` (the forecast for a published place)
   - `backtest/<place id>.json` (historical test results, downloaded only when the file's SHA-256 hash changes)
   - `marine/<area>.json` (marine forecast data)
   - The app adds no account ID, device ID, cookies, or location coordinates to these requests.
2. **`api.open-meteo.com`** (`https://api.open-meteo.com/v1/forecast`, iPhone only): Contacted only when you choose a town outside the published catalogue or use your current location on iPhone. Sends the rounded grid point (`latitude` and `longitude` to 2 decimal places), daily weather fields (`temperature_2m_max`, `temperature_2m_min`, `precipitation_sum`), model IDs, `timezone=auto`, and `forecast_days=15`.
3. **Apple Maps (`MKLocalSearch`, iPhone only):** Apple Maps receives locality search text when you submit a town search and supplies the Radar tab’s base map.
4. **Radar (iPhone only):** Opening Radar requests scan times and images from ECCC GeoMet (`geo.weather.gc.ca`), which receives your internet address, the map tile areas on screen and the scan time, without your place name, device location or a new permission.

### External links

If you tap a link in the app (such as an Environment and Climate Change Canada alert or marine forecast on `weather.gc.ca`, tide predictions on `tides.gc.ca`, official Canadian or US government pages, `open-meteo.com`, licence pages, `docs.github.com`, or `www.apple.com`), your device's browser opens that website directly. That site receives a standard web request and handles it under its own privacy policy.

## What third parties receive

- **GitHub Pages (`deirdeezy.github.io`):** Serves the public forecast, catalogue, backtest, and marine JSON files. Like any web host, GitHub receives your device's IP address, the requested file path, and standard HTTP request metadata, and may log requests for security purposes. We do not control or have access to GitHub's server logs and cannot specify how long GitHub retains them. See the [GitHub General Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) and [GitHub Pages data collection](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages#data-collection) `(CHECK)`.
- **Open-Meteo (`api.open-meteo.com`, iPhone point forecasts only):** Receives the rounded ~1 km coordinates, requested forecast parameters, and your device's IP address to return the forecast and operate its service. The in-app privacy text notes that Open-Meteo troubleshooting logs can include coordinates for up to 90 days; verify Open-Meteo's current retention terms at [Open-Meteo Terms and Privacy](https://open-meteo.com/en/terms) `(CHECK)`.
- **Apple (MapKit, Location Services, App Store, and TestFlight):** Receives town search text when you submit an Apple Maps search, provides system Location Services when authorized, and handles optional App Store or TestFlight crash and analytics sharing under Apple's policies, including [Apple Maps Privacy](https://www.apple.com/legal/privacy/data/en/apple-maps/) `(CHECK)`.

Neither Weather Consensus nor [SELLER NAME] can read or delete server logs held by GitHub, Open-Meteo, ECCC, or Apple. To inquire about their records, contact those providers directly under their privacy policies.

## No ads, no tracking, no account

- **No ads:** Weather Consensus displays no advertisements and includes no advertising SDKs or advertising identifiers.
- **No tracking:** The app does not track you across apps or websites and does not share data with data brokers.
- **No account:** You do not need to create an account or sign in to use any part of Weather Consensus.

## Children

Weather Consensus is a general-audience weather app. It does not require registration and does not knowingly collect personal information from children or any other user `(CHECK)`.

## Changes to this policy

If this privacy policy changes, the updated policy will be posted at this URL and included in an app update with a new "Last updated" date `(CHECK)`.

## Contact

For privacy questions or requests, contact:

- **Seller / Operator:** [SELLER NAME] `(CHECK)`
- **Email:** [CONTACT EMAIL] `(CHECK)`

If you send an email to [CONTACT EMAIL], [SELLER NAME] will receive your email address and the contents of your message in order to respond. Please include only the information needed for your request. State how long support emails are kept and how to request deletion `(CHECK)`.
