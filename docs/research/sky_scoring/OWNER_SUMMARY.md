# Can we get the sky right more often? (plain summary, 11 Dec 2026)

Short version of `docs/ALGORITHM.md`, "Sky scoring" and "Phase 2". Every number comes from `backend/scripts/sky_experiments.py` (output in `phase2_results.md` next to this file). The methods learned from 2024 and 2025 and were tested on 2026 only (341 days a place), which they had never seen. Forecasts made 1 day ahead unless stated. Nothing in the app has changed.

## The answer
- **Yes for "Cloudy with sunny breaks"; not yet for the cloud word itself.**
- The biggest win is telling a grey day with sunny spells from a grey day without any. Our current rule gets "was the sun seen today?" right about 70% of the time. A simple rule gets it right 78 to 89%, and a trained model 82 to 91%.
- With "Cloudy with sunny breaks" added, the sky words would be right on 59 to 74% of days instead of 55 to 60% (four words: Sunny, Partly cloudy, Cloudy with sunny breaks, Cloudy).
- For the three-way word (clear, partly, cloudy), smarter methods gained 2 to 8 points, but the gain at Terrace (85% vs 83%) could be luck. I set the bar before testing (a real gain at both Terrace and Kitimat) and nothing passed it. So our current rule stays for now.

## What we checked against
- **Terrace**: the airport observer's sky reports, every 3 hours in daylight (Environment Canada archive).
- **Kitimat, MK Bay Marina and Lakelse Lake**: the GOES-18 weather satellite's cloud map within 10 km (6 miles), every daylight hour. Weaker than a person looking up, but it agrees with the observer 3 days in 4.
- **A second check on sunshine**: the same satellite's sunlight-at-the-ground product. It agreed with our "sun seen" truth on 80 to 90% of days.
- **No sunshine sensor** exists near Kitimat or MK Bay in any open network. No free source has the low, mid and high cloud history we wanted.

## Results, 1 day ahead, 2026
| Place | Our rule now | Best tested | Partly cloudy days caught (now / best) |
|---|---:|---:|---|
| Terrace | 83% | 85% | 52 / 70 of 86 |
| Kitimat | 81% | 85% | 23 / 30 of 51 |
| MK Bay Marina | 84% | 87% | 25 / 30 of 49 |
| Lakelse Lake | 78% | 86% | 20 / 20 of 35 |

- 2026 was an easier year than 2024 and 2025, so these are higher than last week's 77% and 79%.
- 3 days ahead the smarter methods mostly stop helping.
- Partly cloudy days are still the hardest. The methods that score best overall often get there by saying "cloudy" more, which catches fewer partly cloudy days. Weighting by track record (as for temperature) is the one method that catches more of them at Kitimat and MK Bay.

## "Cloudy with sunny breaks", 1 day ahead, 2026
| Place | Words right now | With a simple rule | Right when it says "sunny breaks" |
|---|---:|---:|---:|
| Terrace | 60% | 73% | 80% |
| Kitimat | 57% | 64% | 80% |
| MK Bay Marina | 59% | 68% | 81% |
| Lakelse Lake | 55% | 59% | 65% |

- **The simple rule**: the day looks cloudy, but enough models show a sunny spell (at Terrace 1 of 9, at the others 2 of 9; set from 2024 and 2025).
- A trained model does a little better overall (Terrace 74%, Lakelse Lake 67%). At Kitimat, though, it says "sunny breaks" twice as often and is right only 70% of those times.

## Does it need the always-on Mac?
- **No.** Training every method for all four places took 10 seconds. Making a day's words takes a fraction of a second. The whole test, start to finish, took 22 seconds.
- It fits in the free GitHub jobs we already plan. Checking each day against the satellite would take a minute or two a night.
- Reading three years of satellite images took about 2 hours, once, for this study only.

## What I recommend (not built; your call)
1. **Add "Cloudy with sunny breaks"** using the simple rule, per place. It is easy to explain and right about 4 times in 5 when it speaks at Terrace, Kitimat and MK Bay.
2. **Keep the cloud word as it is** (the middle of all models) until a method passes the bar I set. Weighting by track record is the best candidate.
3. **Start saving the satellite check every night** once you approve the nightly job, so we can test again on 2027 before saying anything about accuracy in the App Store or the app.
4. **Your decision needed later**: you treated the Terrace 4 Dec approval as covering its sky reports for research. Please confirm it also covers using them in the app.
