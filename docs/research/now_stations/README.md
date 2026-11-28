# Scripts behind docs/research/NOW_STATIONS.md (one-off research, 28 Nov 2026)

Python 3.12 with pandas and pyarrow (for example `uv run --no-project --with pandas --with pyarrow python -I <script> ...`).
Arguments: DL = download folder, WK = work folder (both outside the repo).

1. Downloads (curl, see "Data used" in the report): ECCC climate-hourly and climate-daily for Forest Ave into DL/forest/; BC air verified Parquet (2023, 2024) into DL/bcaq/p2023, p2024 and year-to-date station CSVs into DL/bcaq/ytd; BCWS rows for stations 106 and 3851 into DL/bcws/obs_<year>.csv; PCIC Onion Lake into DL/moti/onion.csv.
2. `near.py <station list CSVs>`: stations within 30 km of the four places.
3. `load_aq.py DL/bcaq WK/aq.parquet`: BC air stations into one hourly table.
4. `build_obs.py DL WK/obs.pkl`: every station into one hourly UTC table.
5. `om_fetch.py DL/om`: Open-Meteo historical forecast at each station point (160 requests).
6. `final.py DL WK WK`: per-station first guess; tune on 2023, test on 2024 to 2026 (writes tune_*, score_*, qc_*, rh_real).
7. `final_cheap.py DL WK WK`: the same with the place's first guess shifted for elevation (the recommended version; files prefixed c_).
8. `summ.py WK c_`: method, season and time-of-day summaries. `cheap_fg.py`, `hcheck.py`: cost and elevation-scale checks.
9. `precip_wind.py DL WK WK`: rain now, wind exposure, level-1 checks for the Terrace-area stations.
10. `dmax.py WK DL`: how much hourly values understate the daily high.
11. `open_only.py DL WK WK`: the live configuration (Forest Ave and the 6 BC air stations only), section 3f.

Nothing downloaded is committed. BC Wildfire, BC highways and NAV CANADA data are not openly licensed: fetch them only for internal checks, never commit them or their readings.
