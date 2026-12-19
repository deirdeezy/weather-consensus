# Rain or snow near freezing, using the air above: rules fixed before any result (19 Dec 2026)

## Why
Our rain or snow word comes from the air near the ground. On 14 Dec 2026 Kitimat rained at 0.0 to 0.2 C (32.0 to 32.4 F) while we said snow: a warm layer about 750 m (2,460 ft) up melted the snow. Our own Open-Meteo server holds the 925 hPa temperature (that height) of all nine model families for past runs since about 18 Sep 2026, which no earlier test had.

## Data
- **Truth:** ECCC `climate-hourly` weather word, 1 Oct to 18 Dec 2026. Rain hour: names rain, rain showers or drizzle, and no snow, ice or freezing word. Snow hour: names snow, snow showers, snow grains or flurries, and no rain, drizzle, ice or freezing word. Everything else (mixed, freezing, ice pellets, NA, missing) is left out and counted.
- **Near freezing only:** station temperature that hour from -1.0 to 3.0 C (30.2 to 37.4 F).
- **Stations:** BC stations with an observer word, elevation 500 m (1,640 ft) or less, so that 925 hPa is above the ground. **Development (already used for phase work or by Kitimat's neighbours):** Terrace (1068134), Prince Rupert (1066482), Stewart (1067741). **Fresh:** Port Hardy (1026271), Hope (1113542), Abbotsford (1100031), Vancouver Intl (1108395), Victoria Intl (1018621), Campbell River (1021267), Penticton (1126146), Revelstoke (1176745), Comox (1021830), Kamloops (1163781), Fort Nelson (1192946), Nanaimo (1025369), Bella Coola (1060845), Castlegar (1141456), Powell River (1046395), Sandspit (1057052), Lytton (1114738), Kelowna (1123939), Masset (1054921), Tofino (1038204).
- **Forecasts:** our server, 00 UTC runs, hours 6 to 77 ahead, split into day 1 (6 to 29), day 2 (30 to 53), day 3 (54 to 77). Per model: 2 m temperature, 2 m humidity, 925 hPa temperature, precipitation. IFS's 925 hPa value comes from `ecmwf_ifs025`. An hour needs 5 or more models with each value.

## Methods
- **Shipped-style word, P:** the median model temperature and humidity give the wet-bulb (`wxc.phase.wet_bulb`); snow at 0.5 C (32.9 F) or less, rain at 1.5 C (34.7 F) or more, mixed between. No habit fix, for P and the challengers alike, because 30 days of station history per place is not set up here. So this tests the added signal, not our exact live score.
- **Challenger U(a, b):** W = median model 925 hPa temperature. Where P says snow or mixed and W is a or more: rain. Where P says rain or mixed and W is b or less: snow. Otherwise P.
- Candidates: a of 0.5, 1.0, 1.5 or 2.0 C with b of -4, -3, -2 C or never (16 in all).
- **Right** = the word is exactly rain on a rain hour or snow on a snow hour. Mixed counts as half right. **Score** = the average of the rain hours' share right and the snow hours' share right, so neither kind dominates.
- Choice on development only: best score over days 1 to 3 pooled, among candidates where neither rain nor snow hours lose more than 2 points against P. Ties: larger a, then lower b. None beats P: FAIL, and the fresh stations stay closed.

## Fresh test, opened once. Pass marks (all must hold, days 1 to 3 pooled, one row per station, hour and day ahead)
0. **Enough data:** 150 or more rain hours and 150 or more snow hours, each from 6 or more stations and 15 or more dates. Otherwise TOO LITTLE DATA, and nothing ships.
1. Score at least 3.0 points above P, with the whole 95% interval above 0 (3-day blocks of dates from 1 Oct kept together across stations, 1,000 draws, numpy default_rng(0), 2.5 and 97.5 percentiles).
2. Snow hours' share right no more than 2 points lower than P. Rain hours' share right no more than 2 points lower than P.
3. Score no lower than P on each of day 1, day 2 and day 3.
4. No station with 20 or more rows of each kind loses more than 5 points.
5. Of the words the challenger changes, 65% or more of those that were wrong or right become or stay right: (changed to right) / (changed to right + changed from right) is 0.65 or more, mixed left out of the count.

## Report only
Each station and day ahead; each model's 925 hPa temperature alone; 12 and 14 Dec 2026 at Kitimat (they suggested this test, so they prove nothing); all 16 candidates on development; the score with stations above 500 m.

## After
A PASS leads to a build in the live rule with its habit fix, a replay on our own live record, and the owner's yes. FAIL or TOO LITTLE DATA ships nothing. One autumn only: winter can differ, so a PASS is checked again at the end of February 2027.
