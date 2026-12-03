#!/usr/bin/env bash
# Daily entry point for the job-application agent (used by cron). Extra args are passed through.
cd "$(dirname "$0")"
export DISPLAY="${DISPLAY:-:0}"   # WSLg display: a visible browser passes reCAPTCHA more reliably
exec .venv/bin/python agent/run.py --max "${MAX_APPLICATIONS:-8}" "$@" >> agent/cron.log 2>&1
