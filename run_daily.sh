#!/bin/bash
# Daily job-monitor run, invoked by launchd (see com.jobmonitor.daily.plist)
# instead of GitHub Actions -- runs locally on a residential IP instead of
# shared CI infrastructure, which several target sites' bot-detection (
# Cloudflare/Akamai/Imperva) was flagging as automated traffic.
#
# Scrapes all configured sites and regenerates the Job Radar artifact HTML
# locally. Does NOT push to GitHub or publish the artifact -- publishing
# needs a live Claude session (the Artifact tool isn't callable from a
# standalone script), and git push is pointless while the GitHub account
# is suspended anyway. Both of those still happen, just from the Claude
# session side once it's available.
set -e
cd /Users/morkarniely/GitHub/JobMonitor
PYTHON3=/Library/Frameworks/Python.framework/Versions/3.14/bin/python3

# .env (gitignored, never committed) can hold `export GEMINI_API_KEY=...`
# to re-enable the LLM matcher (matcher_llm.py/matcher.py) -- without it,
# main.py still works fine, it just falls back to keyword-only matching.
[ -f .env ] && source .env

"$PYTHON3" main.py
"$PYTHON3" jobradar_build.py
