"""Job application agent: discover -> tailor -> apply -> record.

  .venv/bin/python agent/run.py               # live: applies automatically (default max 8 per run)
  .venv/bin/python agent/run.py --dry-run     # fill forms but never click submit
  .venv/bin/python agent/run.py --max 3 --headless
"""
import argparse
import datetime as dt
import json
import pathlib
import random
import re
import sys
import time
import traceback

import yaml
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import forms  # noqa: E402
import sources  # noqa: E402
import tailor  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
AGENT = ROOT / "agent"
STATE = AGENT / "state.json"
OUT = AGENT / "applications"
APPLIED_MD = ROOT / "already-applied-list.md"
MANUAL_MD = ROOT / "needs-manual.md"
LOG = AGENT / "agent.log"


def log(msg):
    line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(st):
    STATE.write_text(json.dumps(st, indent=1, sort_keys=True))
    write_reports(st)


def job_key(job):
    return f'{job["ats"]}:{job["slug"]}:{job["apply_url"]}'


def write_reports(st):
    applied = sorted((v for v in st.values() if v["status"] == "applied"), key=lambda v: v["date"], reverse=True)
    rows = "\n".join(f'| {v["date"]} | {v["company"]} | {v["title"]} | {v["location"][:40]} | {v["variant"]} | [posting]({v["url"]}) | `{v["files"]}` |'
                     for v in applied)
    APPLIED_MD.write_text(
        "# Already applied: submitted automatically by the job agent\n\n"
        "Only jobs where the site showed a **submission confirmation** are listed here.\n\n"
        f"_Total: {len(applied)} · last updated {dt.datetime.now():%Y-%m-%d %H:%M}_\n\n"
        "| Date | Company | Role | Location | CV variant | Link | Files sent |\n|---|---|---|---|---|---|---|\n" + rows + "\n")
    manual = sorted((v for v in st.values() if v["status"] in ("needs_manual", "failed")), key=lambda v: v["date"], reverse=True)
    rows = "\n".join(f'| {v["date"]} | {v["company"]} | {v["title"]} | {v["status"]} | {" ".join(v["detail"].split())[:300].replace("|", "/")} | [apply]({v["apply_url"]}) | `{v["files"]}` |'
                     for v in manual)
    MANUAL_MD.write_text(
        "# Needs your attention\n\n"
        "The agent couldn't finish these. Either a required question has no answer in `agent/profile.yaml` "
        "(add one and the next run retries automatically), or the site asked for a CAPTCHA or email code (apply by hand with the files listed).\n\n"
        "| Date | Company | Role | Status | Why | Link | Prepared files |\n|---|---|---|---|---|---|---|\n" + rows + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="fill forms but do not submit")
    ap.add_argument("--max", type=int, default=8, help="max application attempts this run")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--retry", action="store_true", help="retry skipped/failed jobs now (e.g. after editing profile.yaml)")
    ap.add_argument("--only", help="regex: only jobs whose company/title matches")
    args = ap.parse_args()

    profile = yaml.safe_load((AGENT / "profile.yaml").read_text())
    st = load_state()
    jobs = sources.discover(log)
    if args.only:
        jobs = [j for j in jobs if re.search(args.only, j["company"] + " " + j["title"], re.I)]

    def eligible(j):
        prev = st.get(job_key(j))
        if not prev:
            return True
        if prev["status"] == "applied":
            return False
        if prev["status"] == "needs_manual" and "CAPTCHA" in prev["detail"]:
            return False
        # retry unanswered-question / failed jobs at most once a day (profile may have new answers)
        return prev["date"] < dt.date.today().isoformat() or args.dry_run or args.retry

    queue = [j for j in jobs if eligible(j)][: args.max]
    log(f"queue: {len(queue)} jobs (dry_run={args.dry_run})")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless, args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        for j in queue:
            folder = OUT / re.sub(r"[^a-zA-Z0-9]+", "-", f'{j["slug"]}-{j["title"]}')[:80].strip("-")
            rec = dict(company=j["company"], title=j["title"], location=j["location"], url=j["url"], apply_url=j["apply_url"],
                       date=dt.date.today().isoformat(), files=str(folder.relative_to(ROOT)), variant="", status="", detail="")
            try:
                pdf, variant = tailor.resume_pdf(j, folder, browser)
                letter = tailor.cover_letter(j, variant)
                (folder / "cover-letter.txt").write_text(letter)
                (folder / "job.json").write_text(json.dumps({k: v for k, v in j.items() if k != "description"}, indent=1))
                (folder / "job-description.txt").write_text(j["description"])
                rec["variant"] = variant
                page = ctx.new_page()
                status, detail = forms.fill_and_submit(page, j, profile, pdf, letter, submit=not args.dry_run, log=log)
                try:
                    page.screenshot(path=str(folder / f"{status}.png"), full_page=True)
                except Exception:
                    pass
                page.close()
            except Exception as e:  # noqa: BLE001
                status, detail = "failed", f"{type(e).__name__}: {str(e)[:200]}"
                (folder / "error.txt").write_text(traceback.format_exc())
            rec.update(status=status, detail=detail)
            log(f"{status.upper():12} {j['company']} | {j['title']} | {detail[:160]}")
            if not args.dry_run:
                st[job_key(j)] = rec
                save_state(st)
            time.sleep(random.uniform(20, 45) if not args.dry_run else 2)  # be polite to the job boards
        browser.close()
    write_reports(st)
    log("done")


if __name__ == "__main__":
    main()
