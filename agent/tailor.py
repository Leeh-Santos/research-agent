"""Per-job tailoring: pick CV variant, reorder skills by the JD, render PDF, write a cover letter.
Tailoring NEVER adds facts: it only selects, orders and emphasises content already in resumes/build.py."""
import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("cvbuild", ROOT / "resumes" / "build.py")
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)


def pick_variant(job):
    t = job["title"].lower()
    if re.search(r"secur|audit|research|triag|vulnerab", t):
        return "security"
    if re.search(r"front|full|solution|support|customer|devrel|advocate|integration|product engineer", t):
        return "fullstack"
    return "protocol"


def _keywords(desc):
    words = re.findall(r"[a-z0-9][a-z0-9.+#/-]{1,}", desc.lower())
    return set(words)


def tailored_skills(variant, desc):
    """Reorder skill groups and the items inside each group so JD-matching items come first."""
    kw = _keywords(desc)
    low = desc.lower()

    def hit(item):
        it = item.lower().strip()
        core = re.sub(r"\(.*?\)", "", it).strip()
        return 1 if (core and (core in low or any(w in kw for w in re.findall(r"[a-z0-9-]{3,}", core)))) else 0

    groups = []
    for name, items in cv.VARIANTS[variant]["skills"]:
        parts = [p.strip() for p in re.split(r",(?![^()]*\))", items)]
        parts.sort(key=lambda p: -hit(p))  # stable: keeps original order among equals
        groups.append((name, ", ".join(parts), sum(hit(p) for p in parts)))
    groups.sort(key=lambda g: -g[2])
    return [(n, s) for n, s, _ in groups]


def resume_pdf(job, out_dir, browser):
    variant = pick_variant(job)
    v = dict(cv.VARIANTS[variant])
    html = cv.render(v, skills=tailored_skills(variant, job["description"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "resume.html").write_text(html)
    pdf = out_dir / "Leandro-Santos-CV.pdf"
    page = browser.new_page()
    page.set_content(html, wait_until="load")
    page.pdf(path=str(pdf), format="A4", print_background=True, prefer_css_page_size=True)
    page.close()
    return pdf, variant


# Truthful strength statements, each tagged with JD keywords that make it relevant.
STRENGTHS = [
    (r"solidity|smart contract|evm|protocol", "I designed, built and shipped three products live on Base Mainnet solo, end to end: a Uniswap V3 buyback and protocol-owned-liquidity engine, a time-weighted NFT-tiered staking contract, and a Chainlink VRF v2.5 peer-to-peer wager game. All contracts are verified on Basescan."),
    (r"secur|audit|vulnerab|exploit|threat", "I compete in Cantina and Sherlock audit contests, reviewing production Solidity for access-control, accounting, oracle and reentrancy bugs, and I validate findings with Foundry proof-of-concept tests and severity-ranked reports."),
    (r"oracle|chainlink|price feed|randomness|vrf", "I've integrated Chainlink price feeds with staleness checks and Chainlink VRF v2.5. My VRF callbacks are built never to revert, falling back to pull-based withdrawals and ignoring late responses for refunded games."),
    (r"defi|lending|staking|amm|liquidity|tokenomics|mechanism", "I've designed DeFi mechanisms from scratch: an 80/20 buyback/LP split that grows protocol-owned liquidity, and staking with time-weighted accrual and a segregated reward pool that isolates principal from reward solvency risk."),
    (r"gas|optimi[sz]", "I cut gas on my core buyback path by about 18% through storage packing and SLOAD caching."),
    (r"test|fuzz|invariant|foundry|qa|quality", "I test with Foundry, including fuzz and invariant tests, and I have years of regression and UAT testing behind me."),
    (r"front|react|typescript|wagmi|viem|ui|dapp|full", "I built the React/Vite + wagmi/viem + TypeScript frontends for my contracts, covering wallet and chain handling, the full transaction lifecycle and human-readable revert messages."),
    (r"support|customer|debug|troubleshoot|incident|solutions|client|integrat", "For 8 years I've diagnosed production failures on Abbott's enterprise LibreView platform, from logs and error reports to root cause, and written technical reports that engineering acts on."),
    (r"docker|backend|python|postgres|infra|devops|api", "I've shipped containerised services with Python/Django, PostgreSQL, Nginx, Docker Compose and HashiCorp Vault, including a hybrid Web2/Web3 app that writes to any EVM chain."),
    (r"spanish|portuguese|language|international|global|emea|latam", "I work in Portuguese (native), English (C1) and Spanish (C1)."),
]


def cover_letter(job, variant):
    d = (job["title"] + " " + job["description"]).lower()
    scored = sorted(STRENGTHS, key=lambda s: -len(re.findall(s[0], d)))
    picks = [s for _, s in scored[:4]]
    company = job.get("company_name") or job["company"]
    company = company if not re.fullmatch(r"[a-z0-9.-]+", company) else company.replace("-", " ").title()
    remote = "I'm based in Lisbon, Portugal (CET/WET) and work well in remote, async teams."
    return (f"Dear {company} Hiring Team,\n\n" +
            (f"I'd like to be considered for a smart contract or engineering role at {company}. "
             if re.search(r"general|open application|create your own", job["title"], re.I)
             else f"I'm applying for the {job['title']} role. ") + picks[0] + "\n\n" + " ".join(picks[1:]) + "\n\n"
            f"{remote} I'd welcome the chance to talk about how I can contribute to {company}.\n\n"
            "Best regards,\nLeandro Santos\n+351 939 441 496 | leandrotyr@gmail.com | github.com/Leeh-Santos\n")
