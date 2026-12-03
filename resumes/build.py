"""Build tailored resume variants (HTML) from one source of truth.
Usage: python3 build.py  -> writes <variant>.html next to this file.
Convert to PDF with print_pdf.sh (headless Edge)."""
import pathlib, html
OUT = pathlib.Path(__file__).parent

CONTACT = "+351 939 441 496 | leandrotyr@gmail.com | github.com/Leeh-Santos | Lisbon, Portugal (open to remote, CET)"
C = {  # verified contract links (Basescan), shortened labels as on original CV
 "fundme": "FundMe buyback engine 0x0109...f8D7", "brb": "$BRB ERC-20 0x07f6...b1a2",
 "nft": "Tiered ERC-721 0x680c...355a", "stake": "Staking 0x9206...2BE3", "flip": "Flip 0xDd5c...ae62"}

AUDIT = ("SMART CONTRACT SECURITY RESEARCHER", "Cantina / Sherlock | Competitive audit contests | 2026 - Present", [
 "Review production Solidity codebases in public audit contests under time constraints, targeting access control, accounting and reward-distribution logic, oracle assumptions, reentrancy and upgradeability risks.",
 "Validate findings with Foundry proof-of-concept tests and submit written vulnerability reports with severity classification, impact analysis and remediation guidance."])

MARKETS = ["Engineered a protocol-owned liquidity mechanism splitting contributions 80/20 between Uniswap V3 buybacks and LP provision, programmatically growing on-chain reserves with each transaction.",
 "Integrated Chainlink price feeds for USD/ETH conversion with staleness checks, and shipped upgradeable ERC-721 loyalty NFTs (Bronze to Silver to Gold, bonus rewards up to 10%) with fully on-chain SVG metadata (no IPFS dependency).",
 "Conducted internal security review identifying and remediating reentrancy, access control and oracle manipulation risks; reduced gas ~18% on the core buyback path through storage packing and SLOAD caching."]
STAKING = ["Built a fixed-rate staking contract (20% base APR, NFT-tiered boosts up to 30%) using time-weighted reward accrual for fair pro-rata distribution regardless of stake timing.",
 "Implemented snapshot-based compounding on re-stakes, emergency withdrawal paths, and a segregated reward-pool architecture that isolates staked principal from reward solvency risk.",
 "Integrated cross-contract ERC-721 tier detection to compute personalized APR per user without requiring NFT custody transfer."]
FLIP = ["Built a 1v1 peer-to-peer coin-flip game wagered in $BRB: both stakes escrowed on-chain, each side decided by its own Chainlink VRF v2.5 request for verifiable, unmanipulable randomness.",
 "Settled payouts in a VRF callback designed never to revert: failed transfers fall back to pull-based withdrawals, and late VRF responses for already-refunded games are safely ignored.",
 "Added timeout-based refunds for unmatched games and stalled VRF requests, an O(1) swap-and-pop on-chain lobby, and balance-delta checks that reject fee-on-transfer tokens so every pot reconciles exactly."]
FRONT = ["Built and shipped React/Vite frontends with wagmi/viem and TypeScript wired to the deployed contracts: wallet and chain handling, full transaction lifecycle, live on-chain reads and human-readable revert messages."]

FOUNDEVER = ("TECH ADVISOR & TESTER - LIBREVIEW PLATFORM", "Foundever (Abbott, Spanish campaign) | August 2018 - Present", [
 "Diagnose and resolve platform failures on an enterprise-scale healthcare data product, working from system logs and error reports through to root cause.",
 "Developed a systematic debugging methodology and authored detailed technical reports on system performance and reliability that engineering acts on.",
 "Run UX/UI and regression testing for new releases, reporting defects with precise reproduction steps and environment data."])
EARLY = [("ENGLISH TEACHER & SALES CONSULTANT", "CNA - Cultural Norte Americano | January 2018 - July 2018", ["Designed instructional material and delivered training to multilingual learners; led enrollment campaigns that increased registrations."]),
 ("MISSIONARY VOLUNTEER", "The Church of Jesus Christ of Latter-day Saints | January 2016 - January 2018", ["Led teams across diverse cultural contexts toward measurable goals; developed communication and resilience under demanding conditions."])]

VARIANTS = {
 "security": dict(
  title="SMART CONTRACT SECURITY RESEARCHER",
  summary="Security-minded Solidity engineer and competitive auditor (Cantina, Sherlock) who has also shipped and secured his own DeFi protocol on Base Mainnet: a Uniswap V3 buyback/POL engine, NFT-tiered staking and a Chainlink VRF wagering game. Builder's view of attack surface: reentrancy, oracle staleness/manipulation, reward-accounting drift, VRF callback griefing and fee-on-transfer token edge cases. Writes Foundry PoCs, fuzz and invariant tests, and clear severity-ranked reports, backed by 8 years of root-cause analysis on an enterprise healthcare platform.",
  skills=[("Security", "Manual review, Foundry PoCs, fuzz & invariant testing; reentrancy, access control, oracle staleness/manipulation, MEV-aware design, accounting & reward-distribution bugs, upgradeability, gas optimization; competitive auditing (Cantina, Sherlock)"),
          ("Languages", "Solidity, TypeScript, JavaScript, Python, C, C++"),
          ("Tooling", "Foundry (forge, cast, anvil), Hardhat, OpenZeppelin, ethers.js, viem, Git"),
          ("DeFi & Standards", "Uniswap V3 (swaps, oracles, LP), Chainlink (price feeds, VRF v2.5), ERC-20, ERC-721, ERC-4626, EVM (Ethereum, Base L2), tokenomics & mechanism design"),
          ("Infra / Frontend", "Docker, PostgreSQL, Nginx, Linux; React, wagmi")],
  audit_first=True,
  builder_title="FOUNDER & SMART CONTRACT DEVELOPER (DESIGNED, SHIPPED AND SECURED)"),
 "protocol": dict(
  title="SMART CONTRACT / PROTOCOL ENGINEER",
  summary="Solidity engineer who designed, built, tested and shipped a three-product DeFi ecosystem live on Base Mainnet: a Uniswap V3 buyback and protocol-owned-liquidity engine, time-weighted NFT-tiered staking, and a Chainlink VRF peer-to-peer wagering game. Comfortable owning protocol work end to end, from mechanism design and tokenomics to Foundry tests, deployment scripts and React/wagmi frontends. Competitive auditor on Cantina and Sherlock, so contracts are written with the attacker in mind.",
  skills=[("Smart Contracts", "Solidity, Foundry (forge, cast, anvil), Hardhat, OpenZeppelin; fuzz & invariant testing; gas optimization (storage packing, SLOAD caching)"),
          ("DeFi & Standards", "Uniswap V3 (swaps, oracles, LP), Chainlink (price feeds, VRF v2.5), ERC-20, ERC-721 (on-chain SVG), ERC-4626, staking & reward accounting, POL/buyback mechanisms, EVM (Ethereum, Base L2)"),
          ("Security", "Reentrancy, access control, oracle staleness checks, MEV-aware design, pull-payment patterns; competitive auditing (Cantina, Sherlock)"),
          ("Languages", "Solidity, TypeScript, JavaScript, Python, C, C++"),
          ("Frontend / Infra", "React, Vite, wagmi, viem, ethers.js; Docker, PostgreSQL, Nginx, Linux, Git")],
  audit_first=False, builder_title="FOUNDER & SMART CONTRACT DEVELOPER"),
 "fullstack": dict(
  title="WEB3 FULL-STACK / SOLUTIONS ENGINEER",
  summary="Full-stack web3 engineer who shipped three live dApps on Base Mainnet end to end: Solidity contracts (Uniswap V3, Chainlink, ERC-20/721 staking) plus React/Vite + wagmi/viem + TypeScript frontends handling wallets, chains, transaction lifecycle and readable reverts. 8 years in a customer-facing technical role on an enterprise healthcare platform, diagnosing production issues from logs to root cause and writing reports engineering acts on. Trilingual (Portuguese, English C1, Spanish C1).",
  skills=[("Frontend", "React, Vite, TypeScript, wagmi, viem, ethers.js; wallet & chain handling, tx lifecycle UX"),
          ("Smart Contracts", "Solidity, Foundry, Hardhat, OpenZeppelin; Uniswap V3, Chainlink (feeds, VRF), ERC-20/721/4626, EVM (Ethereum, Base L2)"),
          ("Backend / Infra", "Python, Django, Web3.py, PostgreSQL, Docker & Compose, Nginx, HashiCorp Vault, Linux, Git"),
          ("Customer & Debugging", "Production troubleshooting from logs, root-cause analysis, regression/UAT testing, technical writing, customer communication in PT/EN/ES"),
          ("Security", "Competitive auditing (Cantina, Sherlock), reentrancy, access control, oracle checks")],
  audit_first=False, builder_title="FOUNDER & FULL-STACK WEB3 DEVELOPER", front_first=True),
}

CSS = """@page{size:A4;margin:12mm 14mm}body{font-family:Lato,Carlito,Calibri,Arial,sans-serif;font-size:9.6pt;color:#222;line-height:1.32}
h1{text-align:center;color:#1f3a5f;margin:0;font-size:20pt;letter-spacing:.5px}.t{text-align:center;font-weight:bold;color:#444;margin:2px 0}.c{text-align:center;color:#555;font-size:9pt;margin-bottom:6px}
h2{color:#1f3a5f;font-size:11.5pt;border-bottom:1.6px solid #1f3a5f;margin:9px 0 4px;padding-bottom:1px}h3{font-size:9.8pt;margin:6px 0 0}h4{font-size:9.6pt;margin:4px 0 0;color:#333}
.m{font-style:italic;color:#1f3a5f;font-size:9pt}ul{margin:2px 0 2px 16px;padding:0}li{margin:1px 0}p{margin:2px 0}.v{font-size:8.8pt}.v b{color:#333}"""

def ul(items): return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items) + "</ul>"
def job(t, m, items): return f"<h3>{t}</h3><div class=m>{html.escape(m)}</div>{ul(items)}"

def render(v, skills=None):
    """Return resume HTML for variant dict v; `skills` overrides the skills list (used for JD tailoring)."""
    skills_list = skills if skills is not None else v["skills"]
    prods = [("Brabo Markets - brabomarkets.com (Base Mainnet)", f"{C['fundme']} | {C['brb']} | {C['nft']}", MARKETS),
             ("Brabo Staking - brabostaking.com (Base Mainnet)", C["stake"], STAKING),
             ("Brabo Flip - brabomarkets.com (Base Mainnet)", C["flip"], FLIP)]
    if v.get("front_first"): prods.insert(0, ("dApp Frontends (React/Vite, wagmi/viem, TypeScript)", None, FRONT))
    else: prods.append(("dApp Frontends", None, FRONT))
    b = "".join(f"<h4>{t}</h4>" + (f"<p class=v><b>Verified contracts:</b> {html.escape(c)}</p>" if c else "") + ul(i) for t, c, i in prods)
    brabo = f"<h3>{v['builder_title']}</h3><div class=m>Brabo Ecosystem | brabomarkets.com / brabostaking.com | Base Mainnet | 2024 - Present</div>" + ul(["Built solo, end to end: scoping, architecture, contracts, tests, deployment scripts and frontends for all three products, from first commit to mainnet."]) + b
    exp = ([job(*AUDIT), brabo] if v["audit_first"] else [brabo, job(*AUDIT)]) + [job(*FOUNDEVER)] + [job(*e) for e in EARLY]
    skills = "".join(f"<p><b>{k}:</b> {html.escape(s)}</p>" for k, s in skills_list)
    doc = f"""<!DOCTYPE html><html><head><meta charset=utf-8><title>Leandro Santos - {v['title'].title()}</title><style>{CSS}</style></head><body>
<h1>LEANDRO SANTOS</h1><div class=t>{v['title']}</div><div class=c>{html.escape(CONTACT)}</div>
<h2>SUMMARY</h2><p>{html.escape(v['summary'])}</p><h2>TECHNICAL SKILLS</h2>{skills}<h2>EXPERIENCE</h2>{''.join(exp)}
<h2>PROJECTS</h2><h3>PINGPONG TOURNAMENT - FULL-STACK WEB2/WEB3 SPA</h3><p>Single-page application for local tournament management with a hybrid Web2/Web3 architecture that securely writes and retrieves match data from any EVM-compatible chain. Containerised deployment with managed secrets.</p><p class=v><b>Stack:</b> Python, Django, PostgreSQL, Nginx, Docker Compose, HashiCorp Vault, Web3.py, Solidity</p>
<h2>EDUCATION</h2><p>42 Lisbon - Software Engineering Common Core (RNCP Level 6 / Bachelor's equivalent) | 2025</p><p>Burnsville High School - Minnesota, USA | 2015</p>
<h2>LANGUAGES</h2><p>Portuguese - native | English - C1 | Spanish - C1</p></body></html>"""
    return doc

if __name__ == "__main__":
    for n, v in VARIANTS.items(): (OUT / f"Leandro-Santos-CV-{n}.html").write_text(render(v))
    print("built", list(VARIANTS))
