import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const WEB_DIR = path.join(ROOT, "web");

const TEXT_EXTENSIONS = new Set([".html", ".css", ".js", ".mjs", ".svg", ".md", ".txt", ".json"]);

const ALLOWED_CREDIT_HOSTS = new Set([
  "open-meteo.com",
  "creativecommons.org",
  "eccc-msc.github.io",
  "www2.gov.bc.ca",
  "weather.gc.ca",
  "open.canada.ca",
  "rsms.me",
  "scripts.sil.org",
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

test("no http:// or https:// URLs in web/ except allowed credit links", () => {
  const urlRe = /https?:\/\/[^\s"'`)<>]+/gi;
  for (const file of TEXT_FILES) {
    // Inter-OFL.txt is the upstream font licence verbatim
    if (path.basename(file) === "Inter-OFL.txt") continue;
    const content = fs.readFileSync(file, "utf8");
    const matches = content.match(urlRe) || [];
    for (const rawUrl of matches) {
      const cleaned = rawUrl.replace(/[.,;:]+$/, "");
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
