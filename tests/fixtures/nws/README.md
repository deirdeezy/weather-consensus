# US National Weather Service replies

Real replies from `https://api.weather.gov/alerts/active?point=<lat>,<lon>&status=actual`, saved unchanged on
25 Dec 2026 between 17:58 and 18:00 UTC (US government open data,
https://www.weather.gov/documentation/services-web-api). They are old warnings, for tests only.

- `southern-erie-ny.json`, `lake-tahoe-ca.json`, `phoenix-az.json`: warnings in effect.
- `none-new-york.json`: a good reply with nothing in effect.
- `refused-outside-us.json`: the HTTP 400 body for a point outside the US.
- `expected.json`: what the website and the Swift app must both read from them, in the order shown. The words are
  checked against the replies themselves, character for character.
