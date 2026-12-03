"""Discover currently open jobs from public ATS job-board APIs and score them for fit."""
import concurrent.futures as cf
import datetime as dt
import html
import json
import pathlib
import re
import urllib.request

HERE = pathlib.Path(__file__).parent
UA = {"User-Agent": "Mozilla/5.0 (job-finder personal agent)"}


def _get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
            return json.load(r)
    except Exception:
        return None


def _strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()


def ashby(slug):
    d = _get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true")
    out = []
    for j in (d or {}).get("jobs", []):
        locs = [j.get("location") or ""] + [a.get("location") or "" for a in j.get("secondaryLocations") or []]
        out.append(dict(ats="ashby", company=j.get("organizationName") or slug, slug=slug, title=j.get("title", ""),
                        location=" | ".join(l for l in locs if l), remote=bool(j.get("isRemote")),
                        url=j.get("jobUrl"), apply_url=(j.get("applyUrl") or (j.get("jobUrl", "") + "/application")),
                        posted=(j.get("publishedAt") or "")[:10], description=j.get("descriptionPlain") or ""))
    return out


def greenhouse(slug):
    d = _get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    out = []
    for j in (d or {}).get("jobs", []):
        host = "job-boards.eu.greenhouse.io" if "eu.greenhouse" in (j.get("absolute_url") or "") else "job-boards.greenhouse.io"
        canon = f"https://{host}/{slug}/jobs/{j['id']}"
        embed = f"https://{host}/embed/job_app?for={slug}&token={j['id']}"  # works even when the board redirects to a company site
        out.append(dict(ats="gh", company=(j.get("company_name") or slug), slug=slug, title=j.get("title", ""),
                        location=(j.get("location") or {}).get("name") or "", remote=False,
                        url=j.get("absolute_url") or canon, apply_url=embed,
                        posted=(j.get("first_published") or j.get("updated_at") or "")[:10],
                        description=_strip(j.get("content"))))
    return out


def lever(slug):
    out = []
    for host in ("api.lever.co", "api.eu.lever.co"):
        d = _get(f"https://{host}/v0/postings/{slug}?mode=json")
        if not isinstance(d, list):
            continue
        for j in d:
            cats = j.get("categories") or {}
            desc = (j.get("descriptionPlain") or "") + " " + " ".join(_strip(l.get("content")) for l in j.get("lists", []))
            out.append(dict(ats="lever", company=slug, slug=slug, title=j.get("text", ""),
                            location=" | ".join(cats.get("allLocations") or [cats.get("location") or ""]),
                            remote=(j.get("workplaceType") == "remote"), url=j.get("hostedUrl"),
                            apply_url=j.get("applyUrl") or (j.get("hostedUrl", "") + "/apply"),
                            posted=dt.datetime.utcfromtimestamp(j.get("createdAt", 0) / 1000).strftime("%Y-%m-%d"),
                            description=desc))
    return out


FETCH = {"ashby": ashby, "gh": greenhouse, "lever": lever}

# ---------------- fit scoring ----------------
ROLE = re.compile(r"solidity|smart contract|protocol engineer|security (researcher|engineer|analyst)|auditor|blockchain|web3|"
                  r"on-?chain|defi|evm|front-?end|full[- ]?stack|devrel|developer relations|developer advocate|"
                  r"solutions engineer|support engineer|customer .*engineer|integration engineer|software engineer|"
                  r"general (engineering )?application|general opening|open application|engineer|junior|graduate|intern|triag", re.I)
SENIOR = re.compile(r"\b(senior|sr\.?|staff|principal|lead|head|director|manager|vp|chief|architect|expert)\b", re.I)
SENIOR_OK = re.compile(r"blockchain security expert", re.I)  # CertiK's "expert" track titles are open-level
NON_TECH = re.compile(r"animat|video|creative|editor|illustrat|product intern|product (owner|analyst)|sales|account exec|legal|counsel|financ|marketing|recruit|people|compliance|design|business dev|"
                      r"partner|treasury|\btax|talent|controller|analyst(?!.*security)|community|product manager|risk|"
                      r"kyc|aml|trader|quant|data scien|data engineer|database|machine learning|\bml\b|\bai\b|mobile|ios|android|\bjava\b|golang|"
                      r"\brust\b|c\+\+|kotlin|devops|sre|site reliab|hardware|firmware|mechanical|payroll|copywriter|assistant|"
                      r"operations|\bnode\b|infrastructure|platform engineer|analytics|consultant|expansion", re.I)
GEO_OK = re.compile(r"remote|anywhere|worldwide|global|portugal|lisbon|lisboa|porto|emea|europe|\beu\b", re.I)
GEO_BAD = re.compile(r"remote\s*[-(,]?\s*(us|usa|united states|u\.s\.|canada|north america|americas|latam|apac|india|asia)\b|"
                     r"\b(us|usa|united states|canada)\s*(\(remote\)|/\s*remote)", re.I)
EU_COUNTRY = re.compile(r"spain|france|germany|netherlands|ireland|italy|poland|romania|czech|austria|belgium|switzerland|"
                        r"denmark|sweden|finland|greece|croatia|slovenia|bulgaria|hungary|serbia|united kingdom|\buk\b|london|paris|berlin|madrid|barcelona|amsterdam|prague|lisbon|porto", re.I)
SKILLS = ["solidity", "foundry", "hardhat", "evm", "ethereum", "smart contract", "defi", "uniswap", "chainlink", "erc-20",
          "erc20", "erc-721", "erc721", "erc-4626", "audit", "security", "vulnerab", "fuzz", "invariant", "typescript",
          "react", "wagmi", "viem", "ethers", "web3", "oracle", "staking", "base", "l2", "rollup", "python", "docker",
          "postgres", "support", "debug", "customer", "junior", "entry", "graduate", "early career"]


def years_required(desc):
    nums = [int(n) for n in re.findall(r"(\d{1,2})\s*\+?\s*(?:-\s*\d+\s*)?years", desc, re.I) if int(n) < 20]
    return min(nums) if nums else None


def evaluate(job, max_age_days=240, max_years=3):
    """Return (ok, score, reason)."""
    t, loc, d = job["title"], job["location"], job["description"]
    if not ROLE.search(t):
        return False, 0, "title not a target role"
    if SENIOR.search(t) and not SENIOR_OK.search(t):
        return False, 0, "senior title"
    if NON_TECH.search(t):
        return False, 0, "non-target function"
    if re.search(r",\s*(ny|wa|ca|tx|ma|il|fl|co)\b|new york|san francisco|seattle|bay area", loc, re.I) and not re.search(r"europe|emea|portugal|worldwide|global|anywhere", loc, re.I):
        return False, 0, f"US-located: {loc}"
    if re.search(r"deep experience (with|in) (go|rust)|proficien\w* in (rust|go)\b|strong (rust|go)\b|solana programs|anchor framework", d, re.I) and "solidity" not in d.lower():
        return False, 0, "Rust/Go-first role"
    remote_desc = re.search(r"fully remote|remote-first|work from anywhere|100% remote|remote \(europe|remote within europe", d, re.I)
    if not (GEO_OK.search(loc) or (job["remote"] and not loc.strip()) or (remote_desc and EU_COUNTRY.search(loc))):
        return False, 0, f"location: {loc}"
    if re.search(r"remote\s*[-(]?\s*(uk|united kingdom|germany|france|spain|poland|romania|brazil)\b", loc, re.I) and not re.search(r"portugal|europe|emea|worldwide|global|anywhere", loc, re.I):
        return False, 0, f"country-restricted remote: {loc}"
    if GEO_BAD.search(loc) and not re.search(r"europe|emea|portugal|worldwide|global|anywhere", loc, re.I):
        return False, 0, f"region-restricted remote: {loc}"
    yrs = years_required(d)
    if yrs is not None and yrs > max_years:
        return False, 0, f"asks {yrs}+ years"
    text = (t + " " + d).lower()
    score = sum(1 for s in SKILLS if s in text)
    if re.search(r"solidity|smart contract", text):
        score += 5
    if re.search(r"junior|entry|graduate|early.career|intern|associate", t, re.I):
        score += 4
    if re.search(r"portugal|lisbon|lisboa", loc, re.I):
        score += 3
    if re.search(r"general (engineering )?application|general opening|open application", t, re.I):
        score += 7  # evergreen talent-pool postings at crypto companies
    if re.search(r"solutions engineer|support engineer|customer .*engineer|integration engineer|devrel|developer (relations|advocate)", t, re.I):
        score += 3
    if score < 6:
        return False, score, "weak skills match"
    return True, score, "ok"


def discover(log=print):
    entries = [l.strip().split(":", 1) for l in (HERE / "companies.txt").read_text().splitlines()
               if l.strip() and not l.startswith("#")]
    jobs = []
    with cf.ThreadPoolExecutor(24) as ex:
        for res in ex.map(lambda e: FETCH[e[0]](e[1]), entries):
            jobs += res
    log(f"discover: {len(jobs)} open postings across {len(entries)} boards")
    picked = []
    for j in jobs:
        ok, score, why = evaluate(j)
        if ok:
            j["score"] = score
            picked.append(j)
    picked.sort(key=lambda j: (-j["score"], "engineering" not in j["title"].lower()))
    # one evergreen "general application" per company is enough
    seen, out = set(), []
    for j in picked:
        if re.search(r"general|open application|create your own", j["title"], re.I):
            if j["slug"] in seen:
                continue
            seen.add(j["slug"])
        out.append(j)
    picked = out
    log(f"discover: {len(picked)} pass fit filters")
    return picked
