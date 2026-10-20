"""
Pushes "Applied" state from the published artifact back into
reports/relevant_jobs.md -- the other half of the daily two-way sync
(jobradar_build.py handles the local-tracker -> artifact direction).

Usage:
    python3 jobradar_sync.py applied_urls.json

applied_urls.json is a JSON array of job URLs the artifact currently shows
as Applied (extract these by reading the published artifact's HTML via
the Artifact tool and pulling out the "job-data" JSON island's
{days: [{jobs: [{url, applied}]}]} structure, keeping only entries where
applied is true).

For each URL in that list whose line in relevant_jobs.md is still
unchecked ("- [ ]"), flips it to checked ("- [x]"). Never unchecks
anything -- this sync is monotonic toward Applied, matching how the
artifact's own UI works (no "un-apply" control). Prints how many lines
changed; the caller is responsible for committing/pushing to GitHub once
that's available again (git access is currently suspended -- this script
only touches the local file either way).
"""

import json
import re
import sys

TRACKER_PATH = "reports/relevant_jobs.md"

BULLET_RE = re.compile(r"^(- \[)([ x])(\] \*\*.+?\*\* — .+? \(\d+%\) — \[link\]\()(.+?)(\))$")


def main():
    if len(sys.argv) != 2:
        print("usage: jobradar_sync.py applied_urls.json", file=sys.stderr)
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        applied_urls = set(json.load(f))

    with open(TRACKER_PATH, encoding="utf-8") as f:
        lines = f.readlines()

    changed = 0
    out_lines = []
    for line in lines:
        m = BULLET_RE.match(line.rstrip("\n"))
        if m and m.group(2) == " " and m.group(4) in applied_urls:
            new_line = m.group(1) + "x" + m.group(3) + m.group(4) + m.group(5) + "\n"
            out_lines.append(new_line)
            changed += 1
        else:
            out_lines.append(line)

    if changed:
        with open(TRACKER_PATH, "w", encoding="utf-8") as f:
            f.writelines(out_lines)

    print(f"{changed} job(s) newly marked Applied from the artifact")


if __name__ == "__main__":
    main()
