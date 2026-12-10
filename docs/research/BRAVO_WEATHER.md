# Bravo Weather: what it is, how it compares, what to borrow

**Answer.** Bravo Weather is the closest app to ours in idea: it puts up to 12 weather models side by side and gives one blended number ("BravoCast"). Where it is strong is presentation: it makes the spread between models easy to see, and it alerts you when enough models agree. Where it is weak is our core: it publishes no method, no station scoring and no accuracy numbers, carries no official weather warnings, and tracks users. Five ideas are worth borrowing (ranked below); none needs us to reopen a locked decision.

Read 10 Dec 2026. Sources: a Gemini Deep Research report (owner, 10 Dec; kept outside the repo) checked by the lead against Bravo's own App Store pages (CA and US) and bravoweather.com. Facts marked *(report only)* were not rechecked; treat them with care. The developer is a sole trader in Australia; personal details are left out on purpose.

## What it is (checked against its own pages)

| | Bravo Weather | Source |
| --- | --- | --- |
| Platforms | iPhone, iPad, Mac (M1+, "Designed for iPad"), Android, web | App Store CA/US |
| Launched | Sep 2026; version 1.3.6 on 16 Nov 2026 | App Store version history |
| Models | "Up to 12 weather models, side by side". Named: ECMWF, GFS, ICON, GEM, JMA, UKMO, AIFS, AIGFS, ARPEGE, GRAPES (+ Australia's BOM *(report only)*) | bravoweather.com; App Store |
| Blended number | "BravoCast is Bravo's AI machine-learning weather model. It has learned from years of observed rainfall which forecast models to trust, where and when" | App Store |
| Method published? | No. No formula, no station scoring, no accuracy figures anywhere | App Store, site |
| Confidence | Home shows "the next ten days and how sure the forecast is"; Frost shows "overnight minimums and how many agree". Scale and formula not stated | App Store |
| Alerts | Your own rules: amount, "how many models must agree", how far ahead. "Bravo checks once a day", once per weather event; arrive about 6 am local | App Store |
| Official warnings | Not mentioned | App Store, site |
| Radar | Rainbow.ai (paid commercial API) | App Store |
| Data credit | "Weather data from ECMWF, NOAA, the Met Office and DWD. Radar data powered by Rainbow.ai." Open-Meteo no longer credited (it was at launch *(report only)*) | App Store, site |
| Price | Free: first 7 days of the model grid, no account. "Weather Nerd" yearly: CA$39 / US$29, 14 days free; unlocks days 8 to 16, extra models, map compare, all alerts | App Store CA/US |
| Privacy label | Data Used to Track You: Purchases, Identifiers. Linked to you: purchase history, email, user content, user and device ID | App Store |
| Widgets | Home Screen and Lock Screen: rain totals and every model's number | App Store |
| Apple Watch | None listed | App Store |
| Ratings | CA 4.2 (15 ratings); US 4.8 (36 ratings) | App Store, read 10 Dec |

Other screens *(report only)*: Map with up to 10 models and side-by-side compare of 2 or 4, Rain/Temp/Wind/Snow/Frost grids, Humidity, UV, Tides, Swell (Australia only), Sun, Moon, Space (aurora, Kp), "The Big Picture" plain-English regional briefing, share-as-picture, 43 languages. Small binaries and same-day web/iOS/Android releases suggest a web-wrapped app *(report, inferred)*.

## Side by side with Weather Consensus

| | Bravo | Weather Consensus |
| --- | --- | --- |
| Blend | Undisclosed "AI" weighting, trained on rainfall | Per place, per lead day, per variable: 30-day habit fix, weights from inverse 60-day squared error, 2% floor, 35% cap (`docs/ALGORITHM.md`) |
| Truth | Not stated | ECCC station observations, scored nightly |
| Certainty | "How sure" with no stated meaning | Chance the high lands within 2 °C (3.6 °F) of our number, shown as a ring and 10 dots |
| Models | 10 to 12 global | 9 in the deterministic pool (ECMWF IFS, AIFS, GFS, GEM, ICON, UKMO, JMA, GRAPES, Météo-France) plus the 1991 to 2020 normal for days 8 to 14; AIGFS a candidate (`config/sources.json`) |
| Warnings | None | ECCC warnings in the app, by push (CloudKit) |
| Alerts | Once a day, model-agreement rules | Push on warning start, upgrade, end; forecast-change alerts not yet built |
| Privacy | Tracks (Purchases, Identifiers) | No ads, no tracking, no account |
| Price | CA$39 a year | Free, $0 hosting |
| Reach | Worldwide | Four BC places plus search |

## Ideas worth borrowing (ranked)

1. **Show the spread on the rain number.** Their ad draws each model's rain total as a tick on a rain gauge beside the blended number. Our Consensus tab already has every source's value per day; a per-day rain gauge (or strip) with one tick per source, coloured like the source bar, would show agreement at a glance. App only. Small.
2. **Agreement alerts.** "Tell me when most sources say 10 mm or more in the next 3 days" (or frost, or snow). Fits our planned forecast-change alerts. Backend and push; measure how often it would fire first (the open to-do on alert frequency).
3. **Frost line.** Overnight low with how many sources agree it goes below 0 °C (32 °F), or a set threshold. Useful for gardens and roads in Kitimat and Terrace. App only if per-source lows are already published.
4. **Fresh snow by day.** A day-by-day snowfall row (cm and in) on the Weather or Consensus tab. Our published data already separates snow for the tiles; check the daily totals. App mostly.
5. **Share as picture.** One button that renders the Consensus card or the 14-day list as an image for Messages. App only. Small.

Worth a look later:
- **The worked example on their "How it works" page** (seven models at 18 to 22 mm agree; seven models from 0 to 40 mm average the same but do not). A one-screen version would make "How Consensus works" clearer. Docs and app text.
- **A plain-English "big picture" line** for the region. Only if it can be built from data with fixed rules; no paid language model, no invented claims.

Not worth copying: an undisclosed "AI" label, a paywall, tracking, a once-a-day alert check (our warnings are hourly), and a web-wrapped app.

## Where we lead, to say plainly in the App Store text later

- Every source is scored against Environment Canada stations at your place, and the weights follow that record. Bravo publishes no scoring.
- Certainty has a stated meaning, and every accuracy number in the app comes from a script in this repo.
- Official ECCC warnings, pushed when they start, upgrade and end.
- No ads, no tracking, no account, free.

## Open questions

- Whether Bravo still uses Open-Meteo behind the scenes (the credit was dropped in October). Not knowable from outside; not our concern beyond noting it.
- Exact model list and free/paid split change often; recheck before quoting anything in public.
