# Weather Consensus web app

Plain static HTML, CSS and JavaScript ES modules mirroring the macOS Weather Consensus app, served free from GitHub Pages at `/app/` beside the published forecast JSON files.

## Privacy and search visibility
- Every HTML page sets `<meta name="robots" content="noindex, nofollow, noarchive">`.
- There is no sitemap, no analytics, no cookies and no third-party network requests.
- The site is hidden from search engines, but anyone with the link can open it.

## Deployment
`backend/ci/hourly.sh`, `backend/ci/nightly.sh` and `backend/ci/now.sh` copy `web/` into `public/app/` before GitHub Pages deploys `public/`. Because the web app lives on the same origin as the published JSON files, it fetches `../places.json` and `../<place>.json` with relative URLs.

## Local preview
### 1. Preview with the bundled fixtures (no network needed)
Build `data/cache/web_preview/` from `web/` and `ios/WeatherConsensus/PreviewContent/`:

```bash
uv run python backend/scripts/web_preview.py
python3 -m http.server -d data/cache/web_preview 8000
```

Then open `localhost:8000/app/` in your browser.

To inspect historical fixture timestamps at the moment they were captured, pass `?now=<ISO-8601-UTC>` in the URL, for example:

```
localhost:8000/app/?now=2026-11-29T16:30:00Z
```

### 2. Preview with real published data
After running `uv run python backend/scripts/publish.py` (which writes `public/`), copy `web/` to `public/app/` and serve `public/`:

```bash
mkdir -p public/app && cp -R web/. public/app/
python3 -m http.server -d public 8000
```

Then open `localhost:8000/app/`.
