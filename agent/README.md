# Job application agent

Finds open junior/early-career blockchain and web3 roles (remote, EU or Portugal), tailors your CV and a cover letter to each job
description, fills in the application form and **submits it automatically**. Every confirmed submission is
added to `../already-applied-list.md`.

## Run it
```bash
./run-agent.sh                                     # live, up to 8 applications
.venv/bin/python agent/run.py --dry-run            # fill forms, never submit (screenshots in agent/applications/)
.venv/bin/python agent/run.py --only "trezor|helius" --max 2
```

## Schedule it daily (Windows Task Scheduler, runs inside WSL)
Run once in a Windows terminal (PowerShell):
```
schtasks /Create /F /SC DAILY /ST 10:00 /TN JobFinderAgent /TR "wsl.exe -d Ubuntu -- bash -lc /home/learodri/job-finder/run-agent.sh"
```
Replace `Ubuntu` with your distro name (`wsl -l`). To remove it: `schtasks /Delete /TN JobFinderAgent /F`.

## How it works
| Step | File | What it does |
|---|---|---|
| Discover | `sources.py`, `companies.txt` | Reads public Ashby, Greenhouse and Lever job-board APIs for ~75 crypto companies (live postings only) and filters them by title, seniority, location, years required and how well they match your skills |
| Tailor | `tailor.py` → `resumes/build.py` | Picks the CV variant (security, protocol or fullstack), moves the skills that match the job description to the top, renders a PDF and builds a cover letter from **true statements only** |
| Apply | `forms.py` | Fills the form with Playwright. Answers come **only** from `profile.yaml` |
| Record | `run.py` | `already-applied-list.md` (confirmed only) · `needs-manual.md` · `agent/state.json` · `agent/agent.log` · files sent in `agent/applications/<job>/` |

## Safety rules (by design)
- **No invented answers.** If a required question isn't covered by `profile.yaml`, the job is not submitted. The question is logged in `needs-manual.md`; add an answer and the next run (the next day) retries it.
- **No invented experience.** Tailoring only reorders and selects facts already on your CV.
- Before clicking Submit, the agent reads the form back and refuses to submit if any required field is empty.
- **Human checks are never bypassed.** If a site asks for a CAPTCHA or an emailed verification code (Greenhouse does this), the job goes to `needs-manual.md` with the prepared files ready.
- A job counts as applied only when the site shows a confirmation. Each job is applied to at most once (tracked in `state.json`).
- Applications are spaced 20–45 seconds apart, with a cap per run.

## Unlocking more jobs
Most skipped jobs ask for things only you can answer. Fill these in `profile.yaml`:
`linkedin`, `eu_work_authorized`, `us_work_authorized`, `needs_sponsorship`, `salary_expectation`, `notice_period`,
`open_to_relocation`, `willing_onsite_hybrid`, `twitter`.
