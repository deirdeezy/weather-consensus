# Cedar Sky Privacy Policy

**Operator:** [SELLER NAME]
**Last updated:** [DATE]

## In short

Cedar Sky has no user accounts, no ads, no analytics, and no tracking. You can view forecasts for published places without granting location access.

## What the app collects

We run no server that receives your personal information. Some features send limited data to the providers listed below. The app has no login, no user profile, and no third-party advertising, analytics, or crash-reporting SDK.

When you use optional features, the app sends limited request data directly to third-party services so those features can work:

- **Approximate location (optional):** If you tap **Use current location** or turn on **Follow me** in Places, the app asks iOS or macOS for When In Use location access with reduced accuracy by default (kilometre-level desired accuracy). It requests one location fix on demand; **Follow me** also requests one fix when the app returns to the foreground on iPhone or when the forecast window becomes active on Mac. Raw location coordinates stay on your device. Your location is rounded to about 1 km (0.6 mi) on your device. On Mac, a nearby published place is used if there is one. Otherwise the rounded point goes to Open-Meteo for a forecast and to Apple Maps to find the time zone. The app then asks Environment and Climate Change Canada for readings from the nearest station, by station ID.
- **Town search (optional, iPhone and Mac):** Typing in the Places search box filters the saved list of published places on your device. Only when you press Search on the keyboard, press Return, or choose **Search Apple Maps** does the app send the text you entered to Apple via MapKit (`MKLocalSearch`). The app adds no device location, map region, or user identifier to that search.
- **Local diagnostic logs:** The app writes basic error messages (such as a place ID, backtest file path, or network failure reason) to Apple's on-device system log (`os.Logger`). The app does not upload these logs.
- **Apple crash reports and TestFlight:** Apple manages optional App Store analytics and crash sharing in device settings (on iPhone: **Settings > Privacy & Security > Analytics & Improvements**). TestFlight builds separately send crash reports and optional tester feedback to Apple and the developer under Apple's policies.

<!-- Add when warning notifications ship
- **Warning notifications (optional):** The app sends Apple your chosen places, warning colours and whether you want notices when a warning ends. Apple stores these in iCloud and delivers the notices. Turn them off in Settings.
-->

## What the app stores and where

Settings and forecasts are saved on your device.

<!-- Add when warning notifications ship
Warning choices, if you turn them on, are stored in iCloud.
-->

- **Preferences (`UserDefaults`, on-device only, not synced to iCloud):**
  - Unit choices (temperature, rain, wind, and pressure) and the **Living sky** setting.
  - Your selected place (for a current-location or uncatalogued town, only the rounded ~1 km grid cell is saved, never raw GPS coordinates), the **Follow me** toggle, the **Place search and location** toggle, and the last downloaded catalogue of published places.
  - On Mac, your list of saved published places in the sidebar.
  - The currently open tab in scene storage.
  - Device backups of app settings are controlled by iOS or macOS.
- **Forecast and widget files:**
  - Downloaded forecast JSON files for published places are stored in the App Group container shared with the app's widgets (or in the app's Application Support folder if the App Group is unavailable). Each save atomically replaces the file for that place and deletes older copies so storage does not grow over time. This folder is excluded from device backup.
  - Widget display preferences (selected place, saved published places, temperature and rain units, and the Living sky setting) are saved in the App Group container so widgets can read them.
  - Historical test-result (backtest) JSON files are stored per place in the app's Application Support folder, replaced when their SHA-256 hash changes, and excluded from device backup.
  - Marine forecast JSON files are stored per coastal area in the app's Application Support folder and excluded from device backup.
  - A list of BC weather stations is also saved.
  - Forecasts fetched for uncatalogued towns or current location are saved on this device for offline use, named by rounded area, and excluded from backup. Older areas are deleted when a newer one is saved.

### Controlling and removing your data

- Turn off **Follow me** in Places to stop automatic foreground location checks.
- Select a published place to replace a saved rounded location area.
- Revoke location permission at any time in iOS **Settings** or macOS **System Settings**.
- Delete the app to remove all local settings and cached files stored by Cedar Sky.<!-- Add when warning notifications ship: Turn off warnings first. Deleting the app may not remove warning choices stored in iCloud. -->

## What the app sends

All automatic network requests made by Cedar Sky use HTTPS over ephemeral `URLSession` configurations with cookies disabled. Requests to GitHub Pages also refuse all HTTP redirects.

The exact hosts that appear in the app's network code are:

1. **`deirdeezy.github.io`** (`https://deirdeezy.github.io/weather-consensus/`): Contacted by the iPhone app, Mac app, and widgets to download public static JSON files:
   - `places.json` (the catalogue of published places)
   - `<place id>.json` (the forecast for a published place)
   - `backtest/<place id>.json` (historical test results, downloaded only when the file's SHA-256 hash changes)
   - `marine/<area>.json` (marine forecast data)
   - `stations/bc.json` (list of BC weather stations)
   - The app adds no account ID, device ID, cookies, or location coordinates to these requests.
2. **`api.open-meteo.com`**: iPhone and Mac. Sends the rounded point, hourly weather fields (temperature, precipitation, cloud, snowfall, humidity, wind speed and direction), model names and dates. It also checks when each model last ran.
3. **`api.weather.gc.ca`**: Sends the station ID, time range and app version to request readings from the nearest weather station.
4. **`api.weather.gov`**: For a place in the United States, sends the place's point (rounded to about 1 km for searches and your location) and the app version to the US National Weather Service, to return its warnings.
5. **Apple Maps (`MKLocalSearch` and MapKit, iPhone and Mac):** Apple Maps receives locality search text when you submit a town search, resolves time zones for rounded points, and supplies the Radar tab's base map on iPhone.
6. **Radar (iPhone only):** Opening Radar requests scan times and images from ECCC GeoMet (`geo.weather.gc.ca`), which receives your internet address, the map tile areas on screen and the scan time, without your place name, device location or a new permission.

### External links

If you tap a link in the app (such as an Environment and Climate Change Canada alert or marine forecast on `weather.gc.ca`, tide predictions on `tides.gc.ca`, official Canadian or US government pages, `open-meteo.com`, licence pages, `docs.github.com`, or `www.apple.com`), your device's browser opens that website directly. That site receives a standard web request and handles it under its own privacy policy.

## What third parties receive

Providers listed below may process data outside Canada.

- **GitHub Pages (`deirdeezy.github.io`):** Serves the public forecast, catalogue, backtest, station list, and marine JSON files. Visitor IP addresses are logged for security. GitHub's privacy statement gives no fixed log retention period. See the [GitHub General Privacy Statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) and [GitHub Pages data collection](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages).
- **Open-Meteo (`api.open-meteo.com`):** Receives the rounded ~1 km coordinates, requested forecast parameters, and your device's IP address to return the forecast and operate its service. Logs can hold coordinates and are deleted after 90 days. See [Open-Meteo Terms and Privacy](https://open-meteo.com/en/terms).
- **Environment and Climate Change Canada (`api.weather.gc.ca` and `geo.weather.gc.ca`):** Receives station IDs, time ranges, map tile areas, scan times, and your device's IP address.
- **US National Weather Service (`api.weather.gov`):** Receives the place's point and your device's IP address, for places in the United States only.
- **Apple (MapKit, Location Services, App Store, and TestFlight):** Apple handles Maps requests under its own policy. Apple also provides system Location Services when authorized and handles optional App Store or TestFlight crash and analytics sharing under Apple's policies.

Neither Cedar Sky nor [SELLER NAME] can read or delete server logs held by GitHub, Open-Meteo, ECCC, or Apple. To inquire about their records, contact those providers directly under their privacy policies.

## Website

The web version has no cookies, ads or analytics. Your browser stores settings, places and forecasts. Older unstarred areas are deleted when a newer one is saved. Town searches and rounded points go to Open-Meteo. For a place in the United States, its point also goes to the US National Weather Service, for warnings. Feedback goes to us through Google Forms with your answers, optional first name, place, page, screen size, browser and time. We keep it for 12 months; email [CONTACT EMAIL] to delete it.

## No ads, no tracking, no account

- **No ads:** Cedar Sky displays no advertisements and includes no advertising SDKs or advertising identifiers.
- **No tracking:** The app does not track you across apps or websites and does not share data with data brokers.
- **No account:** You do not need to create an account or sign in to use any part of Cedar Sky.

## Children

The app is not directed to children.

## Changes to this policy

We will post changes here with a new date.

## Contact

For privacy questions or requests, contact:

- **Seller / Operator:** [SELLER NAME]
- **Email:** [CONTACT EMAIL]

We keep support emails for up to 12 months, then delete them. To withdraw consent, turn off the feature or revoke permission. To ask for deletion, email [CONTACT EMAIL].
