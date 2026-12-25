// Pure renderers for Settings, About, FAQ, Privacy, Licences & credits,
// Acknowledgements and the Inter SIL OFL licence.
// Mirrors ios/MacApp/MacSettings.swift, SettingsScreen.swift, SettingsCards.swift,
// SettingsParts.swift, AboutScreen.swift, FAQScreen.swift and PrivacyScreen.swift.

import { brandCirclesSvg, uiIcon } from "../icons/weather-icons.js";
import { normalizeSettings, unitsFromSettings } from "./settings.js";
import { NBSP, MISSING, certaintyBand, formatAlertTime } from "./format.js";
import { renderSkyLayerSvg } from "./sky.js";
import { esc, renderFeedbackButton, safeCreditUrl } from "./render.js";

export const ABOUT_URLS = Object.freeze({
  openMeteo: "https://open-meteo.com/",
  ccBy: "https://creativecommons.org/licenses/by/4.0/",
  ccBySA: "https://creativecommons.org/licenses/by-sa/4.0/",
  ecccLicence: "https://eccc-msc.github.io/open-data/licence/readme_en/",
  oglCanada: "https://open.canada.ca/en/open-government-licence-canada",
  oglBC: "https://www2.gov.bc.ca/gov/content/data/policy-standards/open-data/open-government-licence-bc",
  githubPrivacy: "https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement",
  githubPagesData: "https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages#data-collection",
});

const AGENCY_BY_ID = [
  ["gem_seamless", "Environment and Climate Change Canada"],
  ["ecmwf_ifs", "ECMWF"],
  ["ecmwf_aifs025_single", "ECMWF"],
  ["gfs_seamless", "NOAA"],
  ["icon_seamless", "DWD"],
  ["ukmo_seamless", "UK Met Office"],
  ["jma_seamless", "JMA"],
  ["cma_grapes_global", "CMA"],
  ["meteofrance_seamless", "Météo-France"],
];

export function agenciesText(forecast) {
  if (!forecast?.sources?.length) return null;
  const ids = new Set(forecast.sources.map((s) => s.id));
  const names = [];
  for (const [id, agency] of AGENCY_BY_ID) {
    if (ids.has(id) && !names.includes(agency)) names.push(agency);
  }
  const known = new Set([...AGENCY_BY_ID.map(([id]) => id), "normal"]);
  for (const s of forecast.sources) {
    if (!known.has(s.id) && !names.includes(s.label)) names.push(s.label);
  }
  if (!names.length) return null;
  if (names.length === 1) return names[0];
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

export function sourcesValueText(forecast) {
  if (!forecast) return MISSING;
  const models = forecast.modelIDs.length;
  const hasNormal = forecast.sources.some((s) => s.id === "normal");
  if (models === 1) return hasNormal ? "1 model and the normal" : "1 model";
  return hasNormal ? `${models} models and the normal` : `${models} models`;
}

export function normalsSourceText(normals) {
  const years =
    normals?.years?.length === 2 ? `${normals.years[0]} to ${normals.years[1]}` : "1991 to 2020";
  if (normals?.stationName) {
    return `${years} average from Environment Canada station records, ${normals.stationName}`;
  }
  return `${years} average from Environment Canada station records`;
}

// MARK: FAQ data (exact English wording from FAQScreen.swift)

export const FAQ_GROUPS = [
  {
    id: "forecast",
    title: "The forecast",
    items: [
      {
        id: "different",
        question: "How is this different from other weather apps?",
        answer:
          "Adaptive Consensus compares several leading forecast models. Where we have local station records, it corrects and weighs each one by how it has done there. Everywhere else, every model counts the same.",
      },
      {
        id: "certainty",
        question: "What is Certainty?",
        answer: `The chance that the day's high lands within 2${NBSP}°C (3.6${NBSP}°F) of our number, shown as a ring and 10 dots. High is 75% and up, Medium 50 to 74%, Low under 50%. It never shows 100%, because no forecast is a sure thing.`,
      },
      {
        id: "empty-ring",
        question: "Why is the Certainty ring empty at some places?",
        answer:
          "Certainty needs a record of how our forecast did against a local station. Places without one, including searched towns and your current location, show a plain average of the models with no Certainty.",
      },
      {
        id: "weights",
        question: "How do you decide which forecasts count more?",
        answer:
          "Each source's usual error over the last 30 days is taken out first (its habit). Then each source is weighted by how close it came over the last 60 days. No source drops below 2% or goes above 35%, so one model never takes over.",
      },
      {
        id: "normal",
        question: "Why does the forecast lean toward normal after a week?",
        answer:
          "From day 8, the 1991 to 2020 normal for the date joins as one more source. Models lose skill further out, and the normal keeps the far days sensible.",
      },
      {
        id: "accuracy",
        question: "How accurate is it?",
        answer:
          'See "Tested on real Kitimat weather" on the Consensus tab. Every number there comes from our published test against station records, not from a guess.',
        action: "consensus",
      },
    ],
  },
  {
    id: "warnings",
    title: "Warnings",
    items: [
      {
        id: "warning-source",
        question: "Where do warnings come from?",
        answer: "Environment and Climate Change Canada (ECCC) for our listed places in Canada, and the US National Weather Service for places in the United States. We show them as issued. Other places say that warnings are not covered yet.",
      },
      {
        id: "warning-reliability",
        question: "Can I rely on warning notifications?",
        answer:
          "Notifications can arrive late or not at all. No notification does not mean no warning. ECCC is the official source: check weather.gc.ca before you go out.",
      },
      {
        id: "warning-setup",
        question: "How do I get warning notifications?",
        answer:
          "Warning notifications are available in the app. This website shows warnings on the Weather tab.",
      },
    ],
  },
  {
    id: "places-widgets-units",
    title: "Places, widgets and units",
    items: [
      {
        id: "add-place",
        question: "How do I add a place?",
        answer:
          "Search for a town under Places, or use your current location. Turn on Place search and location in Settings first if it is off.",
      },
      {
        id: "widget-behind",
        question: "Why is my widget behind?",
        answer:
          "Widgets are available in the app. The operating system decides how often they refresh. Opening the app updates them. A widget shows Stale when its data is old.",
      },
      {
        id: "change-units",
        question: "How do I change units?",
        answer: "Settings, under Units: °C or °F, mm or in, km/h or mph, kPa or inHg.",
      },
    ],
  },
  {
    id: "marine",
    title: "Marine",
    items: [
      {
        id: "marine-navigate",
        question: "Can I use Marine to navigate?",
        answer: "No. Marine is for trip planning only. Use official charts, forecasts and warnings on the water.",
      },
    ],
  },
  {
    id: "privacy-data",
    title: "Privacy and data",
    items: [
      {
        id: "tracking",
        question: "Do you track me?",
        answer: "No ads, no tracking, no account. Your places stay in this browser.",
        action: "privacy",
      },
      {
        id: "location-sent",
        question: "Is my location sent anywhere?",
        answer:
          "Only if you use current location or search. The website then asks Open-Meteo for the forecast at a point rounded to about 1 km (0.6 mi), and town search goes to Open-Meteo's place search. Station readings come from Environment and Climate Change Canada. Nothing is sent to us.",
        action: "privacy",
      },
      {
        id: "data-source",
        question: "Where does the data come from?",
        answer:
          "Forecast models from national weather agencies, delivered by Open-Meteo.com. Station readings, warnings and normals from Environment and Climate Change Canada, and nearby station data from the Government of British Columbia. See Data and credits for every source and licence.",
        action: "credits",
      },
    ],
  },
];

export function filterFaqGroups(query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) return FAQ_GROUPS;
  return FAQ_GROUPS.map((g) => ({
    ...g,
    items: g.items.filter(
      (i) => i.question.toLowerCase().includes(q) || i.answer.toLowerCase().includes(q)
    ),
  })).filter((g) => g.items.length > 0);
}

// MARK: Web Privacy Policy (adapted honestly for the web)

export const WEB_PRIVACY_SECTIONS = [
  {
    title: "In short",
    paragraphs: [
      "We run no server that receives your personal information. Some features send limited data to the providers listed below. There are no accounts, ads, cookies, analytics or tracking. This website asks for your location only when you click Use current location or turn on Follow me. Your exact position stays in your browser.",
      "Feedback you choose to send goes to the developer through Google Forms with your answers, optional first name, place, page, screen size, browser and time. No feedback is sent unless you press Send feedback. We keep it for 12 months.",
    ],
    links: [],
  },
  {
    title: "In this browser",
    paragraphs: [
      "Cedar Sky uses local storage for your settings, selected and saved places, Follow me preference, station list and cached forecasts for rounded areas. Older unstarred areas are deleted when a newer one is saved. Clearing site data in your browser removes it.",
    ],
    links: [],
  },
  {
    title: "Search and current location",
    paragraphs: [
      "Typing filters the places list in this browser. Pressing Return or choosing Search Open-Meteo sends your search to Open-Meteo.",
      "For a town outside the catalogue or your current location, Open-Meteo receives a grid point rounded to about 1 km (0.6 mi), hourly weather fields (temperature, precipitation, cloud, snowfall, humidity, wind speed and direction), model names and dates, and the site checks when each model last ran. Open-Meteo logs can hold coordinates and are deleted after 90 days. The browser finds the nearest station and requests readings from Environment and Climate Change Canada by station ID.",
      "For a place in the United States, the US National Weather Service (api.weather.gov) receives the place's point, rounded to about 1 km (0.6 mi) for searches and your location, to return its warnings.",
      "Follow me checks your location when you return to the website, at most once every 15 minutes. Switch Follow me off under Places to stop new fixes.",
    ],
    links: [{ title: "Open-Meteo privacy", url: "https://open-meteo.com/en/terms" }],
  },
  {
    title: "What this site fetches",
    paragraphs: [
      "Forecast files, test results, the BC weather station list and marine files are fetched from this GitHub Pages site. No third-party scripts, fonts, images or trackers are loaded.",
      "GitHub hosts these files and, like any web host, may keep standard server logs. GitHub says that when a GitHub Pages site is visited, the visitor's IP address is logged and stored for security purposes. GitHub does not specify a fixed retention period for these logs.",
    ],
    links: [
      { title: "GitHub Privacy Statement", url: ABOUT_URLS.githubPrivacy },
      { title: "GitHub Pages: data collection", url: ABOUT_URLS.githubPagesData },
    ],
  },
  {
    title: "External links",
    paragraphs: [
      "Opening an alert, tide, credit or policy link sends your browser to that site. The site receives the web request and handles it under its own policy.",
    ],
    links: [],
  },
  {
    title: "Contact",
    paragraphs: [
      "This is a test version. The operator and a contact email will be listed here before release.",
      "To withdraw consent, turn off the feature or revoke permission. Providers listed here may process data outside Canada. This site is not directed to children. We will post changes here with a new date.",
    ],
    links: [],
  },
];

// MARK: Shared UI helpers

const CHIP_COLORS = {
  blue: { fill: "#E4EEFB", ink: "#174EA8" },
  green: { fill: "#E2F6EF", ink: "#157A55" },
  orange: { fill: "#FFE8DC", ink: "#B04A12" },
  violet: { fill: "#ECE8FB", ink: "#5B3FC4" },
  sky: { fill: "#E0F1FF", ink: "#1F6FC0" },
  grey: { fill: "#EEF3FA", ink: "#0A2A2B" },
  brandYellow: { fill: "#FFC531", ink: "#0A2A2B" },
  brandCoral: { fill: "#FF6B6B", ink: "#0A2A2B" },
  brandCyan: { fill: "#3FC8F0", ink: "#0A2A2B" },
};

function renderChip(iconName, colorKey, customSvg = null) {
  const c = CHIP_COLORS[colorKey] || CHIP_COLORS.blue;
  return `<span class="set-chip" style="background:${c.fill};color:${c.ink}" aria-hidden="true">${customSvg || uiIcon(iconName, 17)}</span>`;
}

function renderCardLink(title, url) {
  return `<a class="set-card-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">
    <span>${esc(title)}</span> ${uiIcon("external", 12)}
  </a>`;
}

function renderUnitSegments(title, settingKey, options, selected) {
  return `<div class="unit-seg-row">
    <span class="unit-seg-title">${esc(title)}</span>
    <div class="unit-seg-track" role="group" aria-label="${esc(title)}">
      ${options
        .map((opt) => {
          const active = opt.value === selected;
          return `<button type="button" class="unit-seg-btn${active ? " is-active" : ""}" data-action="set-setting" data-key="${settingKey}" data-val="${opt.value}" aria-label="${esc(`${title}, ${opt.spoken}`)}" aria-pressed="${active ? "true" : "false"}">${esc(opt.short)}</button>`;
        })
        .join("")}
    </div>
  </div>`;
}

let appMarkSequence = 0;

function renderAppMarkSvg(size) {
  const id = `about-mark-${++appMarkSequence}`;
  return `<svg width="${size}" height="${size}" viewBox="0 0 1024 1024" aria-hidden="true" class="about-app-mark">
    <defs>
      <clipPath id="${id}-clip"><rect width="1024" height="1024" rx="224"/></clipPath>
      <linearGradient id="${id}-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#16479E"/><stop offset="100%" stop-color="#050E24"/></linearGradient>
    </defs>
    <g clip-path="url(#${id}-clip)">
      <rect width="1024" height="1024" fill="url(#${id}-sky)"/>
      <g style="isolation: isolate">
        <path d="M372 232C385 412 452 555 502 535C476 637 443 613 424 555C447 735 517 838 606 817C559 920 501 896 466 838C499 1018 577 1109 702 1089C636 1191 554 1167 504 1109L412 1103L423 1200L321 1200L332 1103L240 1109C190 1167 108 1191 42 1089C167 1109 245 1018 278 838C243 896 185 920 138 817C227 838 297 735 320 555C301 613 268 637 242 535C292 555 359 412 372 232Z" fill="#4C9BF5" style="mix-blend-mode: screen"/>
        <path d="M652 232C665 412 732 555 782 535C756 637 723 613 704 555C727 735 797 838 886 817C839 920 781 896 746 838C779 1018 857 1109 982 1089C916 1191 834 1167 784 1109L692 1103L703 1200L601 1200L612 1103L520 1109C470 1167 388 1191 322 1089C447 1109 525 1018 558 838C523 896 465 920 418 817C507 838 577 735 600 555C581 613 548 637 522 535C572 555 639 412 652 232Z" fill="#38C6EE" style="mix-blend-mode: screen"/>
        <path d="M512 112C525 314 592 475 642 452C616 567 583 540 564 475C587 677 657 793 746 770C699 885 641 858 606 793C639 995 717 1098 842 1075C776 1190 694 1163 644 1098L552 1091L563 1200L461 1200L472 1091L380 1098C330 1163 248 1190 182 1075C307 1098 385 995 418 793C383 858 325 885 278 770C367 793 437 677 460 475C441 540 408 567 382 452C432 475 499 314 512 112Z" fill="#2F6DF0" style="mix-blend-mode: screen"/>
      </g>
    </g>
  </svg>`;
}

function renderLastErrorNote(state) {
  const err = state?.lastError;
  if (!err) return "";
  const msg = typeof err === "string" ? err : err.message;
  if (!msg) return "";
  const tz = state.forecast?.place?.timeZone || "UTC";
  const now = state.now instanceof Date ? state.now : new Date();
  const at = err?.at instanceof Date && Number.isFinite(err.at.getTime())
    ? ` (${formatAlertTime(err.at, now, tz)})`
    : "";
  return `<div class="set-error-note">Last error: ${esc(msg)}${esc(at)}</div>`;
}

// MARK: Settings Root

function renderSettingsRoot(state) {
  const settings = normalizeSettings(state.settings);
  const units = unitsFromSettings(settings);
  const forecast = state.forecast;

  return `<div class="set-columns">
    <div class="set-col">
      <button type="button" class="set-brand-card" data-action="nav-settings" data-page="about">
        <img src="./brand/app-icon.svg" width="36" height="36" alt="" class="header-mark set-brand-mark">
        <div class="set-brand-copy">
          <div class="set-brand-name">Cedar Sky</div>
          <div class="set-brand-tag">The forecast that keeps score.</div>
        </div>
        <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
      </button>

      <section class="set-section-card">
        <div class="set-section-head">PLACES</div>
        <button type="button" class="set-row" data-action="open-places-from-settings">
          ${renderChip("pin-circle", "blue")}
          <div class="set-row-copy">
            <div class="set-row-title">${esc(forecast?.place.name ?? "Places")}</div>
            ${forecast ? `<div class="set-row-sub">${!forecast.place.consensusOnly && forecast.place.truthStation ? "Station-checked" : "Consensus only"}</div>` : ""}
          </div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <label class="set-places-toggle">
          Place search and location
          <input type="checkbox" class="set-switch" data-action="toggle-places" ${settings.expandedPlaces ? "checked" : ""}>
        </label>
      </section>

      <section class="set-section-card">
        <div class="set-section-head">UNITS</div>
        ${renderUnitSegments("Temperature", "temperatureUnit", [
          { value: "celsius", short: "°C", spoken: "Celsius" },
          { value: "fahrenheit", short: "°F", spoken: "Fahrenheit" },
        ], settings.temperatureUnit)}
        <div class="row-divider"></div>
        ${renderUnitSegments("Rain", "rainUnit", [
          { value: "millimetres", short: "mm", spoken: "millimetres" },
          { value: "inches", short: "in", spoken: "inches" },
        ], settings.rainUnit)}
        <div class="row-divider"></div>
        ${renderUnitSegments("Wind", "windUnit", [
          { value: "kilometresPerHour", short: "km/h", spoken: "kilometres per hour" },
          { value: "milesPerHour", short: "mph", spoken: "miles per hour" },
        ], settings.windUnit)}
        <div class="row-divider"></div>
        ${renderUnitSegments("Pressure", "pressureUnit", [
          { value: "kilopascals", short: "kPa", spoken: "kilopascals" },
          { value: "inchesOfMercury", short: "inHg", spoken: "inches of mercury" },
        ], settings.pressureUnit)}
        <div class="row-divider"></div>
        <p class="set-footnote">Certainty means the chance the high lands within ${esc(certaintyBand(units.temperature))} of our number.</p>
      </section>

      <section class="set-section-card">
        <div class="set-section-head">LOOK AND FEEL</div>
        <label class="set-toggle-row">
          ${renderChip("weather-tab", "sky")}
          <div class="set-row-copy">
            <div class="set-row-title">Living sky</div>
            <div class="set-row-sub">On: the background follows the time of day at the place. Off: a calm, fixed sky.</div>
          </div>
          <input type="checkbox" class="set-switch" data-action="toggle-living-sky" ${settings.livingSky ? "checked" : ""}>
        </label>
      </section>
    </div>

    <div class="set-col">
      <section class="set-section-card">
        <div class="set-section-head">CONSENSUS</div>
        <button type="button" class="set-row" data-action="open-consensus-from-settings">
          ${renderChip("", "grey", brandCirclesSvg(17))}
          <div class="set-row-copy"><div class="set-row-title">How Consensus works</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <button type="button" class="set-row" data-action="open-consensus-from-settings">
          ${renderChip("chart-bar", "green")}
          <div class="set-row-copy">
            <div class="set-row-title">Sources</div>
            <div class="set-row-sub">${esc(sourcesValueText(forecast))}</div>
          </div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
      </section>

      <section class="set-section-card">
        <div class="set-section-head">ABOUT</div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="faq">
          ${renderChip("help", "blue")}
          <div class="set-row-copy"><div class="set-row-title">Questions and answers</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="about">
          ${renderChip("info", "blue")}
          <div class="set-row-copy"><div class="set-row-title">About Cedar Sky</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <div class="set-row is-static">
          ${renderChip("shield", "green")}
          <div class="set-row-copy">
            <div class="set-row-title">No ads, no tracking, no account</div>
            <div class="set-row-sub">Your places stay in this browser</div>
          </div>
        </div>
      </section>

      <section class="set-section-card">
        <div class="set-section-head">LICENCES AND CREDITS</div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="credits">
          ${renderChip("weather-tab", "blue")}
          <div class="set-row-copy">
            <div class="set-row-title">Data and credits</div>
            <div class="set-row-sub">Forecast sources, stations and their licences</div>
          </div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="acknowledgements">
          ${renderChip("book", "violet")}
          <div class="set-row-copy"><div class="set-row-title">Acknowledgements</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="privacy">
          ${renderChip("hand", "green")}
          <div class="set-row-copy"><div class="set-row-title">Privacy policy</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
      </section>

      ${renderFeedbackButton()}
      <div class="set-sky-note">Cedar Sky · Web</div>
      ${renderLastErrorNote(state)}
    </div>
  </div>`;
}

// MARK: About

function renderAboutScreen(state) {
  const modelCount = state.forecast?.modelIDs?.length ?? 0;
  const gatherSub = modelCount === 1 ? "1 forecast" : modelCount > 1 ? `${modelCount} forecasts` : "Many forecasts";

  return `<div class="set-columns">
    <div class="set-col">
      <div class="about-hero">
        <svg class="about-ridges" viewBox="0 694 1024 330" preserveAspectRatio="none" aria-hidden="true">
          <path fill="#123062" d="M0 862L150 752 262 820 420 694 560 802 690 718 820 810 1024 704V1024H0Z"/>
          <path fill="#0A1E44" d="M0 936L180 842 330 904 500 818 660 908 820 846 1024 926V1024H0Z"/>
        </svg>
        ${renderAppMarkSvg(120)}
        <h4 class="about-hero-name">Cedar Sky™</h4>
        <div class="about-hero-tag">The forecast that keeps score.</div>
        <div class="about-hero-ver">Web</div>
      </div>

      <button type="button" class="about-how-card" data-action="open-consensus-from-settings">
        <div class="about-how-head">
          <span class="set-section-head">HOW IT WORKS</span>
          <span class="set-chev">${uiIcon("chevron-right", 13)}</span>
        </div>
        <div class="about-how-steps">
          <div class="about-how-step">
            <span class="about-step-circle" style="background:#FFC531;color:#0A2A2B">${uiIcon("stack", 18)}</span>
            <div class="about-step-title">Gather</div>
            <div class="about-step-sub">${esc(gatherSub)}</div>
          </div>
          <div class="about-how-step">
            <span class="about-step-circle" style="background:#FF6B6B;color:#0A2A2B">${uiIcon("check", 18)}</span>
            <div class="about-step-title">Check</div>
            <div class="about-step-sub">Against local stations</div>
          </div>
          <div class="about-how-step">
            <span class="about-step-circle" style="background:#3FC8F0;color:#0A2A2B">${uiIcon("percent", 18)}</span>
            <div class="about-step-title">Answer</div>
            <div class="about-step-sub">With Certainty</div>
          </div>
        </div>
      </button>

      <section class="set-section-card">
        <div class="set-section-head">WHY IT EXISTS</div>
        <p class="set-para">Adaptive Consensus compares several leading forecast models. Where we have local station records, it corrects and weighs each one by how it has done there. Everywhere else, every model counts the same.</p>
      </section>
    </div>

    <div class="set-col">
      <div class="about-promises">
        <div class="about-promise-tile">${renderChip("nosign", "brandYellow")}<span>No ads</span></div>
        <div class="about-promise-tile">${renderChip("eye-slash", "brandCoral")}<span>No tracking</span></div>
        <div class="about-promise-tile">${renderChip("user", "brandCyan")}<span>No account</span></div>
        <div class="about-promise-tile">${renderChip("", "blue", brandCirclesSvg(17))}<span>Just the forecast</span></div>
      </div>

      <section class="set-section-card">
        <button type="button" class="set-row" data-action="nav-settings" data-page="faq">
          ${renderChip("help", "blue")}
          <div class="set-row-copy"><div class="set-row-title">Questions and answers</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
      </section>

      <section class="set-section-card">
        <div class="set-section-head">MORE</div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="credits">
          ${renderChip("weather-tab", "blue")}
          <div class="set-row-copy"><div class="set-row-title">Data and credits</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="privacy">
          ${renderChip("hand", "green")}
          <div class="set-row-copy"><div class="set-row-title">Privacy policy</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
        <div class="row-divider"></div>
        <button type="button" class="set-row" data-action="nav-settings" data-page="acknowledgements">
          ${renderChip("book", "violet")}
          <div class="set-row-copy"><div class="set-row-title">Acknowledgements</div></div>
          <span class="set-chev">${uiIcon("chevron-right", 14)}</span>
        </button>
      </section>

      <div class="brand-signoff">${uiIcon("mountain", 40)} <span>Made in Kitimat, BC</span></div>
      ${renderLastErrorNote(state)}
    </div>
  </div>`;
}

// MARK: FAQ

function renderFaqScreen(state) {
  const query = state.faqQuery || "";
  const expanded = state.faqExpanded || null;
  const groups = filterFaqGroups(query);

  const actionButton = (act) => {
    if (act === "consensus") {
      return `<button type="button" class="faq-action-link" data-action="open-consensus-from-settings">How Consensus works ${uiIcon("chevron-right", 12)}</button>`;
    }
    if (act === "privacy") {
      return `<button type="button" class="faq-action-link" data-action="nav-settings" data-page="privacy">Privacy policy ${uiIcon("chevron-right", 12)}</button>`;
    }
    if (act === "credits") {
      return `<button type="button" class="faq-action-link" data-action="nav-settings" data-page="credits">Data and credits ${uiIcon("chevron-right", 12)}</button>`;
    }
    return "";
  };

  const renderGroup = (g) => `<section class="set-section-card">
    <div class="set-section-head">${esc(g.title.toUpperCase())}</div>
    ${g.items
      .map((item, idx) => {
        const open = expanded === item.id;
        return `${idx > 0 ? `<div class="row-divider"></div>` : ""}
        <div class="faq-item${open ? " is-open" : ""}">
          <button type="button" class="faq-q-btn" data-action="toggle-faq" data-faq-id="${esc(item.id)}" aria-expanded="${open ? "true" : "false"}">
            <span>${esc(item.question)}</span>
            <span class="faq-chev">${uiIcon(open ? "chevron-down" : "chevron-right", 14)}</span>
          </button>
          ${
            open
              ? `<div class="faq-a-body">
                  <p>${esc(item.answer)}</p>
                  ${item.action ? actionButton(item.action) : ""}
                </div>`
              : ""
          }
        </div>`;
      })
      .join("")}
  </section>`;

  const split = groups.length <= 1 ? groups.length : Math.floor(groups.length / 2);

  return `<div class="faq-search-bar">
    <span class="search-icon">${uiIcon("search", 14)}</span>
    <input type="search" id="faq-search" class="search-input" value="${esc(query)}" placeholder="Search questions and answers" aria-label="Search questions and answers" autocomplete="off">
    ${query ? `<button type="button" class="search-clear" data-action="clear-faq-search" aria-label="Clear search">${uiIcon("x-circle", 14)}</button>` : ""}
  </div>
  ${
    groups.length === 0
      ? `<section class="set-section-card faq-empty">${brandCirclesSvg(32)}<p>No matching questions</p></section>`
      : `<div class="set-columns">
          <div class="set-col">${groups.slice(0, split).map(renderGroup).join("")}</div>
          <div class="set-col">${groups.slice(split).map(renderGroup).join("")}</div>
        </div>`
  }`;
}

// MARK: Privacy

function renderPrivacyScreen() {
  const renderSec = (s) => `<section class="set-section-card">
    <div class="set-section-head">${esc(s.title.toUpperCase())}</div>
    ${s.paragraphs.map((p) => `<p class="set-para">${esc(p)}</p>`).join("")}
    ${s.links.map((l) => renderCardLink(l.title, l.url)).join("")}
  </section>`;

  return `<div class="set-columns">
    <div class="set-col">${WEB_PRIVACY_SECTIONS.slice(0, 3).map(renderSec).join("")}</div>
    <div class="set-col">
      ${WEB_PRIVACY_SECTIONS.slice(3).map(renderSec).join("")}
      <div class="set-sky-note">Last updated 20 December 2026 (web)</div>
    </div>
  </div>`;
}

// MARK: Data and credits (Licences and credits)

function renderCreditsScreen(state) {
  const forecast = state.forecast;
  const place = forecast?.place;
  const agencies = agenciesText(forecast);
  const hasNormal = forecast?.sources?.some((s) => s.id === "normal");

  const rows = [];
  if (agencies) {
    rows.push(`<div class="credit-row"><div class="credit-row-label">Forecasts</div><p class="set-para">${esc(agencies)}</p></div>`);
  }
  rows.push(`<div class="credit-row">
    <div class="credit-row-label">Delivered by</div>
    <p class="set-para">Open-Meteo, under CC${NBSP}BY${NBSP}4.0</p>
    <p class="set-para">Our forecasts are adaptively tuned and bias-corrected from the original model data.</p>
    <div class="credit-links-row">
      ${renderCardLink("Open-Meteo.com", ABOUT_URLS.openMeteo)}
      ${renderCardLink("CC BY 4.0", ABOUT_URLS.ccBy)}
    </div>
  </div>`);
  rows.push(`<div class="credit-row">
    <div class="credit-row-label">UK Met Office</div>
    <p class="set-para">UK Met Office data are used under CC${NBSP}BY-SA${NBSP}4.0. Forecasts that include them are shared under the same licence.</p>
    ${renderCardLink("CC BY-SA 4.0", ABOUT_URLS.ccBySA)}
  </div>`);

  if (place?.isTownBlend && place.truthStation && place.truthStation.townCorrection) {
    rows.push(`<div class="credit-row">
      <div class="credit-row-label">Checked against</div>
      <p class="set-para">${esc(place.truthStation.name)}, Environment Canada's climate archive, for each model's weight. Based on Environment and Climate Change Canada data.</p>
      ${renderCardLink("Open Government Licence \u2013 Canada", ABOUT_URLS.oglCanada)}
      <p class="set-para">${esc(place.truthStation.townCorrection.name)}, BC Ministry of Environment air station, for the habit fix and Certainty. Contains information licensed under the Open Government Licence \u2013 British Columbia.</p>
      ${renderCardLink("Open Government Licence \u2013 BC", ABOUT_URLS.oglBC)}
    </div>`);
  } else if (place && !place.consensusOnly && place.truthStation) {
    const isNoaa = (place.truthStation.network || "").toUpperCase() === "NOAA";
    rows.push(`<div class="credit-row">
      <div class="credit-row-label">Checked against</div>
      <p class="set-para">${esc(`${place.truthStation.network} weather station, ${place.truthStation.name}`)}</p>
      ${isNoaa ? `<p class="set-para">NOAA NCEI GHCN-Daily (public domain).</p>` : renderCardLink("ECCC End-use Licence", ABOUT_URLS.ecccLicence)}
    </div>`);
  }

  rows.push(`<div class="credit-row">
    <div class="credit-row-label">Nearby stations</div>
    <p class="set-para">BC Ministry of Environment air monitoring stations, for the current temperature and humidity. Contains information licensed under the Open Government Licence \u2013 British Columbia.</p>
    ${renderCardLink("Open Government Licence \u2013 BC", ABOUT_URLS.oglBC)}
  </div>`);

  if (hasNormal) {
    rows.push(`<div class="credit-row">
      <div class="credit-row-label">Normals</div>
      <p class="set-para">${esc(normalsSourceText(forecast.normals))}</p>
    </div>`);
  }
  if (forecast?.fog) {
    rows.push(`<div class="credit-row">
      <div class="credit-row-label">Fog and mist</div>
      <p class="set-para">Environment Canada's public forecast for the place, shown as issued and not checked by us. Data Source: Environment and Climate Change Canada.</p>
      ${renderCardLink("ECCC End-use Licence", ABOUT_URLS.ecccLicence)}
    </div>`);
  }
  if (forecast?.alerts?.network === "NWS") {
    rows.push(`<div class="credit-row">
      <div class="credit-row-label">Warnings</div>
      <p class="set-para">US National Weather Service warnings for the place, shown exactly as sent. Cedar Sky is an independent app.</p>
      ${renderCardLink("National Weather Service", "https://www.weather.gov/")}
    </div>`);
  } else if (forecast?.alerts) {
    rows.push(`<div class="credit-row">
      <div class="credit-row-label">Alerts</div>
      <p class="set-para">Environment Canada's public alerts for the place, shown exactly as sent, with when we last checked them. Cedar Sky is an independent app. Data Source: Environment and Climate Change Canada.</p>
      ${renderCardLink("ECCC End-use Licence", ABOUT_URLS.ecccLicence)}
    </div>`);
  }
  rows.push(`<div class="credit-row">
    <div class="credit-row-label">Icons (web)</div>
    <p class="set-para">Original minimal inline SVG icons authored for Cedar Sky (MIT licence). No Apple SF Symbols are used.</p>
  </div>`);
  rows.push(`<div class="credit-row">
    <div class="credit-row-label">Sky paintings</div>
    <p class="set-para">Sky paintings made for Cedar Sky.</p>
  </div>`);

  const statements = (forecast?.credits ?? [])
    .map((c) => {
      const link = safeCreditUrl(c.licenceURL || c.url);
      return `<div class="credit-stmt">
        <p class="set-para">${esc(c.text.replace(/Open\u2011Meteo/g, "Open-Meteo"))}</p>
        ${link && c.licence ? renderCardLink(c.licence, link) : ""}
      </div>`;
    })
    .join("");

  return `<div class="set-columns">
    <div class="set-col">
      <section class="set-section-card">
        <div class="set-section-head">DATA AND CREDITS</div>
        ${rows.join(`<div class="row-divider"></div>`)}
      </section>
    </div>
    <div class="set-col">
      ${
        statements
          ? `<section class="set-section-card">
              <div class="set-section-head">LICENCE STATEMENTS</div>
              ${statements}
            </section>`
          : ""
      }
    </div>
  </div>`;
}

// MARK: Acknowledgements & Inter Licence

function renderAcknowledgementsScreen(state) {
  const interCopyright =
    state.interLicenceText?.split("\n")[0] ||
    "Copyright (c) 2016 The Inter Project Authors";

  return `<div class="set-columns">
    <div class="set-col">
      <section class="set-section-card">
        <div class="set-section-head">INTER</div>
        <p class="set-para">${esc(interCopyright)}</p>
        <p class="set-para">The Inter typeface is used under the SIL Open Font License, Version 1.1. The licence ships with this site.</p>
        <button type="button" class="faq-action-link" data-action="nav-settings" data-page="interLicence">Read the licence ${uiIcon("chevron-right", 12)}</button>
      </section>
      <section class="set-section-card">
        <div class="set-section-head">WEATHER AND UI ICONS</div>
        <p class="set-para">Original minimal inline SVG icons authored for Cedar Sky (MIT licence). No Apple SF Symbols are used.</p>
      </section>
      <section class="set-section-card">
        <div class="set-section-head">SKY PAINTINGS</div>
        <p class="set-para">Sky paintings made for Cedar Sky.</p>
      </section>
    </div>
    <div class="set-col">
      <section class="set-section-card">
        <div class="set-section-head">OPEN-METEO</div>
        <p class="set-para">Weather data by Open-Meteo.com, under the Creative Commons Attribution 4.0 International licence (CC BY 4.0). Where local station records support it, each source is corrected and weighted. Other places show the average of the available forecasts.</p>
        ${renderCardLink("Open-Meteo.com", ABOUT_URLS.openMeteo)}
        ${renderCardLink("CC BY 4.0 licence", ABOUT_URLS.ccBy)}
      </section>
      <section class="set-section-card">
        <div class="set-section-head">ENVIRONMENT AND CLIMATE CHANGE CANADA</div>
        <p class="set-para">Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada. Station observations (the real-time latest observation and the records we check forecasts against) and the 1991 to 2020 climate normals come from ECCC. Cedar Sky is not an official ECCC product, and ECCC does not endorse it.</p>
        ${renderCardLink("ECCC Data Servers End-use Licence", ABOUT_URLS.ecccLicence)}
      </section>
      <section class="set-section-card">
        <div class="set-section-head">GOVERNMENT OF BRITISH COLUMBIA</div>
        <p class="set-para">Contains information licensed under the Open Government Licence \u2013 British Columbia. The current temperature and humidity combine readings from the BC Ministry of Environment's air monitoring stations near the place (the Province's unverified data) with the ECCC station. Cedar Sky is not an official Government of British Columbia product, and the Province does not endorse it.</p>
        ${renderCardLink("Open Government Licence \u2013 British Columbia", ABOUT_URLS.oglBC)}
      </section>
    </div>
  </div>`;
}

function renderInterLicenceScreen(state) {
  const text = state.interLicenceText || "Loading SIL Open Font License...";
  return `<section class="set-section-card">
    <pre class="licence-pre">${esc(text)}</pre>
  </section>`;
}

// MARK: Settings Panel Wrapper

const PAGE_TITLES = {
  root: "Settings",
  about: "About",
  faq: "Questions and answers",
  privacy: "Privacy policy",
  credits: "Data and credits",
  acknowledgements: "Acknowledgements",
  interLicence: "SIL Open Font License",
};

export function renderSettingsSheet(state, sky) {
  const stack = state.settingsStack?.length ? state.settingsStack : ["root"];
  const current = stack[stack.length - 1];
  const canBack = stack.length > 1;
  const title = PAGE_TITLES[current] || "Settings";

  let bodyHtml = "";
  if (current === "about") bodyHtml = renderAboutScreen(state);
  else if (current === "faq") bodyHtml = renderFaqScreen(state);
  else if (current === "privacy") bodyHtml = renderPrivacyScreen();
  else if (current === "credits") bodyHtml = renderCreditsScreen(state);
  else if (current === "acknowledgements") bodyHtml = renderAcknowledgementsScreen(state);
  else if (current === "interLicence") bodyHtml = renderInterLicenceScreen(state);
  else bodyHtml = renderSettingsRoot(state);

  return `<div class="modal-backdrop" data-action="close-modal">
    <div class="modal-sheet is-wide settings-sheet" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      ${sky ? `<div class="settings-sky" aria-hidden="true" style="background:${sky.backgroundCss}">${renderSkyLayerSvg(sky, 390, "settings")}</div>` : ""}
      <div class="modal-head">
        <div class="modal-head-left">
          ${
            canBack
              ? `<button type="button" class="modal-back-btn" data-action="back-settings" aria-label="Back">${uiIcon("chevron-left", 16)}</button>`
              : ""
          }
          <h3 id="modal-title">${esc(title)}</h3>
        </div>
        <button type="button" class="modal-close-btn" data-action="close-modal" aria-label="Close">${uiIcon("close", 18)}</button>
      </div>
      <div class="modal-body settings-body">${bodyHtml}</div>
    </div>
  </div>`;
}
