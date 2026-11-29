# 31 and 32. Place search, current location and Follow me

The iOS feature is off by default. Open Settings, then Places, and enable **Place search and location**. The Places tab searches the downloaded catalogue as you type. Submitting a town to Apple Maps runs a native locality search. A named catalogue match opens its published file. Other towns and current-location forecasts use Open-Meteo directly.

## Provider decision

On 29 November 2026 the free endpoint's terms expressly allowed this private or nonprofit app without subscriptions or advertising. The service applies limits to both applications and IP addresses. A new phone does not guarantee another application quota. A commercial release or demand beyond the free limits requires a fresh service decision. The app credits Open-Meteo and identifies the averaging of its data. [Provider terms and privacy](https://open-meteo.com/en/terms) · [Rate limits](https://open-meteo.com/en/pricing) · [Attribution](https://open-meteo.com/en/licence)

## What the phone does

- The published catalogue and named forecast files use the existing GitHub Pages endpoint. The app saves the last valid index. Kitimat is the initial choice on a new install. A saved or downloaded forecast with a mismatched place ID is rejected.
- A town search sends the submitted text to MapKit. The app supplies no device fix with the query. Choosing a town or a named place turns off Follow me. [MapKit search requests](https://developer.apple.com/documentation/mapkit/mklocalsearch/request) · [Apple Maps privacy](https://www.apple.com/legal/privacy/data/en/apple-maps/)
- **Use current location** asks for When In Use permission and a single fix. Approximate access works. **Follow me** obtains a fix on activation and when returning from background. Background entry cancels a pending fix. Foreground refresh preserves the selected tab. The built app defaults to reduced accuracy and has no Always purpose string or background location mode. [When In Use](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestwheninuseauthorization()) · [One-shot location](https://developer.apple.com/documentation/corelocation/cllocationmanager/requestlocation()) · [Reduced accuracy](https://developer.apple.com/documentation/corelocation/claccuracyauthorization/reducedaccuracy)
- Before saving or sending a point, the app rounds latitude to hundredths of a degree and adjusts the longitude spacing for latitude. The request contains only the grid coordinates, model list, forecast fields, horizon and timezone setting. The last selected area replaces the preceding selection on the phone. The direct forecast uses an ephemeral session and stays in memory.
- One request retrieves 15 local dates from nine deterministic models. The app shows the next 14 days from tomorrow. Each high, low and precipitation total averages the available values independently. Missing values contribute neither zero nor weight. The model-only screens say “local track record unavailable” and omit Certainty. [Forecast API](https://open-meteo.com/en/docs)
- The Kitimat forecast and About retain the required source line, “1991 to 2020 average from Environment Canada station records, Kitimat Townsite”. Both strings have exact-match tests after Xcode string extraction.

## App Store privacy answers for owner review

These answers describe the feature-enabled binary. The updated in-app privacy page names each recipient and explains the settings, transmissions and retention. Use the same terms at the publicly accessible privacy-policy URL before App Store submission. [Apple privacy questionnaire](https://developer.apple.com/app-store/app-privacy-details/)

| Item | Proposed answer | Basis |
| --- | --- | --- |
| Data collected | Yes | The free forecast provider may retain grid coordinates and IP addresses in troubleshooting logs for up to 90 days. GitHub Pages retains IP addresses for security. |
| Coarse Location | Yes, App Functionality. No tracking. Proposed as unlinked. | The app transmits two-decimal grid coordinates. Open-Meteo states its free API technical data is unlinked to user identities. |
| Precise Location | No | A higher-accuracy fix, if supplied by the OS, is reduced before storage or transmission. |
| Other Diagnostic Data | Yes, App Functionality. No tracking. | This covers retained technical request information used for troubleshooting, service maintenance and abuse prevention. For the GitHub portion, use the conservative linked answer until the host's treatment of retained IP addresses under Apple's identity definition is confirmed. |
| Search History, user or device IDs, contact information, advertising and tracking | No for the implemented forecast flows | The app keeps no query history and has no account, analytics SDK, ad identifier or ad partner. Only Apple processes submitted MapKit search text. Apple-managed diagnostics are described in the policy. Review any developer collection through Apple services for the actual release. |

Apple bases IP disclosure on its use and distinguishes data held only by Apple from data collected by the developer or a partner. The provider's stated retention and the host's security logging informed these proposals. The release owner has the final questionnaire and public policy decision. [Apple disclosure guidance](https://developer.apple.com/app-store/app-privacy-details/) · [Open-Meteo privacy](https://open-meteo.com/en/terms) · [GitHub Pages logging](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages#data-collection)

## Validation and call ledger

All 248 Swift tests passed in 37 suites on the iOS 27.2 simulator, with 263 executions including parameterized cases, zero failures and zero skips. The new tests cover coordinate precision in the outgoing URL, per-field averaging with missing values, saved selection and mismatched-place rejection. The built Info.plist contained the When In Use purpose and the reduced-accuracy default. Both Kitimat normals assertions passed after string extraction.

A separate simulator used the actual four-place index and forecast files from the Step 2 CLI preview in its local cache. The deployed site still lacks those new files. Live MapKit returned Prince Rupert, and direct weather requests returned data for the town and a simulated current location. A repeat UI test exposed a foreground fix that could pull the user off the Places tab. The corrected build navigates only after a user-initiated fix. The final UI flow passed catalogue selection, town search, both direct forecasts, background and foreground entry, and disabling Follow me. Testing used simulators only.

The five reviewed PNGs are in the local, Git-ignored directory `ios/screenshots/31-32-location/`. They show the four places, the Terrace forecast, a town search, the town forecast and the current-location forecast.

| Open-Meteo traffic from this Mac | Successful requests | Weighted units |
| --- | ---: | ---: |
| Live request validating the phone's forecast fields and billing | 1 | 2.892857 measured |
| Two simulator review runs with charge-header logging in the isolated test build | 6 | 17.357142 measured |
| First simulator flow, two HTTP 200 responses with the same request shape | 2 | 5.785714 estimated |
| Step 3 total | 9 | 26.035713 estimated, including 20.249999 measured |

The six instrumented responses each reported `X-RateLimit-Cost: 2.892857`. The first two simulator responses were confirmed in the network log, which did not retain their billing headers. Across all three steps the research ledger is approximately 2,144.51 weighted units. This count excludes the comparison production night, GitHub file requests and Apple Maps searches.

## Audit (Claude Code, 29 November 2026)

- Rebased onto main after steps 14 and 30 merged; no conflicts. Today's app fixes ("Rain and snow", plain rain cloud, "station records") are intact.
- Built Info.plist: When In Use text only, `NSLocationDefaultAccuracyReduced` true, no Always text, no background modes. Location fixes use `requestLocation` (one fix) and are cancelled on entering the background.
- Open-Meteo terms checked 29 Nov 2026: free use allowed for private or non-profit apps without subscriptions or advertising; troubleshooting logs can hold coordinates and are deleted after 90 days; not linked to user identities. The privacy page matches.
- Fixes: Beta pill on the Settings toggle, Find a place and the model-average card (the app's rule: a Beta pill on each new part); "Local track record unavailable." in sentence case on screen (the published file keeps its lowercase value); a dry day reads "Dry", not "Precipitation Dry"; `#Preview`s for search, current location, and Terrace with no station check, from real files (`PreviewContent/preview-terrace-2026-11-29T1948Z.json`, published from a scratch store; `preview-point-prince-rupert-2026-11-29.json`, one phone-shaped reply).
- Xcode previews could not launch on this Mac (preview simulator dyld error); the three cases were checked live in the iOS 27.2 simulator instead: Apple Maps search, model average with no Certainty, the permission prompt, current location, and Follow me picking up a new area after returning from the background.
- All 248 Swift tests (263 runs) pass.
