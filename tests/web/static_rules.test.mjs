import test from "node:test";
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
          assert.equal(
            selector,
            ".page-tab.is-active",
            `unexpected full-opacity white ${prop} (${val}) on selector "${selector}" in ${path.relative(ROOT, file)}`
          );
        }
      }
    }
  }
});

test("web/index.html contains brand header text, favicon, apple-touch-icon, manifest and theme-color", () => {
  const html = fs.readFileSync(path.join(WEB_DIR, "index.html"), "utf8");
  assert.ok(html.includes("Weather Consensus"), "missing brand name in index.html");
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
    /<meta\s+name="theme-color"\s+content="#12305E"\s*\/?>/i,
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
  assert.ok(iconSvg.includes("#3D7FE8") && iconSvg.includes("#12306B"), "app-icon.svg missing background gradient");
  assert.ok(iconSvg.includes("#1D4588") && iconSvg.includes("#163873"), "app-icon.svg missing mountain ridges");
  assert.ok(iconSvg.includes("#FFC531") && iconSvg.includes("#FF6B6B") && iconSvg.includes("#3FC8F0"), "app-icon.svg missing brand circles");

  const manifest = JSON.parse(fs.readFileSync(path.join(WEB_DIR, "manifest.webmanifest"), "utf8"));
  assert.equal(manifest.name, "Weather Consensus");
  assert.equal(manifest.short_name, "Consensus");
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.background_color, "#12305E");
  assert.equal(manifest.theme_color, "#12305E");
  assert.ok(Array.isArray(manifest.icons) && manifest.icons.some((i) => i.src === "./brand/app-icon.svg"));
});

test("the page body stays clear so the living sky behind it is visible", () => {
  // #sky-backdrop sits at z-index -1. An opaque body background paints over it
  // (CSS painting order), which hid the living sky on the live site (12 Dec 2026).
  const css = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), "../../web/css/app.css"), "utf8");
  const bodyRules = [...css.matchAll(/(^|\n)\s*body\s*\{([^}]*)\}/g)].map((m) => m[2]);
  assert.ok(bodyRules.length > 0, "a body-only rule exists");
  const last = bodyRules[bodyRules.length - 1];
  assert.match(last, /background(-color)?:\s*transparent/);
  assert.match(css, /#sky-backdrop\s*\{[^}]*z-index:\s*-1/);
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
