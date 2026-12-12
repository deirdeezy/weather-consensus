# Always-on Mac mini with an external SSD: setup guide

**What this is.** A home Mac mini that stays on, with a 2 TB external SSD split into two drives; our data goes only on the one named DevData. It takes over the jobs that need a machine that never sleeps or that use a lot of data, so the lead's laptop and GitHub's free runners don't have to. Cost: $0 beyond electricity. Planned start: Monday 14 Dec 2026.

**Who does what.** The owner does Part A, at the Mac mini, about 20 to 30 minutes (the SSD is already formatted): anything that needs a password, a click in System Settings or a download. The lead does everything after that, over the home network (Part B), and reports back. Nothing in this file names the Mac, its user account or its network address; those stay in the lead's private notes.

## What will run on it

| Order | Job | Why on the mini | Needs the owner |
|---|---|---|---|
| 1 | HRDPA rain map saver (moves from the laptop) | Runs twice a day; the laptop sleeps and travels | No |
| 2 | Research runs (backtests, sky batches) | Long downloads; keeps the laptop free | No |
| 3 | Our own copy of Open-Meteo, as a trial (from Monday) | No daily call limit for research; scoring every BC grid point later | No (the lead asks before it uses more than 500 GB) |
| 4 | Backup route for the hourly refresh | Locked plan: take over after 6 hours without fresh data | Yes: approve a repo key (later, not Monday) |

Not on the mini: GitHub Actions stays the main route. GitHub's own docs say a self-hosted runner should almost never be used with a public repository, because a fork or pull request could run code on it ([GitHub, Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use)). So the backup route (job 4) will be a plain scheduled job on the mini, not a GitHub runner.

## Part A: the owner, at the Mac mini (Monday)

### A1. The SSD (done: formatted and split into two drives)
The owner has already formatted the SSD and split it into two drives. **The lead uses only the one named `DevData`.** The lead never reads, writes or lists files on the other drive.

Quick check, about 2 minutes:
1. The SSD is plugged into a port on the **back** of the Mac mini, with its own cable. No hub or dock.
2. In Finder, **DevData** shows under Locations.
3. Open **Disk Utility** (Applications > Utilities), click **DevData**, and check:
   - Format says **APFS**. (If it says anything else, tell the lead before going on.)
   - Note whether it says **Encrypted**. Either is fine. If DevData is encrypted, it may not open by itself after a restart until you unlock it, so tell the lead and the jobs will wait for it.
4. Nothing personal on DevData: everything the lead puts there is public weather data and code. No passwords or keys go on it.

### A2. Keep it awake and coming back on its own
**System Settings > Energy** (wording from [Apple's Mac User Guide](https://support.apple.com/guide/mac-help/mchlp1168/mac)):
1. **Prevent automatic sleeping when the display is off:** on.
2. **Put hard disks to sleep when possible:** off.
3. **Wake for network access:** on.
4. **Start up automatically after a power failure:** on.
   - If you see **Start up when power is connected** instead (macOS 26.5 or later, Mac mini from 2024 on), set it to **Always** ([Apple](https://support.apple.com/125517)).

### A3. Stop surprise restarts
**System Settings > General > Software Update > (i) beside Automatic updates:**
1. **Download new updates when available:** on.
2. **Install macOS updates:** off. You install them yourself when convenient; the lead will remind you.
3. **Install Security Responses and system files:** leave on.

Why: if FileVault is on, a restarted Mac waits for your password before any job runs (see A6).

### A4. Keep the SSD out of indexing and backups
1. **System Settings > Spotlight** > Search Privacy (or Privacy): click **+** and add **DevData**. This stops constant indexing of millions of data files.
2. If you use Time Machine: **System Settings > General > Time Machine > Options**: add **DevData** to the excluded items. All of it can be downloaded again.

### A5. Let the lead connect
1. **System Settings > General > Sharing > Remote Login:** on.
2. Click **(i)** beside it. **Allow access for: Only these users:** your account only.
3. Use an **Ethernet cable** if you can. Wi-Fi works, but wired is more reliable for the restart unlock in A6.
4. Tell the lead "Remote Login is on". The lead opens a Terminal tab on the laptop that asks for the Mac mini's password **once**; you type it. After that the lead connects with a key, not your password.

### A6. After a restart (FileVault)
- If FileVault is on (**System Settings > Privacy & Security > FileVault**), keep it on. After a restart, no job runs until the Mac is unlocked.
- On macOS 26 and later with Apple silicon and Remote Login on, the Mac can be unlocked over the network after a restart ([Apple Platform Security](https://support.apple.com/guide/security/sec8447f5049/web)). The lead will set up a one-line unlock you run from the laptop; you type the password.
- Or just log in at the Mac mini.

### A7. Install the tools (these need your password)
Open **Terminal** on the Mac mini and run each line, one at a time:

1. Apple's command line tools (click **Install** in the window that opens):
   ```bash
   xcode-select --install
   ```
2. Homebrew (it asks for your password; at the end, run the two or three "Next steps" lines it prints):
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
3. Our tools:
   ```bash
   brew install git uv gh
   ```
4. Apple's `container` tool, which runs Open-Meteo. It needs Apple silicon and is supported on macOS 26 ([apple/container](https://github.com/apple/container)):
   - Open https://github.com/apple/container/releases, download the newest **signed .pkg** from the top release, and double-click it (it asks for your password).
   - Then run this and answer **Y** if it offers to install a kernel:
   ```bash
   container system start
   ```
5. Tell the lead "tools installed". You're done.

## Part B: the lead, over the network (Monday and after)

### B1. Check and set up (Monday)
- Read the chip, macOS version, DevData's size and free space, and that `/Volumes/DevData` is mounted. Touch nothing outside DevData except the tools in A7.
- Clone the repo to `/Volumes/DevData/weather-consensus` (a local disk, never iCloud or Google Drive), `uv sync`, and run the tests.
- Folders on the SSD: `weather-consensus/` (code), `weather-consensus/data/` (cache and archive, git-ignored), `open-meteo/` (trial data).
- Every job checks that `/Volumes/DevData` is mounted before it starts, and logs and stops if it isn't, so nothing writes to the internal disk by mistake.

### B2. Move the HRDPA saver (Monday)
- Copy the saved rain maps (about 1 GB, 12 Nov on) from the laptop to the SSD.
- Install the same twice-a-day job on the mini and wait for one good run.
- Then remove the laptop's job: `launchctl bootout gui/$(id -u)/com.weatherconsensus.hrdpa-archive`.
- Growth: about 1 GB a month, so about 12 GB a year.

### B3. Research runs (from Monday)
Backtests and sky batches run on the mini.

Both Macs share the home internet address, and Open-Meteo counts its free daily limit (10,000 calls) per address. So moving research to the mini does not add calls: the lead keeps one budget for both Macs. Only B4 removes the limit.

### B4. Open-Meteo on the mini (trial, starts Monday 14 Dec; owner decision 12 Dec 2026)
- Start small: one model first, for a day, to measure how much it downloads a day and how much disk it uses. Then add the other 8 if the numbers are reasonable. If your internet plan has a monthly data cap, tell the lead.
- Run Open-Meteo's own server image (`ghcr.io/open-meteo/open-meteo`, linux/arm64) with Apple `container`, data on the SSD. Load only our models and the variables we use, from Open-Meteo's public AWS bucket ([AWS Open Data registry](https://registry.opendata.aws/open-meteo/)).
- Before running it, the lead re-reads the current setup guide in the official repository ([open-meteo/open-meteo](https://github.com/open-meteo/open-meteo)), because the commands have changed between versions.
- Pass test for the trial:
  1. Kitimat's forecast from the mini matches api.open-meteo.com for all 9 models.
  2. Disk use measured for a month of runs.
  3. It keeps up with new runs on its own.
- Open-Meteo's guide suggests about 150 GB for a typical setup; ours should be less. The lead asks the owner before it goes over 500 GB.
- Licence: the server code is AGPLv3; we run it unmodified for our own scripts only, and no app user connects to it. The data stays CC BY 4.0 with the Open-Meteo credit.

### B5. Backup route for the hourly refresh (later; asks the owner first)
- A scheduled job on the mini checks the published files. If there has been no fresh pull for 6 hours, it runs the same refresh and publish steps and pushes the result.
- It needs a key that can push to this one repository only (a GitHub deploy key). Adding it is a repo settings change, so the lead asks first.

## Space plan for DevData

| Use | Expected |
|---|---|
| HRDPA rain maps | about 12 GB a year |
| Research downloads (`data/cache/`) | under 100 GB |
| Open-Meteo trial | measured in B4; lead asks before 500 GB |
| Free | at least half of DevData kept free (the lead measures DevData's size in B1 and resizes the Open-Meteo trial to fit) |

## Daily check (lead, no owner action)
- The lead looks at the mini's job logs when it does the morning status, and tells you only if something needs you, for example "the Mac mini restarted and needs unlocking".
- If the mini is off for a day, nothing users see breaks: GitHub Actions still runs the hourly and nightly jobs. Only the rain-map saving pauses (ECCC keeps about 30 days, so a gap of a few days is caught up).

## Undo
- **Remove a job:** `launchctl bootout gui/$(id -u)/<job name>`.
- **Stop Open-Meteo:** `container stop` with its name, then delete `/Volumes/DevData/open-meteo`.
- **The SSD itself:** no other Mac depends on it. Removing our work means deleting the `weather-consensus` and `open-meteo` folders on DevData; the other drive is never touched.
