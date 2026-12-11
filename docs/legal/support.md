# Weather Consensus Support

> Draft for owner review before publishing.

## What Weather Consensus is

Weather Consensus is an iPhone and Mac weather app by [SELLER NAME] that brings multiple public weather forecast models together into one clear outlook. It has no ads, no tracking, and no account. Starting published places are Kitimat, Terrace, Lakelse Lake, and MK Bay Marina in British Columbia, with a dedicated Marine tab for Douglas Channel and optional town search and approximate location forecasts on iPhone.

## How forecasts and Certainty work

For published places with a local weather station, Weather Consensus gathers the latest runs from multiple deterministic weather models, subtracts each model's average error over the last 30 days (its habit fix), and weights each model by how closely it matched local station records over the last 60 days, with guardrails so no single model takes over or drops out completely. From day 8 onward, the 1991 to 2020 local climate normal joins as one more source so the forecast leans smoothly toward seasonal norms as models lose skill further out. For places without a local station record, or for searched towns and current-location points on iPhone, the app shows an equal-weight average of the available models instead.

Certainty is the estimated chance that the day's high temperature will land within 2 °C (3.6 °F) of the Consensus high, shown as a ring and 10 dots. It is calculated from how close the Consensus has recently been at that lead day, adjusted for how much the models agree or disagree today. Certainty is grouped into three tiers: High (75% and up), Medium (50 to 74%), and Low (under 50%). Places without a local station record leave the Certainty ring empty.

## Common questions

### Why does a number differ from another weather app?

Most weather apps show a single forecast model or an undisclosed mix of models and may use different station readings, elevation adjustments, or day boundaries. Other apps pick a model. We make them compete: Adaptive Consensus™ puts the world's leading forecast models head to head, corrects each model's recent local bias where station records exist, and computes daily highs, lows, and precipitation on the Environment and Climate Change Canada climate day (06:00 UTC to 06:00 UTC). Tap any day on the Weather tab or open the Consensus tab to see which models contributed and how much weight each one received.

### What does "Beta" mean?

Features marked **Beta** (such as the hour-by-hour forecast, 3-hour blocks, day conditions, hourly model agreement percentages, model estimates at places without a station, and place search/location) are still being evaluated and have not yet completed historical station verification. Weather Consensus makes no accuracy claim for Beta values, and they may change as testing continues.

### Can I rely on warning notifications?

Warning notifications are best effort. They travel through iCloud and Apple's push service and can arrive late or not at all. No notification does not mean no warning. Environment and Climate Change Canada (ECCC) is the official source: check weather.gc.ca before you go out, and follow local emergency services in an emergency.

### How do I change units?

- **On iPhone:** Tap the menu button on the Weather tab to open **Settings**, then choose your units under **Units** (Temperature: °C or °F; Rain: mm or in; Wind: km/h or mph; Pressure: kPa or inHg).
- **On Mac:** Open **Weather Consensus > Settings** (Command-Comma) and select your units under **Units**.

Certainty always measures the chance that the day's high lands within 2 °C (3.6 °F) of the Consensus high and displays that band in your chosen temperature unit.

### How do places work?

Open the **Places** tab on iPhone (or the sidebar on Mac) to switch between published places (Kitimat, Terrace, Lakelse Lake, and MK Bay Marina). Published places with a local station record show weighted Consensus forecasts and Certainty; published places without a local station record show a plain model average with empty Certainty rings. On iPhone, when **Place search and location** is turned on in Settings, you can also search for other towns via Apple Maps or use your approximate current location (**Use current location** or **Follow me**) to view a model average without Certainty.

### What does "Updated X hours ago" mean?

For published places, "Updated X hours ago" (or "Updated less than an hour ago") counts from when the backend last received new model forecast data, not simply when your device last checked the file. If data is more than 6 hours old, the app notes that it is waiting for newer data and will load it automatically when ready. You can pull down on the Weather tab to refresh manually, and published places remain readable offline using the last saved forecast.

For searched towns or current-location points on iPhone, the header says "Fetched X hours ago · model run time unknown" because Open-Meteo's point forecast response does not report when each model run started.

## How to report a problem

Email [SELLER NAME] at **[CONTACT EMAIL]**.

To help us investigate quickly, please include:

1. Your device and OS version (iPhone or Mac).
2. The app version and build number (shown at the bottom of **Settings** or in **About Weather Consensus**).
3. The place you were viewing, which screen you opened, what you expected, and what happened.

Please do not include personal information or precise location coordinates in your message.

## Data sources and credits

Weather Consensus uses public weather model data delivered by Open-Meteo.com (CC BY 4.0, with UK Met Office data under CC BY-SA 4.0), weather observations, alerts, and climate normals from Environment and Climate Change Canada, and nearby air monitoring station data from the Government of British Columbia (Open Government Licence - British Columbia).

For the complete list of forecast agencies, weather stations, and licence statements for the place on screen, open the **Data and credits** screen in the app:

- **On iPhone:** Weather tab > menu button > **Settings** > **Licences and credits** > **Data and credits** (you can also tap **Adaptive Consensus™** in the footer, or open **About Weather Consensus** > **Data and credits**).
- **On Mac:** **Weather Consensus > Settings** > **Licences and credits** > **Data and credits**.

The same **Licences and credits** section also links to **Acknowledgements** (including the Inter font licence) and the in-app **Privacy policy**.
