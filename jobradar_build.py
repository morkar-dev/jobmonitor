"""
Regenerates the "Relevant Jobs" artifact HTML from reports/relevant_jobs.md.

Run from the repo root, after the daily scraper (see run_daily.sh) has
updated reports/relevant_jobs.md locally. Writes the finished page to
OUT_PATH -- the caller (currently a live Claude session, since publishing
an Artifact isn't something a standalone script can do on its own) is
responsible for publishing it via the Artifact tool (same file_path/url
each time so it redeploys in place), declaring capabilities={"artifact":
{}} so the page can save new versions of itself when a viewer checks
"Applied".

The page embeds its own data (a JSON array of day/job objects) plus its
own static head (styles) and script (behavior) as JSON "shell" islands.
When a viewer toggles Applied, the page's JS re-renders the body from the
updated data and calls artifact.publish() with a freshly assembled
complete document -- never by serializing the live DOM. A separate daily
step (see jobradar_sync.py) reads back which jobs got marked Applied this
way and writes that into reports/relevant_jobs.md, so the two stay in
sync once a day in both directions.
"""

import html
import json
import os
import re
import tempfile
from datetime import date, datetime, timezone

TRACKER_PATH = "reports/relevant_jobs.md"
# /tmp on macOS/Linux (where the Claude session side expects it); the
# system temp dir on Windows, which has no /tmp. JOBRADAR_OUT overrides.
OUT_PATH = os.environ.get("JOBRADAR_OUT") or os.path.join(
    "/tmp" if os.path.isdir("/tmp") else tempfile.gettempdir(),
    "jobradar_artifact.html",
)

BULLET_RE = re.compile(r"^- \[([ x])\] \*\*(.+?)\*\* — (.+?) \((\d+)%\) — \[link\]\((.+?)\)$")
HEADER_RE = re.compile(r"^## (\d{4}-\d{2}-\d{2})$")


def load_days():
    days = {}
    current = None
    with open(TRACKER_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            hm = HEADER_RE.match(line)
            if hm:
                current = hm.group(1)
                days[current] = []
                continue
            bm = BULLET_RE.match(line.strip())
            if bm and current is not None:
                checked, company, title, score, url = bm.groups()
                days[current].append({
                    "checked": checked == "x",
                    "company": company,
                    "title": title,
                    "score": int(score),
                    "url": url,
                })
    return days


def esc(s):
    return html.escape(s, quote=True)


def job_card_html(job):
    applied_cls = " applied" if job["checked"] else ""
    checked_attr = " checked" if job["checked"] else ""
    status_cls = "status-applied" if job["checked"] else "status-open"
    label_text = "Applied" if job["checked"] else "Not yet applied"
    status = (
        f'<label class="status {status_cls}">'
        f'<input type="checkbox" class="applied-toggle" disabled{checked_attr}>'
        f'<span class="applied-toggle-label">{label_text}</span></label>'
    )
    return f'''<li class="job{applied_cls}" data-url="{esc(job["url"])}">
  <div class="job-main">
    <div class="job-head">
      <span class="company" dir="auto">{esc(job["company"])}</span>
      <span class="score" aria-label="match score">{job["score"]}%</span>
    </div>
    <div class="job-title" dir="auto">{esc(job["title"])}</div>
  </div>
  <div class="job-foot">
    {status}
    <div class="job-actions">
      <button type="button" class="dismiss-btn">Not relevant</button>
      <a class="view-link" href="{esc(job["url"])}" target="_blank" rel="noopener noreferrer">view →</a>
    </div>
  </div>
</li>'''


HEAD_BLOCK = '''<!doctype html>
<title>Job Radar</title>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root {
  --bg: #F3F6F5;
  --surface: #FFFFFF;
  --surface-soft: #EAF0EE;
  --ink: #121A1C;
  --ink-soft: #55656A;
  --border: #D7DEDC;
  --accent: #0E8C7F;
  --accent-strong: #0B6F64;
  --accent-wash: #E3F3F0;
  --score: #AD7A1E;
  --score-wash: #FBF0DD;
  --applied-ink: #7C8B89;
  --danger: #B2523F;
  --danger-wash: #FBEAE6;
  --shadow: 0 1px 2px rgba(18, 26, 28, 0.06), 0 8px 24px -16px rgba(18, 26, 28, 0.25);
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0A1413;
    --surface: #101D1C;
    --surface-soft: #16241F;
    --ink: #E6F1EE;
    --ink-soft: #92ABA6;
    --border: #1E302D;
    --accent: #33D9C2;
    --accent-strong: #1EBBA6;
    --accent-wash: #112826;
    --score: #E4AC55;
    --score-wash: #231c0f;
    --applied-ink: #6C8481;
    --danger: #E08670;
    --danger-wash: #2A1510;
    --shadow: 0 1px 2px rgba(0, 0, 0, 0.4), 0 12px 28px -16px rgba(0, 0, 0, 0.6);
  }
}

:root[data-theme="dark"] {
  --bg: #0A1413;
  --surface: #101D1C;
  --surface-soft: #16241F;
  --ink: #E6F1EE;
  --ink-soft: #92ABA6;
  --border: #1E302D;
  --accent: #33D9C2;
  --accent-strong: #1EBBA6;
  --accent-wash: #112826;
  --score: #E4AC55;
  --score-wash: #231c0f;
  --applied-ink: #6C8481;
  --danger: #E08670;
  --danger-wash: #2A1510;
  --shadow: 0 1px 2px rgba(0, 0, 0, 0.4), 0 12px 28px -16px rgba(0, 0, 0, 0.6);
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
}

.wrap {
  max-width: 760px;
  margin: 0 auto;
  padding: 2.5rem 1.25rem 5rem;
}

header.page-head {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  margin-bottom: 1.75rem;
}

.eyebrow {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.72rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--accent-strong);
  font-weight: 600;
}

h1 {
  margin: 0;
  font-size: 1.9rem;
  font-weight: 700;
  text-wrap: balance;
}

.generated {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.78rem;
  color: var(--ink-soft);
}

.stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.75rem;
  margin: 1.5rem 0 2.25rem;
}

.stat {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 0.9rem 1rem;
  box-shadow: var(--shadow);
}

.stat.hero {
  background: linear-gradient(165deg, var(--accent-wash), var(--surface) 70%);
  border-color: var(--accent);
}

.stat-value {
  font-family: "IBM Plex Mono", monospace;
  font-size: 1.7rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.stat.hero .stat-value { color: var(--accent-strong); }

.stat-label {
  margin-top: 0.3rem;
  font-size: 0.78rem;
  color: var(--ink-soft);
}

.hero-sub {
  margin: 0.9rem 0 0;
  font-size: 0.92rem;
  color: var(--ink-soft);
}

.hero-sub strong { color: var(--ink); font-family: "IBM Plex Mono", monospace; }

.sync-note {
  margin: 0.35rem 0 0;
  font-size: 0.76rem;
  font-family: "IBM Plex Mono", monospace;
  color: var(--ink-soft);
  min-height: 1em;
}

.dismissed-toggle {
  display: block;
  margin: 0.9rem 0 1.75rem;
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.78rem;
  color: var(--ink-soft);
  background: var(--surface-soft);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 0.3rem 0.8rem;
  cursor: pointer;
  transition: color 0.15s ease, border-color 0.15s ease;
}

.dismissed-toggle:hover,
.dismissed-toggle:focus-visible {
  color: var(--ink);
  border-color: var(--ink-soft);
}

.dismissed-toggle[hidden] { display: none; }

.day {
  display: grid;
  grid-template-columns: 96px 1fr;
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.day-rail {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.35rem;
  padding-top: 0.2rem;
}

.day-date {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.82rem;
  color: var(--ink-soft);
  white-space: nowrap;
}

.day[data-today="true"] .day-date {
  color: var(--accent-strong);
  font-weight: 600;
}

.day-badge {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.66rem;
  letter-spacing: 0.08em;
  background: var(--accent);
  color: var(--surface);
  padding: 0.12rem 0.45rem;
  border-radius: 999px;
  font-weight: 600;
}

ul.jobs {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

li.job {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 0.85rem 1rem;
  box-shadow: var(--shadow);
  display: flex;
  flex-direction: column;
  gap: 0.55rem;
}

li.job.applied {
  opacity: 0.72;
}

li.job.dismissed {
  display: none;
}

body.show-dismissed li.job.dismissed {
  display: flex;
  opacity: 0.55;
  border-style: dashed;
}

body.show-dismissed li.job.dismissed .dismiss-btn {
  color: var(--accent-strong);
}

.job-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.75rem;
}

.company {
  font-weight: 600;
  font-size: 0.98rem;
}

.score {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.78rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--score);
  background: var(--score-wash);
  padding: 0.12rem 0.5rem;
  border-radius: 999px;
  white-space: nowrap;
}

.job-title {
  font-size: 0.92rem;
  color: var(--ink-soft);
}

.job-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.status {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.78rem;
  font-family: "IBM Plex Mono", monospace;
  cursor: default;
}

.status:has(.applied-toggle:not(:disabled)) {
  cursor: pointer;
}

.applied-toggle {
  accent-color: var(--accent-strong);
  width: 14px;
  height: 14px;
  margin: 0;
}

.applied-toggle:disabled {
  cursor: default;
  opacity: 0.9;
}

.status-open { color: var(--accent-strong); }
.status-applied { color: var(--applied-ink); }

.job-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.dismiss-btn {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.78rem;
  color: var(--ink-soft);
  background: none;
  border: none;
  padding: 0.2rem 0.2rem;
  cursor: pointer;
  transition: color 0.15s ease;
}

.dismiss-btn:hover,
.dismiss-btn:focus-visible {
  color: var(--danger);
}

.dismiss-btn:focus-visible {
  outline: 2px solid var(--danger);
  outline-offset: 2px;
}

.view-link {
  font-family: "IBM Plex Mono", monospace;
  font-size: 0.8rem;
  color: var(--accent-strong);
  text-decoration: none;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 0.2rem 0.55rem;
  transition: border-color 0.15s ease, color 0.15s ease;
}

.view-link:hover,
.view-link:focus-visible {
  border-color: var(--accent);
  color: var(--accent);
}

.view-link:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.empty {
  color: var(--ink-soft);
  font-style: italic;
}

footer {
  margin-top: 3rem;
  padding-top: 1.25rem;
  border-top: 1px solid var(--border);
  font-size: 0.78rem;
  color: var(--ink-soft);
}

footer code { font-family: "IBM Plex Mono", monospace; }

@media (max-width: 520px) {
  .stats { grid-template-columns: 1fr 1fr; }
  .stat:first-child { grid-column: 1 / -1; }
  .day { grid-template-columns: 1fr; }
  .day-rail { flex-direction: row; align-items: center; }
}
</style>'''


# Pure JS, no Python interpolation inside -- all dynamic data flows through
# the #job-data / #shell-head / #shell-script JSON islands embedded in the
# body, read at runtime. Kept as one literal string (not an f-string) so
# none of this needs brace-escaping.
SCRIPT_BLOCK = r'''<script>
(function () {
  // ---------- "Not relevant" -- per-browser filter, localStorage only ----------
  var DISMISS_KEY = "jobradar:dismissed";

  function loadDismissed() {
    try { return new Set(JSON.parse(localStorage.getItem(DISMISS_KEY) || "[]")); }
    catch (e) { return new Set(); }
  }
  function saveDismissed(set) {
    try { localStorage.setItem(DISMISS_KEY, JSON.stringify(Array.from(set))); }
    catch (e) { /* private mode / storage blocked -- degrade silently */ }
  }
  var dismissed = loadDismissed();

  function renderDismissState() {
    var openCount = 0;
    document.querySelectorAll(".job").forEach(function (card) {
      var url = card.getAttribute("data-url");
      var isDismissed = dismissed.has(url);
      card.classList.toggle("dismissed", isDismissed);
      var btn = card.querySelector(".dismiss-btn");
      if (btn) btn.textContent = isDismissed ? "Restore" : "Not relevant";
      if (!isDismissed && !card.classList.contains("applied")) openCount++;
    });
    var openEl = document.getElementById("stat-open");
    if (openEl) openEl.textContent = String(openCount);
    var toggle = document.getElementById("dismissed-toggle");
    var countEl = document.getElementById("dismissed-count");
    if (countEl) countEl.textContent = String(dismissed.size);
    if (toggle) toggle.hidden = dismissed.size === 0;
  }

  // ---------- Applied -- shared state, synced via the artifact capability ----------
  var jobData = null;
  try { jobData = JSON.parse(document.getElementById("job-data").textContent); }
  catch (e) { jobData = { days: [], generatedAt: "" }; }

  var artifactClient = null;
  var syncReady = false;

  function setSyncNote(text) {
    var note = document.getElementById("sync-note");
    if (note) note.textContent = text;
  }

  function setTogglesEnabled(enabled) {
    document.querySelectorAll(".applied-toggle").forEach(function (cb) {
      cb.disabled = !enabled;
    });
  }

  if (window.claude && typeof window.claude.use === "function") {
    window.claude.use("artifact").then(function (a) {
      artifactClient = a;
      syncReady = !!a;
      setTogglesEnabled(syncReady);
      setSyncNote(syncReady
        ? "Live sync connected -- checking Applied here updates GitHub on the next daily refresh."
        : "Live sync unavailable in this view -- Applied here is read-only; edit on GitHub instead.");
    }).catch(function () {
      setSyncNote("Live sync unavailable in this view -- Applied here is read-only; edit on GitHub instead.");
    });
  } else {
    setSyncNote("Live sync unavailable in this view -- Applied here is read-only; edit on GitHub instead.");
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function renderJobCard(job) {
    var appliedCls = job.applied ? " applied" : "";
    var statusCls = job.applied ? "status-applied" : "status-open";
    var labelText = job.applied ? "Applied" : "Not yet applied";
    var checkedAttr = job.applied ? " checked" : "";
    var disabledAttr = syncReady ? "" : " disabled";
    return '<li class="job' + appliedCls + '" data-url="' + esc(job.url) + '">' +
      '<div class="job-main"><div class="job-head">' +
      '<span class="company" dir="auto">' + esc(job.company) + '</span>' +
      '<span class="score" aria-label="match score">' + job.score + '%</span></div>' +
      '<div class="job-title" dir="auto">' + esc(job.title) + '</div></div>' +
      '<div class="job-foot">' +
      '<label class="status ' + statusCls + '">' +
      '<input type="checkbox" class="applied-toggle"' + disabledAttr + checkedAttr + '>' +
      '<span class="applied-toggle-label">' + labelText + '</span></label>' +
      '<div class="job-actions">' +
      '<button type="button" class="dismiss-btn">Not relevant</button>' +
      '<a class="view-link" href="' + esc(job.url) + '" target="_blank" rel="noopener noreferrer">view →</a>' +
      '</div></div></li>';
  }

  function renderDay(day) {
    var badge = day.isToday ? '<span class="day-badge">NEW</span>' : "";
    var cards = day.jobs.map(renderJobCard).join("");
    return '<section class="day"' + (day.isToday ? ' data-today="true"' : "") + '>' +
      '<div class="day-rail"><span class="day-date">' + esc(day.isToday ? "Today" : day.date) + "</span>" + badge + "</div>" +
      '<ul class="jobs">' + cards + "</ul></section>";
  }

  function computeStats(data) {
    var total = 0, applied = 0, newToday = 0;
    data.days.forEach(function (day) {
      day.jobs.forEach(function (j) { total++; if (j.applied) applied++; });
      if (day.isToday) newToday = day.jobs.length;
    });
    return { total: total, applied: applied, open: total - applied, newToday: newToday };
  }

  function renderBody(data) {
    var stats = computeStats(data);
    var heroSub = data.days.length
      ? (data.days[0].isToday
          ? "Logged today, " + esc(data.days[0].date)
          : "No new matches logged today yet. Most recent: <strong>" + esc(data.days[0].date) + "</strong>")
      : "Nothing in the tracker yet.";
    var historyHtml = data.days.length
      ? data.days.map(renderDay).join("")
      : '<p class="empty">Nothing in the tracker yet.</p>';
    return '<div class="wrap">' +
      '<header class="page-head"><span class="eyebrow">Job Radar · JobMonitor</span><h1>Relevant Jobs</h1>' +
      '<span class="generated">generated ' + esc(data.generatedAt) + "</span></header>" +
      '<div class="stats">' +
      '<div class="stat hero"><div class="stat-value">' + stats.newToday + '</div><div class="stat-label">new today</div></div>' +
      '<div class="stat"><div class="stat-value">' + stats.total + '</div><div class="stat-label">tracked total</div></div>' +
      '<div class="stat"><div class="stat-value" id="stat-open">' + stats.open + '</div><div class="stat-label">not yet applied</div></div>' +
      "</div>" +
      '<p class="hero-sub">' + heroSub + "</p>" +
      '<p id="sync-note" class="sync-note"></p>' +
      '<button type="button" id="dismissed-toggle" class="dismissed-toggle" hidden>' +
      '<span class="dismissed-toggle-label">Show dismissed</span> (<span id="dismissed-count">0</span>)</button>' +
      historyHtml +
      "<footer>Source of truth syncs both ways once a day between this page and the GitHub tracker " +
      "(<code>reports/relevant_jobs.md</code>). Checking Applied here or on GitHub shows up on both after " +
      'the next daily refresh. "Not relevant" is a per-browser filter stored only in this viewer -- it never touches GitHub.</footer>' +
      "</div>";
  }

  function jsonIsland(id, value) {
    var payload = JSON.stringify(value).replace(/</g, "\\u003c");
    return '<script type="application/json" id="' + id + '">' + payload + "<" + "/script>";
  }

  function fullDocument(data) {
    var headHtml = JSON.parse(document.getElementById("shell-head").textContent);
    var scriptHtml = JSON.parse(document.getElementById("shell-script").textContent);
    return headHtml + "\n" + renderBody(data) +
      jsonIsland("job-data", data) +
      jsonIsland("shell-head", headHtml) +
      jsonIsland("shell-script", scriptHtml) +
      "<" + "script>" + scriptHtml + "<" + "/script>";
  }

  document.addEventListener("click", function (e) {
    var dismissBtn = e.target.closest(".dismiss-btn");
    if (dismissBtn) {
      var card = dismissBtn.closest(".job");
      var url = card.getAttribute("data-url");
      if (dismissed.has(url)) dismissed.delete(url);
      else dismissed.add(url);
      saveDismissed(dismissed);
      renderDismissState();
      return;
    }
    if (e.target.closest("#dismissed-toggle")) {
      var showing = document.body.classList.toggle("show-dismissed");
      var label = document.querySelector("#dismissed-toggle .dismissed-toggle-label");
      if (label) label.textContent = showing ? "Hide dismissed" : "Show dismissed";
    }
  });

  document.addEventListener("change", function (e) {
    var cb = e.target.closest(".applied-toggle");
    if (!cb || cb.disabled || !artifactClient) return;
    var card = cb.closest(".job");
    var url = card.getAttribute("data-url");
    var job = null;
    jobData.days.forEach(function (d) {
      d.jobs.forEach(function (j) { if (j.url === url) job = j; });
    });
    if (!job) return;
    var previous = job.applied;
    job.applied = cb.checked;
    setTogglesEnabled(false);
    setSyncNote("Saving…");
    artifactClient.publish(fullDocument(jobData)).catch(function () {
      job.applied = previous;
      cb.checked = previous;
      setTogglesEnabled(true);
      setSyncNote("Couldn't save -- try again.");
    });
  });

  renderDismissState();
})();
</script>'''


def build_body_block(days_data, history_html, stats, hero_sub, generated_at):
    # Shape must match what the client-side JS expects (see renderBody/
    # computeStats/fullDocument in SCRIPT_BLOCK, which all read data.days
    # and data.generatedAt) -- not a bare array of days.
    job_data_json = json.dumps({"days": days_data, "generatedAt": generated_at}).replace("<", "\\u003c")
    head_json = json.dumps(HEAD_BLOCK).replace("<", "\\u003c")
    script_json = json.dumps(SCRIPT_BLOCK).replace("<", "\\u003c")

    return f'''<div class="wrap">
  <header class="page-head">
    <span class="eyebrow">Job Radar · JobMonitor</span>
    <h1>Relevant Jobs</h1>
    <span class="generated">generated {esc(generated_at)}</span>
  </header>

  <div class="stats">
    <div class="stat hero">
      <div class="stat-value">{stats["new_today"]}</div>
      <div class="stat-label">new today</div>
    </div>
    <div class="stat">
      <div class="stat-value">{stats["total"]}</div>
      <div class="stat-label">tracked total</div>
    </div>
    <div class="stat">
      <div class="stat-value" id="stat-open">{stats["open"]}</div>
      <div class="stat-label">not yet applied</div>
    </div>
  </div>
  <p class="hero-sub">{hero_sub}</p>
  <p id="sync-note" class="sync-note"></p>
  <button type="button" id="dismissed-toggle" class="dismissed-toggle" hidden>
    <span class="dismissed-toggle-label">Show dismissed</span> (<span id="dismissed-count">0</span>)
  </button>

  {history_html}

  <footer>
    Source of truth syncs both ways once a day between this page and the GitHub
    tracker (<code>reports/relevant_jobs.md</code>). Checking Applied here or on
    GitHub shows up on both after the next daily refresh. "Not relevant" is a
    per-browser filter stored only in this viewer — it never touches GitHub.
  </footer>
</div>
<script type="application/json" id="job-data">{job_data_json}</script>
<script type="application/json" id="shell-head">{head_json}</script>
<script type="application/json" id="shell-script">{script_json}</script>'''


def main():
    days = load_days()
    dates_desc = sorted(days.keys(), reverse=True)
    today_str = date.today().isoformat()
    new_today = days.get(today_str, [])

    total_jobs = sum(len(v) for v in days.values())
    applied_jobs = sum(1 for v in days.values() for j in v if j["checked"])
    open_jobs = total_jobs - applied_jobs

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # Server-rendered sections for first paint (no JS required to see content).
    sections_html = []
    for d in dates_desc:
        jobs = days[d]
        is_today = d == today_str
        label = "Today" if is_today else d
        cards = "\n".join(job_card_html(j) for j in jobs)
        today_flag = ' data-today="true"' if is_today else ""
        sections_html.append(f'''<section class="day"{today_flag}>
  <div class="day-rail">
    <span class="day-date">{esc(label)}</span>
    {'<span class="day-badge">NEW</span>' if is_today else ''}
  </div>
  <ul class="jobs">
{cards}
  </ul>
</section>''')

    if not new_today:
        most_recent = dates_desc[0] if dates_desc else None
        hero_sub = (
            f'No new matches logged today yet. Most recent: <strong>{esc(most_recent)}</strong>'
            if most_recent else "No matches logged yet."
        )
    else:
        hero_sub = f"Logged today, {esc(today_str)}"

    history_html = "\n".join(sections_html) if sections_html else (
        '<p class="empty">Nothing in the tracker yet.</p>'
    )

    # Same shape the client-side JS works from (see jsonIsland("job-data", ...)).
    days_data = [
        {
            "date": d,
            "isToday": d == today_str,
            "jobs": [
                {
                    "company": j["company"],
                    "title": j["title"],
                    "score": j["score"],
                    "url": j["url"],
                    "applied": j["checked"],
                }
                for j in days[d]
            ],
        }
        for d in dates_desc
    ]
    stats = {"total": total_jobs, "open": open_jobs, "new_today": len(new_today)}

    body_block = build_body_block(days_data, history_html, stats, hero_sub, generated_at)
    page = HEAD_BLOCK + "\n" + body_block + "\n" + SCRIPT_BLOCK + "\n"

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"wrote {OUT_PATH} ({len(new_today)} new today, {total_jobs} total, {applied_jobs} applied)")


if __name__ == "__main__":
    main()
