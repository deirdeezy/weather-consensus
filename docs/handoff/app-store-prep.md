# Cedar Sky | App Store readiness

**Hold submission.** The branch closes the missing manifest and Release resource issues. The current binary still exposes an unfinished Radar tab, features marked Beta and the pre-#38 forecasts. The build plan makes no-station tuning a prerequisite for #45. Use this packet to prepare the record, then reconcile the answers, copy and screenshots with the actual release candidate. No listing, policy site, support channel or build was submitted to Apple.

Audited 30 November 2026 against main `b2edfe0`, data `a7728c3`, Xcode 27.2 and the public sources below. The places research on this revision is named `PLACES_LOCATION.md`, `PLACES_SCALING.md` and `PLACES_SOURCES.md`. The backend's scheduled agency downloads are independent of the phone. This audit used zero Open-Meteo requests, including documentation requests. Provider terms below use the saved 29 November research and the owner's retention information. [Build plan](../BUILD_PLAN.md) · [Algorithm](../ALGORITHM.md) · [Places research index](../research/README.md) · [Provider evidence](../research/PLACES_SOURCES.md) · [Project licence](../../LICENSE)

## Submission checklist

| Status | Item | Evidence or release action |
| --- | --- | --- |
| Done | #21 manifest | The device archive contains the app's own manifest. Required reasons and all disclosure values are audited below. |
| Done | #22 sample data | Baseline Release packaged 10 preview files. Branch Release excludes them. The artifact regression check also checks the executable. |
| Done | #47 public JSON | Publisher change and byte-level replay cover all four place files. Release to the hosting pipeline is an owner action. |
| Drafted | App Privacy and policy | Proposed labels, provider retention, policy text and exceptional cases below. Owner must confirm partner and Apple reporting practices before publishing. |
| Drafted | #46 trademark screen | Exact, variant and shared-word public database results below. Decide whether to retain both marks. |
| Drafted | Metadata | Copy, category, rating inputs, export answer and review notes below. Recheck after #38. |
| Owner decision | #20 identity and app record | Choose seller, final unique bundle ID, SKU, primary language, copyright holder, version and build. Check name availability privately in App Store Connect. |
| Owner decision | #21 support and public URLs | Approve neutral host, monitored private contact, response/deletion practice and any optional public issue tracker. Publish working pages before submission. |
| Owner decision | Storefronts, price and rights | Confirm Canada and US only, free/noncommercial use, agreements, licences and language obligations. |
| Blocked by #38/#45 | Product, screenshots and release claims | Complete no-station tuning and verify the shipping locations. Finish or hide unfinished surfaces. Decide the scope of experimental fields and retest the exact binary. |
| Blocked by #38/#45 | Distribution | Owner archives with the final identifier and authorized signing, validates and uploads, selects the processed build and runs final TestFlight checks. Submit required screenshots, privacy answers, contact and completed export/rating questionnaires. Select release timing and submit for review. |

Apple distinguishes app-level settings from version metadata. A privacy URL, support URL, screenshots and reachable App Review contact belong in the record. The unsigned device archive declares its primary app icon and an iPhone device family. Verify the icon rendered by Connect after build processing. Screenshots must show the shipping app in use. Capture Weather, a day breakdown, Consensus and Places using real current forecasts and reviewed rights. Include the required large iPhone display set using Apple's current size table. Confirm any automatically available Mac or other compatible-platform distribution is intended. The app target is iPhone only. An app preview video, promotional text, marketing URL, secondary category and custom EULA are optional. Use the standard Apple EULA unless the owner supplies a reviewed custom one. Check supported accessibility features on the actual build before making any label claims. [Required properties](https://developer.apple.com/help/app-store-connect/reference/app-information/required-localizable-and-editable-properties/) · [Platform metadata and review contact](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/) · [Screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) · [Mac distribution](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/manage-availability-of-iphone-and-ipad-apps-on-macs-with-apple-silicon/) · [Accessibility labels](https://developer.apple.com/help/app-store-connect/manage-app-accessibility/manage-accessibility-nutrition-labels/) · [EULA](https://developer.apple.com/help/app-store-connect/manage-app-information/provide-a-custom-license-agreement/) · [Submission](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-app/)

## App Privacy answers

**Does this app or a third-party partner collect data? Yes. Tracking? No.** Apple counts readable data retained by the developer or a partner after the immediate service request. An optional feature available in this binary still counts. Local processing alone falls outside that definition. Linkage includes connection to a person through an account, device or other identifying details. An unlinked answer requires protections against identification and later relinking. Tracking concerns cross-company ad targeting/measurement or disclosure to a data broker. No such path, ATT use, ad identifier, third-party SDK, ad, account, analytics event or purchase was found. [Apple definitions, optional disclosure and IP/framework examples](https://developer.apple.com/app-store/app-privacy-details/) · [App source](../../ios/WeatherConsensus)

| App Store Connect field | Draft answer | Reason and qualification |
| --- | --- | --- |
| Location / Coarse Location | Collected, App Functionality, linked **Yes provisionally**, tracking No | A current-location point is quantized before leaving the phone. The outgoing query uses two decimal places, coarser than Apple's three-decimal precise threshold. Some requests can be retained. The earlier assessment proposed unlinked based on the provider's identity statement. It did not establish separation of the cell from the requesting IP before logging. Use the conservative answer until that is resolved. With evidence of de-identification before storage and no relinking, the owner could change this to No. |
| Diagnostics / Other Diagnostic Data | Collected, App Functionality, linked **Yes provisionally**, tracking No | Technical request data can be retained for troubleshooting, security and abuse prevention. Pages expressly stores the IP. Neither the precise retained fields nor pre-storage anonymization across both services are established. |
| Identifiers / Device ID, User ID | No on current evidence | No app-generated persistent ID, IDFA, IDFV, login or device fingerprint is sent. Classify ordinary technical IP logs by use. If a partner uses IP as a persistent device identifier, also declare Device ID with the applicable linkage and purpose. If used to derive location, reassess that location purpose and precision. Apple gives examples rather than one universal IP category. |
| Precise Location, Search History, Browsing History | No | Raw fixes stay with iOS/the app. A published place can be selected from anywhere. Only Apple processes submitted Maps text. No app-managed search history or embedded web browser. |
| Usage Data and other Diagnostics | No developer collection identified in code | No product-interaction, advertising, performance or crash telemetry is sent by the app. If the owner separately receives and retains identifiable or per-device crash/usage reports from Apple, classify actual retained Crash Data, Performance Data or Product Interaction and their use. Apple-only processing needs no app declaration. Determine whether any developer-accessible reports are sufficiently aggregated or de-identified and how the owner uses them. TestFlight has different reporting. |
| All remaining types | No for the current app | No contact info, contacts, health/fitness, finances, sensitive info, purchases, user content (including in-app support), surrounding-environment scans, hand/head data or miscellaneous user data. Reassess if support is integrated or users are asked to send logs. |
| Other purposes | Unselected for both declared types | The point supplies the requested forecast. Technical logs operate and protect the service. There is no recommendation profile, marketing, advertising, audience measurement, other purpose or tracking domain in the implementation. |

The manifest carries the same two types, App Functionality, linked true and tracking false. Neither the permissible retention window nor the absence of a login proves unlinkability. Owner must reconcile the manifest, in-app and public text and Connect if partner evidence changes the selection. [Apple's data type reference](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatype) · [Prior label draft](31-32-location.md)

### Transfers and retention

| Trigger and recipient | Data and use | How long |
| --- | --- | --- |
| Launch, foreground, refresh or named-place selection → GitHub Pages | HTTPS GET for the public named-place ID in the path. Places loads `places.json`; model validation fetches `backtest/<id>.json` when the saved result fails the published hash check. Host sees requested path, network IP and standard HTTP/client metadata. These deliver files and permit host security logging. No raw device coordinates, query text, preferences, account ID or payload upload. | GitHub confirms visitor IP logging for security. A Pages-specific period and full retained header/path list are unpublished. General retention depends on purpose and legal needs. The app has no access to these host logs. |
| Submit town via keyboard Search or Search Apple Maps → Apple MapKit | Typed text becomes a locality search. Keystrokes before submission filter the local catalogue. The request supplies no location, map region or account ID from app code. Apple can receive IP, request time, device/software, language and service context under its Maps policy. Matching a result to a named place happens locally. | Search text is held in the screen's memory. No developer query history. Apple says it does not retain personal data associated with Maps usage. It describes rotating identifiers and longer-lived service metrics without specifying a single town-query deletion period. Identifier rotation is not a retention promise. |
| Select an uncatalogued town, Use current location or refresh a saved point → Open-Meteo free forecast API | The GET supplies the two-decimal grid centre (about 1 km), three daily weather fields, nine model IDs, automatic forecast time zone and a 15-day request. The provider sees network IP and normal transport metadata. Name, exact fix, location timestamp, phone time zone and identity are omitted. Selected-town coordinates describe a requested place, which may be remote. Current location describes the user's area. | Technical troubleshooting logs may contain the requested coordinates and can be retained for up to 90 days. Which fields are logged together, IP treatment and any distinct abuse-control counters need owner confirmation. Point forecast response stays in memory. |
| Use current location or Follow me → iOS Location Services | When In Use, reduced accuracy by default, kilometre desired accuracy. One foreground fix per request. Follow me obtains another on foreground entry. Raw fix/accuracy/time are examined locally and only the rounded cell is saved or sent for the forecast. No Always request or app background location mode. Apple controls system positioning services. The fix is requested when the user selects that feature. Foreground checks require the saved Follow me preference. | No raw fix history in the app. The last rounded selection persists until replaced or app deletion. Turning Follow me off stops new fixes. Select a catalogue place to stop refreshing the last cell. System service retention follows Apple's policy. |
| Open an advisory, provider, credit, licence or privacy link → external browser/site | The browser requests the selected URL, exposing its network address and normal browser context. Destinations include ECCC weather pages, Open-Meteo, Creative Commons, provincial and other official licence pages, Apple and GitHub. No in-app web view, form, tracking parameter or app support upload. | Each destination controls its own retention. No link history stored by this app. |
| Apple diagnostic/usage sharing or TestFlight → Apple, potentially developer | Platform-managed crash and usage reporting depends on Apple settings or beta distribution. TestFlight also permits user-submitted feedback. Local system logging in the loaders can mention a named place, failure and backtest path. The app has no custom remote log or crash collector. | Apple keeps TestFlight feedback for one year and may keep crash/usage data until the bug is fixed. Beta invitations can associate reports with tester contact details. No fixed App Store crash-log period was established. The project has no separate in-app retention schedule for this data. Confirm any developer-side exports and retention before answering. |
| Local state and user-controlled device backups | App defaults contain units, display options, place selection, catalogue, Follow me and the expanded-places switch. Scene storage remembers the tab. The app implements no sync. OS backup settings can apply to preferences. Named forecast and backtest directories explicitly opt out of backup. A point response is never written to either directory. | One current selection and latest catalogue, latest valid file per downloaded place and corresponding cached backtest. Replaced on update or removed with app deletion. Point results last for the active model lifetime. No app mechanism erases provider logs or an existing OS backup. |

Transport uses ephemeral URLSession configurations with cookies disabled. The ECCC, BC and model credits identify sources of the hosted weather, not automatic handset requests to those agencies. Server-side scoring and public issue ledgers contain forecast data for configured places, independent of app selections. [Named files](../../ios/WeatherConsensus/Data/ForecastLoader.swift) · [Backtests and digest](../../ios/WeatherConsensus/Data/BacktestLoader.swift) · [Point URL and transport](../../ios/WeatherConsensus/Data/PointForecast.swift) · [Location, Maps and defaults](../../ios/WeatherConsensus/Data/PlaceSelection.swift) · [Search UI](../../ios/WeatherConsensus/Screens/PlaceBrowser.swift) · [Cache](../../ios/WeatherConsensus/Data/ForecastStore.swift) · [Point model lifetime](../../ios/WeatherConsensus/Screens/ForecastScreenModel.swift) · [GitHub Pages security logs](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection) · [GitHub retention](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) · [Forecast provider terms](https://open-meteo.com/en/terms#privacy) · [Apple Maps](https://www.apple.com/legal/privacy/data/en/apple-maps/) · [Apple Location Services](https://www.apple.com/legal/privacy/data/en/location-services/) · [App Analytics](https://www.apple.com/legal/privacy/data/en/app-analytics/) · [TestFlight privacy and retention](https://www.apple.com/legal/privacy/data/en/test-flight/)

## #21 manifest and #22 Release fixtures

Main contained no tracked `PrivacyInfo.xcprivacy`. The target's synchronized source folder now includes it at the app bundle root. The app links Apple frameworks and bundles font assets. The project has no third-party executable SDK or package dependency. The device executable's undefined symbols include NSUserDefaults. A check for stat-family, mach timer, uptime, disk capacity and active keyboard symbols found no matches. The archive contains no bundled .framework. The audited categories below are Apple's required-reason API categories, separate from the collection questionnaire. [Manifest rules](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files) · [Required-reason APIs](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api) · [Approved reasons including CA92.1](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitypereasons) · [Third-party SDK rules](https://developer.apple.com/support/third-party-SDK-requirements/)

| Category | Release source finding | Manifest |
| --- | --- | --- |
| User defaults | AppSettings, PlaceSelection and SwiftUI AppStorage read/write app-private preferences, including restoration of the last selected cell. No shared group, managed defaults or cross-app reads. | `NSPrivacyAccessedAPICategoryUserDefaults`, `CA92.1` |
| File timestamps | Forecast freshness uses dates inside downloaded JSON and wall time. The file store lists names, reads/writes bytes and sets the backup exclusion flag. No file creation/modification dates or stat-family timestamp calls. | Omit |
| Disk space | No capacity, free-space or filesystem statistics API. A byte count from a downloaded payload is not a disk capacity reading. | Omit |
| System boot time | Date comparisons for forecast freshness and fix age. No uptime, mach timer or boot-time API call in app code. | Omit |
| Active keyboards | Ordinary search text field. No active-input-mode or installed-keyboard inspection. | Omit |

**Release evidence.** All preview loaders, sample-fog presentation and the argument-driven model path are behind Debug compilation guards. The production model starts with live Kitimat or a validated saved named-place file. Empty storage and an unavailable network give the no-forecast view. A point request uses the network and has no bundled fallback. The day examples use actual decoded days. Test fixtures belong to the separate test target. [App entry and launch hooks](../../ios/WeatherConsensus/ContentView.swift) · [Fog preview](../../ios/WeatherConsensus/Screens/FogViews.swift) · [Production model](../../ios/WeatherConsensus/Screens/ForecastScreenModel.swift)

A fresh baseline simulator Release build nevertheless contained **10 preview JSON files**, including synthetic fog. The executable had no normal UI route to this sample. The Release-specific source exclusion removes the payloads at build time while Debug retains its previews. The artifact regression test failed on the baseline and passed on the branch's simulator Release product and unsigned device archive. It scans the built bundle and executable for fixture resources/hooks and checks the shipped manifest. Run it on the final signed archive's application before upload. Generate Xcode Organizer's privacy report and compare against these answers after adding any SDK. [Bundle test](../../tests/check_release_bundle.py) · [Project settings](../../ios/WeatherConsensus.xcodeproj/project.xcproj) · [Manifest](../../ios/WeatherConsensus/PrivacyInfo.xcprivacy) · [Apple privacy reports](https://developer.apple.com/videos/play/wwdc2023/10060/)

## #21 public policy and feedback drafts

Proposed Privacy Policy URL: `https://weather-consensus.example/privacy/`. Proposed Support URL: `https://weather-consensus.example/support/`. Both are deliberate placeholders. Use an owner-controlled neutral domain on GitHub Pages, or a neutral project organization with paths `https://[PROJECT-ORG].github.io/weather-consensus/privacy/` and `/support/`. A neutral organization avoids exposing a personal account in the URL. A custom domain costs money and can move hosts. Public Pages is simple to maintain, logs visitor IPs and must serve real pages independently of a forecast deployment. Check both over HTTPS from a signed-out browser and on a phone before entering them in Connect. No domain or organization was created.

Use a static support page with a monitored **project role contact** as the primary route. An optional neutral GitHub Issues link can handle public, reproducible bugs. Issues needs a GitHub account to post and publishes the handle, message and attachments. It is unsuitable as the only private contact/deletion route. Apple describes a support URL that leads to actual contact information as local law may require. Guideline 1.5 also expects people to be able to reach the developer from the app and support URL. Add a working Support link in Settings once the URL exists. Never ship these placeholders. [Apple support URL field](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/) · [Guidelines 1.5 and 5.1.1](https://developer.apple.com/app-store/review/guidelines/) · [Pages custom domains](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/about-custom-domains-and-github-pages)

### Privacy policy page copy | unpublished

**Cedar Sky Privacy Policy**

Last updated 30 November 2026.

**In short**

There are no accounts, ads, analytics or tracking. You can use a published place without giving the app access to your location.

**What stays on your phone**

The app saves units, display choices, Follow me and the selected place in its settings. A new selection replaces the previous one. For a location forecast it saves only the rounded area. Device backups are controlled by iOS.

Named forecasts and test results are saved per place and replaced when updated. These files are excluded from backup. The last catalogue is saved in settings. Forecasts for other points are held in memory.

**What the app downloads**

For named places, GitHub Pages receives a request for the catalogue or selected place file, and from the same site a public file of test results when those change. The host sees your internet address and the requested file name.

**Place search and location**

Typing filters the named-place list on your phone. Pressing Search on the keyboard or choosing Search Apple Maps sends the entered text to Apple. The app adds no location to the search. Apple processes Maps requests under its own policy.

For a town outside the catalogue or your current location, Open-Meteo receives a grid point rounded to about 1 km and your internet address. It uses the request to supply the forecast and operate its service. Troubleshooting logs can include the coordinates and are kept for up to 90 days. The app sends no town name or account identifier with that request.

Location access is optional. Approximate access works. Use current location requests one fix. Follow me also requests a fix when the app returns to the foreground. Switch it off in Places to stop new fixes. Select a named place to stop forecasts for the saved area. You can revoke permission in iOS Settings or delete the app to remove its local data.

**What GitHub may keep**

GitHub hosts these files and, like any web host, may keep standard server logs. GitHub says that when a GitHub Pages site is visited, the visitor's IP address is logged and stored for security purposes. Your phone's internet address is part of every request it makes.

GitHub does not specify a fixed retention period for these logs. The app cannot read or erase provider logs. A request can associate your internet address with a place file or forecast area. The app uses no advertising identifiers.

**Links and crash reports**

Opening an alert, credit or policy link sends the browser to that site. The site receives the web request and handles it under its own policy.

Apple controls optional App Store analytics and crash sharing in Settings, Privacy & Security, Analytics & Improvements. TestFlight separately sends crash reports. The app has no analytics or crash-reporting SDK.

**Changes**

If this policy changes, the new version comes with an app update.

Read the service policies for the recipients above. [GitHub privacy](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) · [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection) · [Apple Maps](https://www.apple.com/legal/privacy/data/en/apple-maps/) · [Open-Meteo privacy](https://open-meteo.com/en/terms#privacy)

For privacy questions or a deletion request, use [OWNER: PRIVATE PROJECT CONTACT]. Include only the information needed to describe your request. [OWNER: IDENTIFY THE POLICY OPERATOR AND STATE HOW LONG PRIVATE SUPPORT CORRESPONDENCE IS KEPT, HOW TO REQUEST ITS DELETION, AND ANY EXCEPTIONS.] The project cannot retrieve or delete another service's network logs. Use that service's privacy contact for its records.

### Support page copy | unpublished

**Cedar Sky support**

If the forecast is old, check its update time, connect to the internet and pull down to refresh. Published places can show a saved forecast when offline. For general feedback or a privacy request, contact [OWNER: MONITORED PRIVATE PROJECT CONTACT]. For a public bug report, use [OWNER: OPTIONAL PROJECT ISSUES URL]. Say which screen you opened, what you expected, what happened and the app version shown in Settings. Please omit personal details, precise coordinates and screenshots containing them. Reports posted to Issues are public. Read the Cedar Sky privacy policy at [OWNER: LIVE POLICY URL].

## #20 bundle identifier and installed settings

A case-insensitive tracked-source search for the current identifier found three baseline occurrences. The project defines the app value `com.example.WeatherConsensus` and the separate test value `com.example.WeatherConsensusTests`. The third is the historical Stage 3 note in the build plan. The generated app Info.plist resolves to the first value. The generated test bundle derives its identifier from the second. The shared scheme uses target identifiers and product names, and TEST_HOST refers to the app executable path. The checked-in signing include supplies no alternative bundle ID. No production Apple registration or uploaded record was inspected. [Xcode project](../../ios/WeatherConsensus.xcodeproj/project.xcproj) · [Historical note](../BUILD_PLAN.md) · [Apple bundle identifiers](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleidentifier)

1. Choose **`org.weatherconsensus.forecast`** and candidate test identifier **`org.weatherconsensus.forecast.tests`**. Owner must confirm availability and control of the namespace. Leave the project values alone until that decision. If an old-ID build was already uploaded, its record cannot be retargeted after upload. Check the owner's records first. [App information](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/)
2. Owner registers the explicit final app ID under the intended legal entity, matching only required capabilities. Create or select the matching iOS app record, choose an internal SKU (draft `WC-IOS-001`) and primary language. If there is already a distributed app with the old ID, plan a separate product and transition with Apple before proceeding. [Register an App ID](https://developer.apple.com/help/account/identifiers/register-an-app-id/) · [Create an app record](https://developer.apple.com/help/app-store-connect/create-an-app-record/add-a-new-app/)
3. In a new authorized change, update the two PRODUCT_BUNDLE_IDENTIFIER values in the target settings. Keep the old historical note identifiable as historical. Search tracked files and effective Debug/Release settings again. Confirm display name, version, builds, entitlements, archive identifier and provisioning association with the owner. [Changing the bundle identifier](https://developer.apple.com/documentation/xcode/changing-the-bundle-identifier)
4. Install the new-ID build alongside a seeded old-ID installation. iOS treats it as a different app. It gets its own preferences, permission grant and container. Expect default units/sky, Kitimat, Follow me off, fresh catalogue/forecast/backtest cache and a new location prompt only upon request. The old installation retains its own settings until deleted. No shared group, cloud migration or data import exists here. Users can reselect settings and download named forecasts. Validate an ordinary same-ID update separately to check preservation. [Apple update testing](https://developer.apple.com/library/archive/technotes/tn2285/) · [App settings](../../ios/WeatherConsensus/Data/AppSettings.swift) · [Place selection](../../ios/WeatherConsensus/Data/PlaceSelection.swift)

## Listing and review notes | English draft

Use the same English copy for the initial Canadian and US listings if approved. Counts below include spaces and internal paragraph breaks, excluding a trailing newline. The name and subtitle limits are characters. Keywords and notes use UTF-8 bytes. Store availability of the name requires the owner's app record. Recheck copy against the post-#38 binary. [App-level metadata](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/) · [Version-level fields and limits](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/) · [Weather category](https://developer.apple.com/app-store/categories/)

| Field | Value | Used / limit |
| --- | --- | ---: |
| Name | Cedar Sky | 9 / 30 characters |
| Subtitle | Weighted weather consensus | 26 / 30 characters |
| Keywords | `temperature,rain,precipitation,outlook,ensemble,confidence,station,kitimat,terrace,climate,wind` | 95 / 100 bytes |
| Primary category | Weather | Secondary category omitted |
| Copyright | 2026 [OWNER: RIGHTS HOLDER WITH LEGAL AUTHORITY] | Owner to confirm |
| Price | Free | Owner to confirm ongoing noncommercial use |
| Version | Current binary 0.1 (1) | Owner to set submission version/build |

**Description** (868 / 4,000 characters)

See where forecast models agree and where they differ. Cedar Sky brings daily highs, lows and precipitation together in a 14-day outlook.

For Kitimat, explore how each model has performed against local weather station records. Tap a day to see the sources behind its forecast. The Certainty rating estimates the chance that the day's high will land within 2 °C [3.6 °F] of the forecast. The Consensus tab shows how that estimate was tested.

Choose from published places in British Columbia, search for a town, or use your approximate location while the app is open. Where a local track record is unavailable, the app identifies the model average and leaves Certainty blank. Named forecasts remain available offline after you have downloaded them.

Choose Celsius or Fahrenheit and metric or imperial units for rain and wind. No account, subscriptions or ads.

**App Review notes** (939 / 4,000 bytes)

No account or sign-in is required. Open Weather to see Kitimat. Tap a day for source weights and Certainty. Open Consensus for the historical comparison. Use the menu on Weather for units, the privacy policy and data credits.

Open Places and select Terrace to see a named forecast. A town outside the catalogue uses an on-device model average. Press Search to submit a town to Apple Maps, then select a result. Use current location is optional. Approximate When In Use access is sufficient. Deny permission to verify that named places and manual town search still work. In Places, turn Follow me off and select Kitimat to return to a named forecast.

Named places require an internet connection for the first download. A saved named forecast can be read offline. The first launch for an uncached place can show an unavailable state. Look at the update time before interpreting an observation. The app provides general weather information.

**Review contact, private fields only.** [OWNER: REVIEW CONTACT LEGAL NAME], [OWNER: MONITORED REVIEW CONTACT ADDRESS], [OWNER: INTERNATIONAL REVIEW CONTACT NUMBER]. Enter real values directly in Connect at submission. Sign-in required: No. No demo credentials. Confirm the reviewer can reach the services and exercise the final build from outside the featured region. Remove or revise any obsolete reviewer steps after #38. [Review field definitions](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/)


### Age rating and encryption

| Questionnaire group | Answers for this build |
| --- | --- |
| In-app controls | Parental controls No. Age assurance No. |
| Capabilities | Unrestricted web access No (specific links open externally). User-generated content, social media, messaging/chat, advertising and shared location all No. The forecast provider receives a cell. Users cannot share their position with another person or group through the app. |
| Mature themes | None for profanity/crude humour, horror/fear, alcohol/tobacco/drugs. No dating or relationship feature. Routine weather and a link to an official advisory support this choice. |
| Medical and wellness | None for medical/treatment information. No health or wellness topics, diagnosis or advice. |
| Sex and nudity | None for mature/suggestive themes, sexual content/nudity and graphic sexual content/nudity. |
| Violence | None for cartoon/fantasy violence, realistic violence, prolonged graphic/sadistic realistic violence and guns/weapons. |
| Chance-based activities | No gambling, loot boxes or contests. None for simulated gambling. Forecast probabilities are measurements, with no wagers or rewards. |
| Additional choices | General audience, no Made for Kids designation or higher override proposed. Expected **4+** in Canada and the US. Accept the storefront-specific rating calculated by Connect after the owner confirms the final content. |

Use Apple's current questionnaire and its definitions for the final binary, including any new capability question. [Set an age rating](https://developer.apple.com/help/app-store-connect/manage-app-information/set-an-app-age-rating/) · [Apple definitions and calculated bands](https://developer.apple.com/help/app-store-connect/reference/app-information/age-ratings-values-and-definitions/)

**Export answer:** Encryption is present through Apple's operating system. URLSession uses HTTPS/TLS. CryptoKit SHA-256 checks the integrity of the backtest bytes and does not encrypt user content. There is no embedded TLS library, custom cipher or independent crypto implementation in the app target. If asked which algorithms the app implements itself, choose “None of the algorithms mentioned above” for the custom/standard-in-addition-to-Apple options. If asked whether it uses non-exempt encryption, answer **No**. Apple's table requires no encryption document in Connect for this OS-only case. Owner can set `ITSAppUsesNonExemptEncryption` to false in a separately approved change after checking the final archive. It is absent in this build. Reassess for new SDKs, protocols or territories. [Apple export table](https://developer.apple.com/help/app-store-connect/reference/app-information/export-compliance-documentation-for-encryption) · [Encryption key](https://developer.apple.com/documentation/bundleresources/information-property-list/itsappusesnonexemptencryption) · [Apple export-compliance guidance](https://developer.apple.com/documentation/security/complying-with-encryption-export-regulations) · [Hash implementation](../../ios/WeatherConsensus/Data/BacktestLoader.swift)

### App Review findings for the owner

| Risk | Finding and release action |
| --- | --- |
| High: completeness and beta testing | Radar is a visible placeholder. Finish it or remove its tab from the release candidate. Places, hourly conditions and other features visibly say Beta. Apple directs beta or trial apps to TestFlight. A label alone is not an automatic rejection. Keep unfinished experiments in TestFlight or omit them from the released experience. Validate any newly claimed feature before changing its label. [Guidelines 2.1, 2.2, 2.3](https://developer.apple.com/app-store/review/guidelines/#performance) |
| High: no-station claims | Three catalogue places and arbitrary points currently return simple means without Certainty. Kitimat alone supplies the locally checked track record here. Complete #38 before #45. Recheck location coverage, change notes, point forecasts, labels and attribution against the final algorithm. Keep archived performance distinct from live verification. Avoid nationwide calibration, emergency-alert or radar claims. [Build gate](../BUILD_PLAN.md) · [Guidelines 2.3 and 5.1.5](https://developer.apple.com/app-store/review/guidelines/) |
| Privacy and location consent | Built Info.plist contains `NSLocationDefaultAccuracyReduced = true` and the When In Use text “Use your approximate area to show its weather while the app is open.” The pre-permission UI explains the transfer to Open-Meteo. No Always purpose or background location mode. Named places and town search work without location permission. Before upload test first use, denial, manual search, stopping follow and foreground re-entry. Consider naming the recipient in the purpose string as well. [Guidelines 5.1.1, 5.1.2 and 5.1.5](https://developer.apple.com/app-store/review/guidelines/#privacy) · [Core Location authorization](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services) |
| Minimum functionality | Native source weights, per-day Certainty, historical station scores, local unit choices and last saved named forecasts give a reviewer substantive functionality to exercise. A blank initial launch on network failure and an empty Radar tab weaken the first impression. Test uncached and cached start, missing station data and stale data. [Guideline 4.2](https://developer.apple.com/app-store/review/guidelines/#minimum-functionality) |
| Weather, licensing and safety | Apple lists forecasts and weather alerts in Weather. Guideline 5.2.5 specifically calls for WeatherKit attribution when displaying **Apple Weather**. MapKit town lookup supplies no weather. No blanket WeatherKit licence or weather-category certification was identified. Retain Open-Meteo credit, licence links and change notice, UK Met Office share-alike, applicable ECCC and BC credits, intact agency advisory attribution and Inter's bundled licence. Verify attribution is reachable on the plain point view too. The generic About change notice currently says forecasts are bias-corrected even at model-only places. Qualify it before submission or verify that #38 makes it true. Avoid implying agency endorsement or presenting the app as an emergency service. [Category](https://developer.apple.com/app-store/categories/) · [Guidelines 5.1.5 and 5.2](https://developer.apple.com/app-store/review/guidelines/) · [ECCC licence](https://eccc-msc.github.io/open-data/licence/readme_en/) · [BC licence](https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc) · [Source terms](../research/PLACES_SOURCES.md) · [In-app credits](../../ios/WeatherConsensus/Screens/AboutScreen.swift) |
| Rights and working support | Answer the third-party content question Yes. Confirm the right to display and redistribute each source in both storefronts under the chosen use and traffic model. Verify third-party protections and explain consent withdrawal and deletion in the final policies under 5.1.1. The free provider is for noncommercial use. Review public branding, paid use or sponsorship before launch. Supply accessible policy and support contacts both in the record and app. [App information and content rights](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/) · [Guidelines 1.5, 5.1.1 and 5.2](https://developer.apple.com/app-store/review/guidelines/) · [Forecast data terms](https://open-meteo.com/en/terms) |
| Upload requirements | Built with Xcode 27.2 / iOS 27.2 SDK. Minimum deployment target is iOS 27.0. Apple's published floor checked here is Xcode 26 / iOS 26 SDK and an iOS deployment target of at least 13. Recheck the current floor, archive and validate with the owner's provisioning at upload time. [Upcoming requirements](https://developer.apple.com/news/upcoming-requirements/) · [Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds/) |

### Seller identity and Canada/US availability

- **Individual or sole proprietor:** Apple displays the individual's legal name as seller. A sole proprietor or single-person business enrolling as an individual cannot replace that seller identity with a business alias. If public display of a personal name is unacceptable, stop before using individual enrollment. [Apple enrollment](https://developer.apple.com/programs/enroll/) · [Developer display name](https://developer.apple.com/help/app-store-connect/create-an-app-record/set-your-developer-name/)
- **Organization:** Apple requires a legal entity able to contract, authority to bind it, a D-U-N-S number in the usual case, an organization-domain work email and a functional website. The entity's legal name appears as seller. A registered trade name can qualify as the developer display name at the first-app setup. A trade name alone does not establish an eligible organization. A separately incorporated one-person entity must qualify on its own facts. Enter [OWNER: LEGAL ENTITY OR INDIVIDUAL IDENTITY] privately. [Enrollment requirements](https://developer.apple.com/programs/enroll/) · [Display-name rules](https://developer.apple.com/help/app-store-connect/create-an-app-record/set-your-developer-name/)
- **Storefront settings:** In App Store Connect → Apps → app → Pricing and Availability, set the price and select Specific Countries or Regions → Canada and United States. Leave automatic future countries off. Choose public distribution and review compatible-platform availability. Storefront follows the customer's Apple Account region. It does not restrict MapKit search or point forecasts to those borders. No software geofence is implemented. [Availability](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/manage-availability-for-your-app-on-the-app-store) · [Pricing](https://developer.apple.com/help/app-store-connect/manage-app-pricing/set-a-price/) · [Compatible Mac availability](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/manage-availability-of-iphone-and-ipad-apps-on-macs-with-apple-silicon/)
- **Regional obligations:** Confirm both countries' content rights and applicable privacy, support and language obligations. The Canadian storefront includes Quebec. Section 52.1 of Quebec's Charter addresses French availability of software and has an exception when no French version exists. The owner should assess applicability to the app, site and listing before choosing English-only copy. Apple still asks for an EU trader-status declaration even when the app is unavailable there. EU listing contact display concerns EU distribution. Canada's and the US's availability does not waive Apple's encryption questions or its legal seller display. [Quebec Charter, section 52.1](https://www.legisquebec.gouv.qc.ca/en/document/cs/C-11) · [Apple DSA declaration](https://developer.apple.com/help/app-store-connect/manage-compliance-information/manage-european-union-digital-services-act-trader-requirements/) · [Export table](https://developer.apple.com/help/app-store-connect/reference/app-information/export-compliance-documentation-for-encryption)

## #46 Canadian and US trademark screen

This historical search covered the former app name and Adaptive Consensus. It did not cover Cedar Sky.

**This is a screening search, not legal clearance.** Both proposed phrases returned zero exact-phrase matches in the queries below. The shared word CONSENSUS has active registrations for software services, and a Canadian official-mark record. Screened 30 November 2026 using both public registers. Classes 9 (downloadable software) and 42 (software services and weather forecasting) are the main overlap. National databases, class numbers and exact spelling alone do not resolve confusing similarity, distinctiveness, unregistered rights or app-name availability. Decide whether to obtain a professional clearance opinion before adopting either name. [CIPO database](https://ised-isde.canada.ca/cipo/trademark-search/srch?lang=eng) · [USPTO search](https://tmsearch.uspto.gov/) · [USPTO federal searching guidance](https://www.uspto.gov/trademarks/search/federal-trademark-searching)

| Register and reproducible query | Observed result |
| --- | --- |
| CIPO, Trademark field, all statuses and classes, separately `"Weather Consensus"` and `"Adaptive Consensus"` | 0 and 0. Database displayed last update 25 November 2026. |
| CIPO, Trademark field, compounds and reordered words: `weatherconsensus OR adaptiveconsensus OR "consensus weather" OR "consensus forecast" OR "forecast consensus"` | 0. A second screen combining CONSENSUS with weather, adaptive, forecast, meteorology, météo or climate also displayed 0. |
| CIPO, Trademark = `consensus` | 27 records across classes. Review the shared-word records below. The short list focuses on the shared word, software classes and a special Canadian mark. |
| USPTO, all statuses, `CM:("weather consensus" OR "adaptive consensus" OR weatherconsensus OR adaptiveconsensus)` | No results. Adding the reversed forms “consensus weather”, “consensus forecast” and “forecast consensus” returned one abandoned record. |
| USPTO, `CM:(consensus AND (weather OR adaptive OR forecast OR meteorological OR climate)) AND IC:(009 OR 042)` | One record, serial 86377300. A goods/services cross-check, `CM:"consensus" AND IC:(009 OR 042) AND GS:(weather OR meteorolog* OR climatolog*)`, returned no results. |
| USPTO, live full mark `FM:CONSENSUS AND IC:(009 OR 042) AND LD:true` | Two registered class 42 software marks, serials 97024350 and 98588998. |

- Canada: **CONSENSUS**, application 2086129, registration TMA1346578. Registered in classes 35, 38 and 42, including enterprise software integration, cloud storage and document services. **CONSENSUS**, 0900398, is separately listed as an advertised official/prohibited mark under subparagraph 9(1)(n)(iii). Ask specifically about that record in any Canadian legal review. [Registered word mark](https://ised-isde.canada.ca/cipo/trademark-search/2086129?lang=eng) · [Official mark](https://ised-isde.canada.ca/cipo/trademark-search/0900398?lang=eng)
- Canada: related registered marks in classes 35, 38 and 42 include **CONSENSUS UNITE**, **CONSENSUS & Design** and **CONSENSUS CLOUD SOLUTIONS**. **Technical Consensus**, containing class 9, was abandoned. [CONSENSUS UNITE](https://ised-isde.canada.ca/cipo/trademark-search/2086128?lang=eng) · [Design](https://ised-isde.canada.ca/cipo/trademark-search/2086122?lang=eng) · [Cloud services](https://ised-isde.canada.ca/cipo/trademark-search/2117887?lang=eng) · [Technical Consensus](https://ised-isde.canada.ca/cipo/trademark-search/1771213?lang=eng)
- US: two **CONSENSUS** registrations in class 42 cover non-downloadable software. A CPFR 2.0 composite design contains the phrase **CONSENSUS FORECAST** in business planning and supply-chain materials, classes 9, 16 and 42. Its application was abandoned in 2016. The active shared-word records warrant more attention than this dead phrase hit. [CONSENSUS 97024350](https://tsdr.uspto.gov/#caseNumber=97024350&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch) · [CONSENSUS 98588998](https://tsdr.uspto.gov/#caseNumber=98588998&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch) · [Composite 86377300](https://tsdr.uspto.gov/#caseNumber=86377300&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch)

## #47 offline publication proof

Compared the normal all-place CLI with `PLACE_CATALOGUE=1`, the repository's checked-in backtest, identical copies of production data `a7728c3` and a fixed wall clock of **2026-11-30 16:30:00 UTC**. Main code was `b2edfe0`; the publisher change is `7676519`. Each new file has exactly one extra serialized credit, including its comma. Removing that contiguous byte string once reproduces the original raw bytes. No JSON reserialization was used to compare the remaining bytes. Kitimat's credit describes conditional bias correction. The three plain forecasts explicitly identify their uncorrected average.

| Place file | Main bytes | Branch bytes | Inserted bytes | SHA-256 of main and restored bytes |
| --- | ---: | ---: | ---: | --- |
| kitimat.json | 24,039 | 24,369 | 330 | `7f5d5778816ee193434bf697996be07d462184a2cb50d5e131685e65c0bceacb` |
| terrace.json | 6,449 | 6,758 | 309 | `868926977bbe882e346eaae98c168c6e4d4dc4b16839a492fa57fb48caad46b8` |
| lakelse-lake.json | 6,460 | 6,769 | 309 | `911e13e26ef0771f3ed4f0312ed1175cd8502cbb6b9d68e14a5b820d0d63b4d2` |
| mk-bay-marina.json | 6,461 | 6,770 | 309 | `0cb692d9c8b338df1c2c28b890953c23b7f7d9a0f7753845ed46af6fadd9665d` |

The other two published files, `places.json` and `backtest/kitimat.json`, matched directly. The two post-publish stores had identical path sets and bytes for all 2,738 files, including ledgers and logs. The observed Kitimat morning ledger row with weather fields was 3,119 bytes including newline. A two-slot day at that size is approximately 6.24 kB. [Updated schema notes](../JSON_SCHEMA.md) · [Publisher](../../backend/wxc/publish.py) · [Share-alike licence](https://creativecommons.org/licenses/by-sa/4.0/)

To reproduce from the repository root with the three local Git objects and the existing project Python environment:

```sh
set -eu
work=$(mktemp -d)
for rev in b2edfe0 7676519
do
    dest="$work/$rev"
    mkdir -p "$dest/data/store"
    git archive "$rev" backend config data/backtest | tar -x -C "$dest"
    git archive a7728c3 | tar -x -C "$dest/data/store"
    PLACE_CATALOGUE=1 .venv/bin/python - "$dest" <<'PY'
import runpy, sys
from pathlib import Path
from unittest.mock import patch

def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise PermissionError("Network disabled for replay")

sys.addaudithook(offline)
sys.argv = [str(Path(sys.argv[1]) / "backend/scripts/publish.py")]
with patch("time.time", return_value=1796056200):
    runpy.run_path(sys.argv[0], run_name="__main__")
PY
done
.venv/bin/python - "$work" <<'PY'
import hashlib, json, sys
from pathlib import Path

root = Path(sys.argv[1])
places = {"kitimat.json", "terrace.json", "lakelse-lake.json", "mk-bay-marina.json"}
def files(path):
    return {p.relative_to(path) for p in path.rglob("*") if p.is_file()}

for folder in ("public", "data/store"):
    a, b = (root / rev / folder for rev in ("b2edfe0", "7676519"))
    assert files(a) == files(b)
    if folder == "public":
        assert files(a) == {Path(f) for f in places | {"backtest/kitimat.json", "places.json"}}
    for path in sorted(files(a)):
        before, after = (d.joinpath(path).read_bytes() for d in (a, b))
        if folder == "public" and str(path) in places:
            old, new = (json.loads(raw)["credits"] for raw in (before, after))
            assert new[:-1] == old and new[-1]["licence"] == "CC BY-SA 4.0"
            extra = b"," + json.dumps(new[-1], separators=(",", ":")).encode()
            assert after.count(extra) == 1
            after = after.replace(extra, b"", 1)
            print(path, len(extra), hashlib.sha256(before).hexdigest())
        assert before == after, path
    print(folder, len(files(a)), "files verified")
PY
```

## Owner decisions before submission

1. Choose the seller and whether a public individual legal name is acceptable. Approve the neutral final bundle ID, rights holder, storefronts and two product marks. Obtain a clearance review if needed.
2. Confirm provider linkage and actual use of IP logs, Apple-report exports and private support retention. Approve identical disclosures in the manifest, Connect and both policy surfaces.
3. Choose the neutral policy/support host and private role contact. Publish completed pages, add the working in-app contact and privately supply the review contact fields.
4. Close #38/#45, resolve Radar and Beta surfaces, verify rights and attribution in both countries, then approve final copy, screenshots, pricing, localization and age/export answers.
5. In the owner's account, verify the signed archive's privacy report, actual bundle ID, permissions and version. Validate, upload, select the build, complete test coverage on the intended devices and submit when ready. [Apple submission steps](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-app/)

## Validation record

| Check | Observed result |
| --- | --- |
| Publisher tests | 29 passed with network disabled. The two pinned CLI replays and the reproduction block above passed the raw byte comparison. |
| Full backend suite | **413 passed, zero skips**. The ordinary project environment first ran 411 and skipped two optional HDF-packing tests. Both passed individually and in the complete rerun using an already cached compatible h5py module on the temporary Python path. No dependency was added. Network access was blocked in the Python processes. |
| Full Swift suite | **255 tests passed, zero failures or skips**, 270 executions including parameterized cases on iOS 27.2. One earlier run caught a test pinned to the previous privacy policy date. The affected suite and full suite passed after updating that expectation. The build reported an existing redundant test assertion warning in BetaFileTests. |
| Release builds | A clean simulator Release product and an unsigned generic iOS device archive passed the final artifact check. The two data types, purposes, provisional linkage, tracking flag and UserDefaults reason were present. The fixture hooks and preview/test payloads tested for were absent. Signing, upload validation and Apple review are outstanding. |
| Published named resources | A separate read-only check against GitHub Pages got HTTP 200 for the catalogue, all four named-place files and the backtest. The downloaded backtest SHA-256 matched the pointer in the live Kitimat file. Six GitHub Pages requests, zero Open-Meteo requests. Live files may change after this point. |
| Metadata and scope | English copy counts checked against UTF-8 or character limits as applicable. Relative document links checked locally. Only the authorized review branches were updated. No hosting, workflow, infrastructure, signing, team, bundle identifier, production data or App Store Connect changes. |

Swift ran on a clean simulator so a saved location from another installation could not cause a point request. Point-forecast tests construct URLs and decode local replies. This task did not exercise a live point forecast or request a fresh provider location log. The operator's public URLs, partner linkage, legal identity, final signed binary and post-#38 user experience remain release checks.
