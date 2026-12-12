# Weather Consensus web app

Plain static HTML, CSS and JavaScript ES modules mirroring the macOS Weather Consensus app, served free from GitHub Pages at `/app/` beside the published forecast JSON files.

## Privacy and search visibility
- Every HTML page sets `<meta name="robots" content="noindex, nofollow, noarchive">`.
- There is no sitemap, no analytics, no cookies and no account.
- The site is hidden from search engines, but anyone with the link can open it.

## Town search and location

Typing filters saved and published places on this device. Enter or **Search Open-Meteo** sends the entered text, the site language and a result limit to [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api). Town results use GeoNames location data and supply their own time zone.

**Use current location** and **Follow me** round the browser fix to the app's approximately 1 km cell before using it. Follow me checks on return at most once per 15 minutes. A nearby published place uses its existing forecast. For other cells the site sends only the rounded coordinates and forecast parameters to [Open-Meteo Forecast](https://open-meteo.com/en/docs). It also reads [model update times](https://open-meteo.com/en/docs/model-updates) without coordinates. Current location uses a known cell's time zone or the device zone.

The site downloads the BC station list from the same origin, finds the nearest station locally and sends its station ID, time window and requested fields to [ECCC GeoMet](https://eccc-msc.github.io/open-data/msc-geomet/ogc_api_en/). Station readings are reused for ten minutes. The site sends nothing else about the person or their places. Exact coordinates stay in the browser. As with any web request, each service receives the connection's IP address. Saved places and the last good forecast per cell stay in local storage.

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
