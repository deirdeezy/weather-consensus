import test from "node:test";
import { renderSettingsSheet } from "../../web/js/settings-views.js";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const WEB_DIR = path.join(ROOT, "web");

const TEXT_EXTENSIONS = new Set([".html", ".css", ".js", ".mjs", ".svg", ".md", ".txt", ".json", ".webmanifest"]);

const ALLOWED_CREDIT_HOSTS = new Set([
  "open-meteo.com",
  "creativecommons.org",
  "eccc-msc.github.io",
  "www2.gov.bc.ca",
  "weather.gc.ca",
  "open.canada.ca",
  "rsms.me",
  "scripts.sil.org",
  "docs.github.com",
  "tides.gc.ca",
  "www.tides.gc.ca",
  "www.ndbc.noaa.gov",
  "www.canada.ca",
  "www.pac.dfo-mpo.gc.ca",
  "www-ops2.pac.dfo-mpo.gc.ca",
  "doi.org",
  "www.fisheries.noaa.gov",
  "gml.noaa.gov",
  "science.nasa.gov",
  "www.weather.gov",
]);

const ALLOWED_XML_NAMESPACES = new Set([
  "http://www.w3.org/2000/svg",
]);

function walkFiles(dir) {
  const results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results.push(...walkFiles(full));
    } else {
      results.push(full);
    }
  }
  return results;
}

const WEB_FILES = walkFiles(WEB_DIR);
const TEXT_FILES = WEB_FILES.filter((f) => TEXT_EXTENSIONS.has(path.extname(f).toLowerCase()));

test("every HTML file in web/ has noindex, nofollow, noarchive meta tag", () => {
  const htmlFiles = WEB_FILES.filter((f) => f.endsWith(".html"));
  assert.ok(htmlFiles.length > 0, "expected at least one HTML file in web/");
  for (const file of htmlFiles) {
    const content = fs.readFileSync(file, "utf8");
    assert.match(
      content,
      /<meta\s+name="robots"\s+content="noindex,\s*nofollow,\s*noarchive"\s*\/?>/i,
      `missing robots noindex meta in ${path.relative(ROOT, file)}`
    );
  }
});

// Keep every request route scoped to its owning module.
const SERVICE_ENDPOINTS = new Map([
  ["js/feedback.js", "https://docs.google.com/forms/d/e/1FAIpQLSckpMPjrcifK8lqeobNbX-J3ioBWe3wr_gEweLji1DvEJ6OzA/formResponse"],
  ["js/search.js", "https://geocoding-api.open-meteo.com/v1/search?"],
  ["js/us-warnings.js", "https://api.weather.gov/alerts/active?point="],
  ["js/point/core.js", "https://api.open-meteo.com/v1/forecast?"],
  ["js/point/network.js", "https://api.open-meteo.com/data/"],
  ["js/point/stations.js", "https://api.weather.gc.ca/collections/swob-realtime/items?"],
]);

test("web URLs are limited to approved credits and service endpoints", () => {
  const urlRe = /https?:\/\/[^\s"'`)<>]+/gi;
  for (const file of TEXT_FILES) {
    // Inter-OFL.txt is the upstream font licence verbatim
    if (path.basename(file) === "Inter-OFL.txt") continue;
    const content = fs.readFileSync(file, "utf8");
    const matches = content.match(urlRe) || [];
    for (const rawUrl of matches) {
      const cleaned = rawUrl.replace(/[.,;:]+$/, "");
      if (ALLOWED_XML_NAMESPACES.has(cleaned)) continue;
      if (SERVICE_ENDPOINTS.get(path.relative(WEB_DIR, file)) === cleaned) continue;
      const host = new URL(cleaned).hostname.toLowerCase();
      assert.ok(
        ALLOWED_CREDIT_HOSTS.has(host),
        `disallowed URL ${cleaned} in ${path.relative(ROOT, file)}`
      );
    }
  }
});

test("no em dash characters anywhere in web/", () => {
  for (const file of TEXT_FILES) {
    const content = fs.readFileSync(file, "utf8");
    assert.ok(
      !content.includes("\u2014"),
      `em dash found in ${path.relative(ROOT, file)}`
    );
  }
});

test("Inter font files and OFL licence are bundled in web/fonts/", () => {
  const expected = [
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
    "Inter-SemiBold.ttf",
    "Inter-Bold.ttf",
    "Inter-ExtraBold.ttf",
    "Inter-OFL.txt",
  ];
  for (const name of expected) {
    assert.ok(fs.existsSync(path.join(WEB_DIR, "fonts", name)), `missing web/fonts/${name}`);
  }
});

test("no CSS rule in web/css/ sets a full-opacity white background except selected page-switcher capsule", () => {
  const cssDir = path.join(WEB_DIR, "css");
  const cssFiles = walkFiles(cssDir).filter((f) => f.endsWith(".css"));
  assert.ok(cssFiles.length > 0, "expected at least one CSS file in web/css/");

  // Matches white, #fff, #ffffff, #ffffffff, rgb(255,255,255), rgba(255,255,255,1), rgb(255 255 255 / 100%)
  const fullWhiteRe =
    /(?:^|[\s,:])(?:white|#fff(?:fff(?:ff)?)?|rgb\(\s*255\s*,\s*255\s*,\s*255\s*\)|rgba\(\s*255\s*,\s*255\s*,\s*255\s*,\s*(?:1(?:\.0+)?|100%)\s*\)|rgb\(\s*255\s+255\s+255(?:\s*\/\s*(?:1(?:\.0+)?|100%))?\s*\))(?=$|[\s;!])/i;

  for (const file of cssFiles) {
    const raw = fs.readFileSync(file, "utf8");
    const stripped = raw.replace(/\/\*[\s\S]*?\*\//g, "");

    assert.ok(
      !/prefers-color-scheme\s*:\s*light/i.test(stripped),
      `prefers-color-scheme: light must not appear in ${path.relative(ROOT, file)}`
    );

    // Inspect every declaration block; unwrap @media wrappers so inner rules are checked too.
    const ruleRe = /([^{}@]+)\{([^{}]*)\}/g;
    let match;
    while ((match = ruleRe.exec(stripped)) !== null) {
      const selector = match[1].trim().replace(/\s+/g, " ");
      const body = match[2];
      for (const decl of body.split(";")) {
        const colon = decl.indexOf(":");
        if (colon === -1) continue;
        const prop = decl.slice(0, colon).trim().toLowerCase();
        const val = decl.slice(colon + 1).trim();
        if (prop !== "background" && prop !== "background-color") continue;
        if (fullWhiteRe.test(val)) {
          // The snow key in the rain ribbon legend is a white swatch, as in the app (G2, 20 Dec 2026).
          assert.ok(
            // Look H (21 Dec 2026): the Follow me switch thumb is white, as on iOS.
            [".page-tab.is-active", ".ribbon-key-snow", ".follow-switch::after", ".now-detail-row .humidity-bar-fill::after"].includes(selector),
            `unexpected full-opacity white ${prop} (${val}) on selector "${selector}" in ${path.relative(ROOT, file)}`
          );
        }
      }
    }
  }
});

test("web/index.html contains brand header text, favicon, apple-touch-icon, manifest and theme-color", () => {
  const html = fs.readFileSync(path.join(WEB_DIR, "index.html"), "utf8");
  assert.ok(html.includes("Cedar Sky"), "missing brand name in index.html");
  assert.ok(html.includes("The forecast that keeps score."), "missing brand tagline in index.html");
  assert.match(
    html,
    /<link\s+rel="icon"\s+type="image\/svg\+xml"\s+href="\.\/brand\/app-icon\.svg"\s*\/?>/i,
    "missing SVG favicon link in index.html"
  );
  assert.match(
    html,
    /<link\s+rel="apple-touch-icon"\s+href="\.\/brand\/apple-touch-icon\.png"\s*\/?>/i,
    "missing apple-touch-icon link in index.html"
  );
  assert.match(
    html,
    /<link\s+rel="manifest"\s+href="\.\/manifest\.webmanifest"\s*\/?>/i,
    "missing webmanifest link in index.html"
  );
  assert.match(
    html,
    /<meta\s+name="theme-color"\s+content="#081A3A"\s*\/?>/i,
    "missing navy theme-color meta in index.html"
  );
});

test("web/brand/circles.svg has the three screen-blended circles with exact BrandCircles geometry", () => {
  const svgPath = path.join(WEB_DIR, "brand", "circles.svg");
  assert.ok(fs.existsSync(svgPath), "missing web/brand/circles.svg");
  const svg = fs.readFileSync(svgPath, "utf8");

  assert.match(svg, /isolation\s*:\s*isolate/i, "circles.svg must isolate its blend group");
  assert.match(svg, /mix-blend-mode\s*:\s*screen/i, "circles.svg circles must use mix-blend-mode: screen");

  const expectedCircles = [
    { cx: "406", cy: "418", r: "196", fill: "#FFC531" },
    { cx: "618", cy: "418", r: "196", fill: "#FF6B6B" },
    { cx: "512", cy: "602", r: "196", fill: "#3FC8F0" },
  ];
  for (const c of expectedCircles) {
    const circleRe = new RegExp(
      `<circle[^>]*\\bcx="${c.cx}"[^>]*\\bcy="${c.cy}"[^>]*\\br="${c.r}"[^>]*\\bfill="${c.fill}"`,
      "i"
    );
    assert.match(svg, circleRe, `missing circle (${c.cx},${c.cy}) r=${c.r} ${c.fill} in circles.svg`);
  }
});

test("web/brand/app-icon.svg and web/manifest.webmanifest are valid", () => {
  const iconSvg = fs.readFileSync(path.join(WEB_DIR, "brand", "app-icon.svg"), "utf8");
  const assets = path.join(ROOT, "ios/WeatherConsensus/AppIcon.icon/Assets");
  const trees = ["1-cedar-left", "2-cedar-right", "3-cedar-middle"].map(name =>
    fs.readFileSync(path.join(assets, name + ".svg"), "utf8").match(/<path d="[^"]+" fill="#\w+"/)[0]
  );
  const renderMark = () => renderSettingsSheet({ settingsStack: ["about"] })
    .match(/<svg [^>]*class="about-app-mark"[\s\S]*?<\/svg>/)[0];
  const gradientId = svg => svg.match(/<linearGradient id="([^"]+)"/)[1];
  const mark = renderMark();
  assert.notEqual(gradientId(mark), gradientId(renderMark()));
  for (const svg of [iconSvg, mark]) {
    assert.match(svg, /#16479E[\s\S]*#050E24/);
    assert.ok(svg.includes(`fill="url(#${gradientId(svg)})"`));
    assert.deepEqual(svg.match(/<path d="[^"]+" fill="#\w+"/g), trees);
    assert.match(svg, /isolation:\s*isolate/);
    assert.equal(svg.match(/mix-blend-mode:\s*screen/g)?.length, 3);
  }
  assert.match(fs.readFileSync(path.join(WEB_DIR, "index.html"), "utf8"), /<img [^>]*src="\.\/brand\/app-icon\.svg"/);

  const manifest = JSON.parse(fs.readFileSync(path.join(WEB_DIR, "manifest.webmanifest"), "utf8"));
  assert.equal(manifest.name, "Cedar Sky");
  assert.equal(manifest.short_name, "Cedar Sky");
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.background_color, "#081A3A");
  assert.equal(manifest.theme_color, "#081A3A");
  assert.ok(Array.isArray(manifest.icons) && manifest.icons.some((i) => i.src === "./brand/app-icon.svg"));
});

test("the page body is the Look H navy page colour", () => {
  // Look H (owner, 20 Dec 2026): the sky sits at the top of the page and fades into navy.
  const css = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "../../web/css/app.css"), "utf8");
  const bodyRules = [...css.matchAll(/(^|\n)\s*body\s*\{([^}]*)\}/g)].map((m) => m[2]);
  assert.ok(bodyRules.length > 0, "a body-only rule exists");
  const last = bodyRules[bodyRules.length - 1];
  assert.match(last, /background(-color)?:\s*var\(--h-page-bg\)/);
});

test("the page footer is the source pill only, with no licence lines or sign-off (matches the Mac app)", () => {
  const read = (f) => fs.readFileSync(path.join(WEB_DIR, "js", f), "utf8");
  const render = read("render.js");
  const footer = render.slice(render.indexOf("export function renderCreditsFooter"), render.indexOf("// MARK: Full Weather Page"));
  assert.doesNotMatch(footer, /credits-list|credit-item/);
  for (const f of ["render.js", "consensus.js", "marine.js"]) {
    assert.doesNotMatch(read(f), /renderBrandSignOff|signoff-mountain/, f);
  }
  assert.match(render, /class="source-provider"/);
  assert.match(fs.readFileSync(path.join(WEB_DIR, "css", "app.css"), "utf8"), /\.source-provider\b/);
});

test("web surfaces use the Look H navy and match the shared Swift palette", () => {
  const old = /18386B|10294F|1E4378|22497F|0F2A52|091A36|12305E|13264A|10213F|132E59|18345E|1F4479|244D86/i;
  for (const file of WEB_FILES.filter(f => /\.(css|m?js|html|webmanifest)$/i.test(f))) {
    assert.doesNotMatch(fs.readFileSync(file, "utf8"), old, path.relative(ROOT, file));
  }
  const css = fs.readFileSync(path.join(WEB_DIR, "css/app.css"), "utf8");
  const swift = fs.readFileSync(path.join(ROOT, "ios/ForecastShared/Theme/Palette.swift"), "utf8");
  const tokens = { card: "card-solid", cardInner: "card-inner", rowOpen: "row-open", detail: "detail-bg", ink: "ink" };
  for (const [name, token] of Object.entries(tokens)) {
    const hex = swift.match(new RegExp(`static let ${name} = RGB\\(0x([0-9A-F]{6})\\)`))?.[1];
    assert.ok(hex, name);
    assert.match(css, new RegExp(`--${token}:\\s*#${hex};`, "i"));
  }
});

test("both website headers show the app icon, not the three circles", () => {
  const render = fs.readFileSync(path.join(WEB_DIR, "js", "render.js"), "utf8");
  const headers = render.split('data-action="open-about"').slice(1).map((part) => part.slice(0, 200));
  assert.equal(headers.length, 2);
  for (const header of headers) {
    assert.ok(header.includes('src="./brand/app-icon.svg"'), "header is missing the app icon");
    assert.ok(!header.includes("brandCirclesSvg"), "header still draws the three circles");
  }
});

test("web copy uses the current app name", () => {
  // Internal weather-consensus URLs, localStorage keys and WeatherConsensus
  // identifiers stay. Historical JSON fixtures live outside the web bundle.
  for (const file of TEXT_FILES) {
    assert.ok(!/weather consensus/i.test(fs.readFileSync(file, "utf8")), path.relative(ROOT, file));
  }
});

test("no user-visible web copy says Beta or Unscored", () => {
  // Published JSON parity builders keep their schema note and method strings.
  const publishedJsonBuilders = new Set([
    "web/js/point/document.js",
    "web/js/point/hourly.js",
  ]);
  for (const file of TEXT_FILES) {
    const rel = path.relative(ROOT, file);
    if (publishedJsonBuilders.has(rel)) continue;
    const stripped = fs.readFileSync(file, "utf8")
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/\/\/[^\n]*/g, "");
    assert.ok(!/\b(beta|unscored)\b/i.test(stripped), `Found Beta/Unscored in ${rel}`);
    assert.ok(!/beta-pill/.test(stripped), `Found beta-pill in ${rel}`);
  }
});
