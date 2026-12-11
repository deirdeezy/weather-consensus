# Gemini Deep Research prompt: forecasting the sky (cloud and sun)

Paste everything below the line into Gemini Deep Research. Bring the report back to the project's research folder.

---

I am building a free, ad-free weather app for a small set of places in coastal northwest British Columbia, Canada: Kitimat (54.05 N, 128.63 W, sea level, at the head of a long fjord, Douglas Channel), Terrace (54.52 N, 128.60 W, about 60 km inland in the Skeena valley, with an airport weather observer), Lakelse Lake (between the two), and a marina on the Kitimat Arm. Winters are dominated by Pacific storms, low stratus, valley fog and cold arctic outflow winds down the valleys; summers have marine stratus that may or may not burn off.

The app weighs 9 global and regional weather models (ECMWF IFS, ECMWF AIFS, NOAA GFS, Canada's GEM/HRDPS, DWD ICON, UK Met Office, Meteo-France, JMA, CMA) by each one's track record at each place. Temperature and precipitation are already scored and weighted. We have now started scoring the sky: whether a day is clear, partly cloudy or cloudy, and whether the sun is seen at all.

What we know from our own backtest (about 1,040 days, Jan 2024 to Dec 2026, forecasts made 1 day ahead):
- Truth at Terrace is the airport observer's hourly sky term from Environment Canada's archive; at Kitimat it is the GOES-18 clear sky mask within 10 km.
- The median of the 9 models' total cloud cover gets the 3-class sky right 77% of the time at Terrace and 79% at Kitimat ("always cloudy" gets 54% and 69%).
- The big miss is partly cloudy days, which the median usually calls cloudy (right on 138 of 308 at Terrace).
- ECMWF (IFS and AIFS), ICON and UK Met Office are best at sky here; GEM, JMA and CMA forecast far too little cloud.

Goal: make the sky word and icon match what people actually see when they look up, as often as possible, at a cost of $0. Constraints: only free and openly licensed data (non-commercial use is fine for now), compute on GitHub Actions or one always-on Mac mini (Apple silicon), no paid APIs.

Please research, with sources (papers, operational centre documentation, open-source code), and answer:

1. Methods. What are the best proven ways to turn multi-model cloud forecasts into an accurate, calibrated sky forecast at a point? Cover statistical post-processing (MOS, logistic and ordinal regression, gradient boosting, quantile methods), analog ensembles, neural and AI post-processing for cloud cover, and blending of models with satellite nowcasts for the first hours. Which national weather services use what for cloud (for example NOAA NBM cloud cover, the Met Office's IMPROVER, DWD's MOS-MIX, ECMWF point products), and how much they gain over raw models? Include typical skill numbers where published.
2. Inputs. Which forecast fields predict observed sky best beyond total cloud cover: low/mid/high cloud, relative humidity at levels, inversion strength, boundary-layer height, radiation and sunshine duration, wind direction? What matters most for low stratus and valley fog in mountainous coastal terrain?
3. Truth data. What free, openly licensed observed sky or sunshine data exists for this area or for training: Environment Canada and NAV CANADA observations, METAR, GOES-18 products (clear sky mask, cloud type, downward shortwave radiation, cloud fraction), CERES or other satellite sunshine products, webcams (for example DriveBC highway cameras) with any licence that permits analysis, citizen observations? Note latency, resolution, history length and licence.
4. Nowcasting. Free ways to forecast the next 0 to 6 hours of cloud at a point from satellite (cloud motion vectors, optical flow, open-source tools such as pysteps, any open AI nowcasting models).
5. AI weather models. Which open AI weather models (ECMWF AIFS, NOAA AI-GFS, GraphCast, Aurora, others) output cloud cover or radiation, and are their forecasts freely available as data? How good are they at cloud compared with physics models?
6. Wording. How should forecast probabilities map to words people agree with ("sunny", "mix of sun and cloud", "cloudy with sunny breaks", "cloudy"), and is there research on how the public judges a sky forecast as right or wrong?
7. A practical plan. Rank the three to five approaches most likely to raise our 3-class hit rate well above 77 to 79% (especially on partly cloudy days) for small effort and $0, with the data each needs, rough compute needed, and how to test it fairly (train on 2024 to 2025, test on 2026).

Please be specific and cite each source with a link. Flag anything that would need payment or a licence beyond open data.
