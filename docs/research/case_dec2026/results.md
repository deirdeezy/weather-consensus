# Two Kitimat days: 12 and 16 December 2026

Report only, written 18 Dec 2026. Two days prove nothing about the method. Script: `backend/scripts/case_dec2026.py` (station: ECCC Kitimat Forest Ave, 06 to 06 UTC day).

## 16 Dec: the snow call was right, the amount a little low
- The forecast published 12 Dec 04:56 UTC said snow and 12.5 mm (0.49 in) of water, which is 12.1 cm (4.8 in) of snow at 10 to 1. The app showed about 13 cm; the other forecaster showed 1 to 3 cm.
- Seen: snow on the ground rose from 6 to 23 cm, +17 cm (6.7 in). The gauge caught 14.5 mm (0.57 in).
- The high ran warm at every lead from 1 to 7 days: 1.5 to 3.7 deg C forecast, 0.1 deg C (32.2 deg F) seen, mean error +2.2 deg C (+4.0 deg F). 4 of 7 leads were within 2 deg C.

## 12 Dec: good numbers, wrong words
- High, low and water were close. The day-ahead forecast said high 1.8, low -1.8 and 12.1 mm; the station saw 1.9, -0.8 and 11.8 mm. The high was within 2 deg C at all 7 leads.
- The saved hourly forecast (05 UTC, before the wet-bulb snow rule shipped) said rain from 20 UTC. The heaviest precipitation, 22 to 02 UTC, fell at 0.1 to 0.8 deg C, and "now" called it snow from 23 UTC. The station does not report rain or snow directly, so this part has no measured truth.
- "Now" said cloudy through the morning while light snow was seen in town: the gauge read 0 until the hour starting 18 UTC. This is the known light-snow gap (ALGORITHM.md, "Now" when the gauge misses light snow).
- Snow on the ground stayed at 0 to 1 cm.

## Not scored
Terrace A (ECCC's daily record is still empty for these days) and the HRDPA archive (not read for this run), both named in the snow depth registration.

## Output
```
## 2026-12-12, Kitimat Forest Ave (24 of 24 hourly records)
snow on the ground 0 -> 0 cm (+0)
forecast published 2026-12-12T04:56:01Z: high 1.7, low -2.0, 12.5 mm, rain, Certainty 88, snow share 0.14, snow at 10 to 1 1.8 cm
lead | high (seen) | low (seen) | mm (seen) | Certainty
7 | 3.6 (1.9) | 0.4 (-0.8) | 18.0 (11.8) | 76
6 | 2.6 (1.9) | 0.2 (-0.8) | 11.9 (11.8) | 77
5 | 2.0 (1.9) | -0.2 (-0.8) | 9.9 (11.8) | 88
4 | 1.9 (1.9) | -2.2 (-0.8) | 11.4 (11.8) | 87
3 | 2.0 (1.9) | -1.3 (-0.8) | 13.4 (11.8) | 87
2 | 2.2 (1.9) | -1.2 (-0.8) | 12.1 (11.8) | 88
1 | 1.8 (1.9) | -1.8 (-0.8) | 12.1 (11.8) | 88
high within 2 C: 7 of 7 leads; mean error +0.4 C
hour start UTC | air C | gauge mm | bucket mm | snow cm | 'now' said | forecast hour
12-12T06 | -0.4 | 0 | 0 | 0 | cloudy, cloudy, cloudy, cloudy | cloudy
12-12T07 | -0.2 | 0 | 0 | 0 | cloudy, cloudy, cloudy | cloudy
12-12T08 | 0.0 | 0 | 0 | 0 | cloudy, cloudy | cloudy
12-12T09 | 0.3 | 0 | 0 | 0 | cloudy, partly | cloudy
12-12T10 | 0.0 | 0 | 0 | 0 | partly, partly, cloudy | cloudy
12-12T11 | -0.4 | 0 | 0 | 0 | cloudy, cloudy | cloudy
12-12T12 | -0.1 | 0 | 0 | 0 | cloudy, cloudy | cloudy
12-12T13 | 0.0 | 0 | 0 | 0 | cloudy, cloudy | cloudy
12-12T14 | -0.1 | 0 | 0 | 0 | cloudy, cloudy | cloudy
12-12T15 | 0.0 | 0 | 0 | 0 | cloudy | cloudy
12-12T16 | 0.2 | 0 | 0 | 0 | cloudy, cloudy, cloudy, cloudy | cloudy
12-12T17 | 0.2 | 0 | 0 | 0 | cloudy, cloudy | cloudy
12-12T18 | 0.3 | 0.2 | 0 | 0 | cloudy, cloudy, cloudy, cloudy | cloudy
12-12T19 | 0.7 | 0.3 | 0 | 0 | snow, snow, cloudy, cloudy, cloudy, cloudy | mixed
12-12T20 | 1.1 | 0.1 | 0.8 | 0 | cloudy, cloudy | rain
12-12T21 | 1.4 | 0.2 | 0.4 | 0 | mixed | rain
12-12T22 | 0.5 | 1.4 | 1 | 0 | mixed, mixed, mixed | rain
12-12T23 | 0.1 | 2.5 | 1 | 0 | snow, snow, snow | rain
12-13T00 | 0.1 | 2.1 | 0.6 | 0 | snow, snow | rain
12-13T01 | 0.8 | 2.6 | 0.8 | 1 | snow, snow | rain
12-13T02 | 0.1 | 0.9 | 1.4 | 0 | mixed, snow, snow | rain
12-13T03 | 1.0 | 1.5 | 2.2 | 1 | snow, snow, mixed | rain
12-13T04 | 1.1 | 0.1 | 0.4 | 0 | mixed, mixed | rain
12-13T05 | 1.6 | 0 | 0.6 | 0 | cloudy, rain | rain

## 2026-12-16, Kitimat Forest Ave (24 of 24 hourly records)
snow on the ground 6 -> 23 cm (+17)
forecast published 2026-12-12T04:56:01Z: high 1.7, low -2.7, 12.5 mm, snow, Certainty 77, snow share 0.97, snow at 10 to 1 12.1 cm
lead | high (seen) | low (seen) | mm (seen) | Certainty
7 | 3.7 (0.1) | 1.1 (-0.9) | 15.8 (14.5) | 82
6 | 3.0 (0.1) | -0.8 (-0.9) | 20.3 (14.5) | 79
5 | 1.9 (0.1) | -2.2 (-0.9) | 16.1 (14.5) | 76
4 | 2.2 (0.1) | -2.9 (-0.9) | 18.4 (14.5) | 80
3 | 1.5 (0.1) | -3.5 (-0.9) | 15.0 (14.5) | 83
2 | 2.0 (0.1) | -1.2 (-0.9) | 21.4 (14.5) | 89
1 | 1.6 (0.1) | -1.2 (-0.9) | 17.7 (14.5) | 88
high within 2 C: 4 of 7 leads; mean error +2.2 C
hour start UTC | air C | gauge mm | bucket mm | snow cm | 'now' said | forecast hour
12-16T06 | -0.8 | 0 | 0 | 6 | cloudy | -
12-16T07 | -0.8 | 0 | 0 | 6 | cloudy, cloudy, cloudy | -
12-16T08 | -0.8 | 0 | 0 | 6 | cloudy, cloudy | -
12-16T09 | -0.6 | 0 | 0 | 6 | cloudy, cloudy | -
12-16T10 | -0.5 | 0 | 0 | 6 | cloudy, cloudy, cloudy | -
12-16T11 | -0.8 | 1.3 | 0 | 7 | cloudy, snow | -
12-16T12 | -0.8 | 2.1 | 0 | 10 | snow, snow, snow | -
12-16T13 | -0.8 | 1.5 | 0 | 13 | snow, snow | -
12-16T14 | -0.5 | 1.5 | 0 | 16 | snow, snow | -
12-16T15 | -0.6 | 1.5 | 0 | 17 | snow, snow, snow | -
12-16T16 | -0.5 | 1.6 | 0 | 18 | snow, snow | -
12-16T17 | -0.3 | 1.8 | 0 | 21 | snow | -
12-16T18 | -0.2 | 1.1 | 0 | 20 | snow, snow | -
12-16T19 | 0.0 | 1.0 | 0 | 22 | snow, snow, snow | -
12-16T20 | 0.1 | 0.5 | 0 | 21 | snow | -
12-16T21 | 0.1 | 0.2 | 0 | 21 | cloudy, cloudy, snow | -
12-16T22 | 0.0 | 0.1 | 0 | 21 | cloudy, cloudy, cloudy | -
12-16T23 | -0.1 | 0 | 0.2 | 20 | snow, cloudy | -
12-17T00 | 0.0 | 0 | 0.2 | 21 | cloudy, cloudy | -
12-17T01 | 0.0 | 0.0 | 0 | 23 | cloudy | -
12-17T02 | 0.0 | 0 | 0.2 | 23 | snow, cloudy, cloudy | -
12-17T03 | 0.0 | 0 | 0 | 23 | cloudy, cloudy | -
12-17T04 | 0.0 | 0 | 0 | 23 | cloudy, cloudy | -
12-17T05 | 0.1 | 0.2 | 0 | 23 | cloudy, cloudy | -
```
