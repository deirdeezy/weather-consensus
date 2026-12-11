# Weather Consensus: instructions for Codex

Codex works on this repo as a builder. The project lead (a Claude Code session) writes each brief, reviews the branch, and merges, pushes and installs. Codex never does those last three.

## Read first
- `CLAUDE.md`: every rule there applies to you too: writing style, privacy, accuracy claims, external API checks, locked decisions.
- The docs it lists: `docs/BUILD_PLAN.md`, `docs/ALGORITHM.md`, `docs/XCODE.md`, `docs/JSON_SCHEMA.md`, `docs/HOSTING.md`.

## Where you work
- Only in the Codex project's own clone of this repo, on a branch named `chatgpt/<to-do number>-<short-name>` cut from `origin/main`. The lead creates the branch before the job starts.
- Never touch `main`, never push, never merge, never rebase or force anything, never delete branches.
- Commit in small steps with the identity `deirdeezy <69664129+deirdeezy@users.noreply.github.com>`. End each commit message with the line `Co-Authored-By: Codex (GPT-6.2-Astra) <noreply@openai.com>`.

## How you work
- Tests first: write a test that fails on `main`, then the fix.
- Backend: `uv run pytest -q` must pass. Any algorithm change also needs `uv run python backend/scripts/backtest.py` before and after.
- App: build and test with `xcodebuild ... -derivedDataPath .build/dd` (inside this folder, never `~/Library`). Mac tests run with `CODE_SIGNING_ALLOWED=NO`. If the iPhone simulator cannot run in your sandbox, say so; the lead runs those tests.
- New UI text goes in the String Catalog. No em dashes or double hyphens as punctuation anywhere.
- Never call the forecast a "blend" (blends, blended) in anything users see: it sounds like equal weight. Say "weighs", "weighted" or "consensus" (owner, 10 Dec 2026). No explainer sentences under titles; put an i button that opens them.
- No personal details in any file, commit or message: no names, emails (other than the noreply address), home folder paths, usernames or device names. The repo is public.
- No live network calls to weather APIs unless the brief allows them. Never spend money or change any account setting.

## When you finish
End with a short report: the branch, the commits, the tests run with their counts, what you could not check, and anything you were unsure of.
