# Which models are right about sun? (plain summary, 10 Dec 2026)

Short version of `docs/ALGORITHM.md`, "Sky scoring". Every number comes from `backend/scripts/sky_backtest.py` (output in `results.md` next to this file), about 1,040 days from Jan 2024 to Dec 2026, forecasts made 1 day ahead. Nothing in the app has changed.

## What we checked against
- **Terrace and Lakelse Lake**: the airport weather observer's sky reports (clear, mainly clear, mostly cloudy, cloudy), from Environment Canada's archive.
- **Kitimat and MK Bay Marina**: no observer, so the GOES-18 weather satellite's cloud map within 10 km (6 miles). It agreed with the Terrace observer on 3 days in 4. Good enough to rank models, weaker than a person looking up.

## What we found
- **Our sky word is right about 4 days in 5** (77% Terrace, 79% Kitimat, 81% MK Bay). Saying "cloudy" every day would be right 54% at Terrace and 69% at Kitimat.
- **Best at sky here**: ECMWF (both versions), the German ICON and the UK Met Office. **Worst**: Canada's GEM, Japan's JMA and China's CMA. They show far too little cloud at Kitimat (16 to 23 points too low).
- **Our miss**: on partly cloudy days we usually say "Cloudy" (right on 57 of 132 such days at Kitimat).
- **"Sunny breaks" from a minority of models**: the more models show breaks, the more often the sun comes out. At Kitimat, sun showed on 11% of cloudy-looking days when no model showed breaks, 29% when 2 did (like GFS and JMA for 11 Dec) and 61% when 4 did. At Terrace, 2 models showing breaks meant sun on 66% of days.
- At Kitimat the usual minority is GEM, JMA and CMA, and they are mostly wrong. When ECMWF, ICON or the UK model is the odd one out, the sun follows more often, but that has happened on only a few days.

## What I propose (not built)
1. **Weight sky by track record**, the same way as temperature (with the habit fix). Tested on history it helps a little: Terrace miss 11.3 to 10.4 points, Kitimat about the same miss and 79% to 82% right.
2. **Show "sunny breaks possible"** only when enough well-scored models show breaks, after each one's habit fix, with a threshold set so the line is right at least half the time at each place. Not from a raw vote: raw, it would have been wrong about 2 times in 3 at Kitimat.
3. **Your decision needed later**: Terrace's sky reports come from the same open archive you approved for Terrace's weights on 4 Dec. Please confirm that approval covers its sky reports too before any of this goes into the app.
