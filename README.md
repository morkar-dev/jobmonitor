# Job Monitor

Watches a fixed list of career pages, detects newly posted jobs, and scores
each one for "junior developer, center of Israel" compatibility (English +
Hebrew keywords: מתכנת/ת, מפתח/ת, ג'וניור, ללא ניסיון, etc.).

## Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

## First run (creates the baseline)

```bash
python main.py
```

Every job currently listed on each site becomes the "already seen" baseline
(so it won't be re-reported next time), but this first run still evaluates
and prints all of today's jobs that score >=75% compatible, so you don't
lose today's postings.

## Every later run (only reports new postings)

```bash
python main.py
```

Same command — the script checks `data/seen_jobs.json` automatically and
only evaluates/report jobs it hasn't seen on that site before.

## Test a single site

```bash
python main.py --site "HiBob"
```

(name must match an entry in `config.py`)

## Automate it (runs locally, not on GitHub Actions)

The daily run happens on your own computer. Running the scraper from
GitHub Actions' shared IPs got it flagged as bot traffic, so the Actions
workflow is now manual-only. Use **one** machine for the schedule: two
machines would each keep their own `data/seen_jobs.json`.

One-time setup (Python 3.11+):

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt          # Windows: venv\Scripts\pip
venv/bin/python -m playwright install chromium    # Windows: venv\Scripts\python
cp .env.example .env                              # then fill in what you want
```

`.env` settings (all optional): `GEMINI_API_KEY` enables the LLM matcher;
`JOBMONITOR_GIT_SYNC=1` pulls before each run and commits + pushes `data/`
and `reports/` after it.

**Shortcuts (Makefile).** The same steps are wrapped as make targets:

| | macOS | Windows |
|---|---|---|
| First time: setup, install the daily job, run once | `make first-mac` | `make first-windows` |
| Test: run the scheduled job now, follow its log | `make test-mac` | `make test-windows` |
| Renew: reinstall the daily job | `make renew-mac` | `make renew-windows` |

Add `TIME=07:30` to change the daily time (default 09:00 local). macOS
has `make` already; on Windows install it once with
`winget install ezwinports.make` and open a new PowerShell window. The
Windows setup (`scheduling/setup_windows.ps1`) finds a real Python 3.11+
and skips the Microsoft Store `python.exe` shortcut.

Or run the steps by hand:

**macOS (launchd):**

```bash
./scheduling/install_macos.sh          # daily at 09:00 local time
./scheduling/install_macos.sh 7 30     # or pick a time
launchctl kickstart gui/$(id -u)/com.jobmonitor.daily   # test run now
tail -f logs/run_daily.log
./scheduling/install_macos.sh --uninstall
```

A Mac that is asleep at the scheduled time runs the job on wake; one
that is shut down skips that day.

**Windows (Task Scheduler)**, in PowerShell from the repo folder:

```powershell
powershell -ExecutionPolicy Bypass -File scheduling\install_windows.ps1              # 09:00
powershell -ExecutionPolicy Bypass -File scheduling\install_windows.ps1 -Time 07:30
Start-ScheduledTask -TaskName JobMonitorDaily       # test run now
Get-Content logs\run_daily.log -Wait
powershell -ExecutionPolicy Bypass -File scheduling\install_windows.ps1 -Uninstall
```

A missed run (PC off or asleep) starts as soon as possible afterwards.

To run once by hand: `./run_daily.sh` (macOS/Linux) or
`powershell -ExecutionPolicy Bypass -File run_daily.ps1` (Windows).

## How compatibility scoring works

Each job title is checked against three keyword categories:

| Category | Weight | Examples |
|---|---|---|
| role     | 40% | developer, engineer, מתכנת, מפתח |
| level    | 40% | junior, entry level, ג'וניור, ללא ניסיון |
| location | 20% | tel aviv, gush dan, תל אביב, רמת גן |

A job needs **role + level** matched (80%) to clear the 75% bar; location is
a bonus. Tune categories/weights/threshold in `config.py`.

## Notes / limitations

- Most target sites are JS-rendered (React SPAs, Workday), so this uses
  headless Chromium via Playwright — it's slower than plain `requests` but
  works on dynamic pages.
- The extractor is **generic** (grabs job-like links off any page) plus a
  **Workday-specific** extractor (used automatically for
  `*.myworkdayjobs.com` sites, e.g. Cadence). Some heavily custom sites
  (e.g. bank/insurer portals, municipality boards) may need their own
  CSS selector added to `config.py` if the generic extractor picks up too
  much noise or misses postings — flag which ones need tuning after a
  first run and I can add site-specific selectors.
- Be a considerate scraper: don't run this more than a few times a day per
  site, and check each site's `robots.txt` / terms if you plan to automate
  this long-term.
