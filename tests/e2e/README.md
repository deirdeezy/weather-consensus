# Browser tests

Opens the real page from `web/` in Chromium, at a phone size and a desktop size. Wording, number formats and maths are tested in `tests/web/`, not here.

All data is saved or made up. The clock is frozen. A test fails if the page asks for anything outside this computer that the test did not expect.

## Install

Needs Node 20 or later.

```bash
cd tests/e2e
npm ci
npx playwright install chromium
```

The browser goes to Playwright's own cache folder, not into this repo. On Linux, add `--with-deps` if system libraries are missing.

## Run

```bash
npm test
```

## Run one test

```bash
npx playwright test -g "active warning"
npx playwright test marine.spec.js --project=desktop
```

## See a failure

```bash
npx playwright show-report
npx playwright test -g "active warning" --headed
npx playwright test -g "active warning" --trace on
```

The report has the error and a screenshot. With `--trace on` it also has every step.

## Files

- `site.js`: the frozen clock, the network block and the helpers.
- `data.js`: test data, built from `ios/WeatherConsensusTests/Fixtures/`.
- `server.js`: serves `web/` at `/app/` and the data one level up.
- `*.spec.js`: the tests. A name ending in `@desktop` runs at the desktop size only, as layout does not matter to it.

## Known bugs

None now. To record a bug before it is fixed, write the test and add `test.fail(true, "BUG: ...")` just before the check that fails. It counts as passed while the bug is there. Once the bug is fixed the test fails with "Expected to fail, but passed": delete the `test.fail` line.

## Limits

- Find things by role, label, text or `data-action`, never by CSS class.
