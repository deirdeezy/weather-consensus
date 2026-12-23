# Mac self-updater

Keeps the Mac app current on a Mac that has Xcode and a signing file, without anyone running a command.

- Every 15 minutes it asks GitHub whether `ios/` on `main` changed. If not, it stops there.
- If it did, it builds the app on that Mac, checks its signature, swaps it into `/Applications` and reopens it if it was open.
- The previous version is kept and put back if the swap fails. A version that does not build is skipped and the installed app stays.
- It waits when a laptop is under 40% battery and not plugged in.

Set up once: `install.sh`. Log: `~/Library/Application Support/CedarSkyUpdater/updater.log`. The removal command is at the top of `install.sh`.

Trial runs: `CEDAR_HOME`, `CEDAR_REPO` and `CEDAR_APP` point `update.sh` at another folder, repository and app name.
