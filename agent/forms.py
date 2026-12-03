"""Fill and submit Ashby / Greenhouse / Lever application forms with Playwright.

Safety rules baked in:
  * answers come only from profile.yaml (+ the generated resume/cover letter);
  * if any REQUIRED question can't be answered, nothing is submitted;
  * CAPTCHA challenges / email security codes are never bypassed: the job is marked needs-manual;
  * a job counts as applied only when the site shows a confirmation.
"""
import re
import time

# JS helpers: find the *question title* for a control by walking up the DOM and taking the nearest
# label/legend/title element that precedes it and does not itself wrap an input (option labels do).
JS_HELPERS = r"""
const clean = s => (s || "").replace(/\s+/g, " ").trim();
const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
const TITLE_SEL = "label, legend, .application-label, [class*=question-title], [class*=QuestionTitle], [class*=label]";
function titleEl(el) {
  if (el.id) { const x = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (x && !x.querySelector("input")) return x; }
  if (el.tagName === "FIELDSET") {
    const own = [...el.querySelectorAll("legend, [class*=question-title], .application-label, label")].find(c => !c.querySelector("input,textarea,select,button") && clean(c.innerText));
    if (own) return own;
  }
  if (el.getAttribute && el.getAttribute("aria-labelledby")) {
    const x = document.getElementById(el.getAttribute("aria-labelledby").split(" ")[0]); if (x && clean(x.innerText)) return x;
  }
  let node = el;
  for (let d = 0; d < 7 && node; d++, node = node.parentElement) {
    const cands = [...node.querySelectorAll(TITLE_SEL)].filter(c => !c.contains(el) && !el.contains(c) && !c.querySelector("input,textarea,select,button")
        && (c.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) && clean(c.innerText));
    if (cands.length) return cands[cands.length - 1];
  }
  return null;
}
function titleFor(el) {
  const t = titleEl(el);
  return t ? clean(t.innerText) : clean((el.getAttribute && el.getAttribute("aria-label")) || el.placeholder || el.name || "");
}
function reqTitle(el) {
  const t = titleEl(el);
  return !!t && (/required/i.test(t.className || "") || /[*✱]/.test(t.innerText || ""));
}
const starred = t => /[*✱]/.test(t || "");
"""

COLLECT_JS = "() => {" + JS_HELPERS + r"""
  const out = []; let i = 0;
  for (const e of document.querySelectorAll("input, textarea, select")) {
    const type = (e.type || e.tagName).toLowerCase();
    if (["hidden", "submit", "button", "image", "reset"].includes(type)) continue;
    if ((e.name || "").startsWith("g-recaptcha") || (e.name || "").startsWith("h-captcha") || /iti-\d+__search/.test(e.id || "")) continue;
    if (type !== "file" && !vis(e) && !["radio", "checkbox"].includes(type)) continue;
    if (e.getAttribute("aria-hidden") === "true" || /requiredInput/.test(e.className || "")) continue;
    const isOpt = (type === "radio" || type === "checkbox");
    let label, optLabel = "", group = "";
    if (isOpt) {
      optLabel = clean((e.closest("label") || document.querySelector(`label[for="${CSS.escape(e.id || "_")}"]`) || {}).innerText || "");
      if (!optLabel) { const oc = e.closest("[class*=option]"); if (oc) optLabel = clean(oc.innerText); }
      if (!optLabel && e.name && !/^[0-9a-f-]{20,}$/.test(e.name) && !/[\[\]]/.test(e.name)) optLabel = e.name;
      if (!optLabel) optLabel = clean(e.value);
      const holder = e.closest("fieldset") || e.closest("label") || e;
      group = titleFor(holder);
      label = group;
    } else {
      label = titleFor(e);
    }
    const req = e.required || e.getAttribute("aria-required") === "true" || starred(label) || reqTitle(isOpt ? (e.closest("fieldset") || e) : e);
    e.setAttribute("data-ja", String(i));
    let options = [];
    if (e.tagName === "SELECT") options = [...e.options].map(o => clean(o.text)).filter(t => t && !/^select/i.test(t));
    out.push({ i: i++, tag: e.tagName, type, name: e.name || "", id: e.id || "", label: label.slice(0, 300), required: !!req,
               options, optLabel, group: group.slice(0, 300),
               combobox: e.getAttribute("role") === "combobox" || /select__input/.test(e.className || ""), value: e.value || "" });
  }
  return out;
}"""

YESNO_JS = "() => {" + JS_HELPERS + r"""
  const out = []; let i = 0;
  for (const yes of [...document.querySelectorAll("button")].filter(b => /^yes$/i.test(clean(b.innerText)))) {
    const par = yes.parentElement;
    const no = [...par.querySelectorAll("button")].find(b => /^no$/i.test(clean(b.innerText)));
    if (!no) continue;
    par.setAttribute("data-jayn", String(i));
    const t = titleFor(par);
    out.push({ i: i++, label: t.slice(0, 300), required: starred(t) || reqTitle(par) });
  }
  return out;
}"""

# After filling: list required controls that are still empty (the last line of defence before submit).
VERIFY_JS = "() => {" + JS_HELPERS + r"""
  const miss = []; const radios = {};
  for (const e of document.querySelectorAll("input, textarea, select")) {
    const type = (e.type || e.tagName).toLowerCase();
    if (["hidden", "submit", "button", "image", "reset", "file", "search"].includes(type)) continue;
    if ((e.name || "").startsWith("g-recaptcha") || (e.name || "").startsWith("h-captcha")) continue;
    if (type === "radio" || type === "checkbox") {
      const holder = e.closest("fieldset") || e.closest("label") || e;
      const t = titleFor(holder); const key = (type === "checkbox" ? "cb" : e.name) + "|" + t;
      radios[key] = radios[key] || { t, req: false, any: false, n: 0 };
      radios[key].req = radios[key].req || e.required || starred(t) || reqTitle(holder); radios[key].any = radios[key].any || e.checked; radios[key].n++;
      continue;
    }
    if (!vis(e)) continue;
    const t = titleFor(e);
    if ((e.required || e.getAttribute("aria-required") === "true" || starred(t) || reqTitle(e)) && !clean(e.value)) miss.push(t);
  }
  for (const r of Object.values(radios)) if (r.req && !r.any && r.n > 1) miss.push(r.t);
  return miss;
}"""


def _letter_pdf(page, text, path):
    import html as _h
    p = page.context.new_page()
    p.set_content("<html><body style='font-family:Arial;font-size:11pt;line-height:1.45;margin:30mm 22mm'>"
                  + "".join(f"<p>{_h.escape(x).replace(chr(10), '<br>')}</p>" for x in text.split("\n\n")) + "</body></html>")
    p.pdf(path=str(path), format="A4")
    p.close()


class Answerer:
    def __init__(self, profile, cover_text):
        self.p = profile
        paras = [x for x in cover_text.strip().split("\n\n") if x.strip()]
        body = [x for x in paras if not re.match(r"(dear|best regards|kind regards|sincerely)", x.strip(), re.I)]
        self.cover = "\n\n".join(body) if body else cover_text
        P = profile
        g = lambda k: (P.get(k) or "").strip()
        # (regex on label, answer) — order matters; first match wins.
        # Specific questions first (may be long sentences) ...
        self.rules = [
            (r"notice period|start date|when can you start|availability to start|earliest", g("notice_period")),
            (r"salary|compensation expect|pay expect|desired (pay|comp)|rate expect|hourly rate", g("salary_expectation")),
            (r"authori[sz]ed to work.*(united states|u\.s\.|\bus\b|usa)|work.*(united states|\bus\b).*authori", g("us_work_authorized")),
            (r"authori[sz]ed to work|right to work|work permit|eligible to work|legally (able|permitted)", g("eu_work_authorized")),
            (r"sponsor", g("needs_sponsorship")),
            (r"consult(ing|ant)? contract|contractor (agreement|basis)|b2b|freelance", g("open_to_contractor")),
            (r"tax resident|tax residen", g("tax_residency")),
            (r"relocat", g("open_to_relocation")),
            (r"on-?site|hybrid|in (the )?office|commut", g("willing_onsite_hybrid")),
            (r"your current location|where (are )?you (will )?(be )?(currently )?(based|located|living|working from)", g("location")),
        ]
        # ... then short identity fields, only for short labels (<= 8 words) so helper text can't trigger them
        self.short_rules = [
            (r"preferred (first )?name", g("first_name")),
            (r"first name|given name", g("first_name")),
            (r"last name|surname|family name", g("last_name")),
            (r"^(your )?(full |legal |full legal )?name\b", g("name")),
            (r"e-?mail", g("email")),
            (r"phone|mobile|telephone", g("phone")),
            (r"linkedin.*(website|portfolio)|(website|portfolio).*linkedin", g("linkedin") or g("github")),
            (r"linkedin", g("linkedin")),
            (r"github", g("github")),
            (r"twitter|\bx\.com\b|x handle|x/twitter", g("twitter")),
            (r"portfolio|website|personal (site|web)|other (link|url)|^urls", g("website") or g("github")),
            (r"^(current|present) (company|employer)|^company$|^org$|^organi[sz]ation", g("current_company")),
            (r"^(current|present) (title|role|position)", g("current_title")),
            (r"country of residence|^country|which country", g("country")),
            (r"\bcity\b", g("city")),
            (r"^location|^where are you (based|located)|^current location", g("location")),
        ]
        for a in profile.get("answers") or []:
            self.rules.append((a["match"], str(a.get("answer") or "").strip()))
        facts = profile.get("facts") or {}
        self.rules += [
            (r"web3 experience|blockchain experience|crypto experience|experience (with|in) (web3|crypto|blockchain|smart contract|solidity|defi)", facts.get("web3_experience")),
            (r"knowledge of (smart contract|blockchain|web3|solidity|security)|describe your (experience|knowledge)", facts.get("web3_experience")),
            (r"identify with (our|the) mission|our mission|why (us|this company)", self.cover),
            (r"main skills|key skills|your skills|technical skills|strongest skills|tech stack", facts.get("skills")),
            (r"what would you (like to )?work on|what .*(want|like) to (work|build)|which (team|area)|role .*interested in", facts.get("work_on")),
            (r"proud|accomplish|achievement|something you('ve| have) built|project you", facts.get("proud_project")),
            (r"cover letter|why (do|are|would|should)|great (match|fit)|good fit|why .*(interest|join|want|apply)|what (excites|interests|draws)|motivat|tell us (about|why)|additional (info|information|comments)|anything else", self.cover),
        ]

    IDENTITY = re.compile(r"name|e-?mail|phone|mobile|linkedin|github|website|portfolio|personal web|location|city|country|"
                          r"how did you|where did you|hear about", re.I)

    def answer(self, label, required=True):
        L = label.lower()
        if re.search(r"recommend(ing)? (someone|them)|refer(ring)? (someone|a friend)|person you('re| are) (recommending|referring)", L) \
                and not re.match(r"\s*(full )?name|\s*e-?mail", L):
            return None  # questions about a third party: never fill
        head = re.split(r"[*✱?]|\.\s", L, maxsplit=1)[0] or L  # the question's own wording, not helper text
        if not required and len(head) > 70 and not re.search(r"why|cover letter|additional|anything else|tell us", head):
            return None  # long optional question we don't clearly understand: leave blank
        rules = self.rules + (self.short_rules if len(head.split()) <= 8 else [])
        for rx, ans in rules:
            if re.search(rx, head):
                if not required and not ans:
                    return None
                return ans or None
        return None


def _in_range(opt, n):
    o = opt.lower()
    m = re.search(r"(\d+)\s*(?:-|to|–)\s*(\d+)", o)
    if m:
        return int(m.group(1)) <= n < int(m.group(2)) or (n == int(m.group(2)) and "less" not in o)
    m = re.search(r"(\d+)\s*\+|more than (\d+)|over (\d+)", o)
    if m:
        return n >= int(next(g for g in m.groups() if g))
    m = re.search(r"less than (\d+)|under (\d+)", o)
    if m:
        return n < int(next(g for g in m.groups() if g))
    return False


def best_option(options, answer):
    a = answer.lower().strip()
    if re.fullmatch(r"\d+", a):
        for o in options:
            if _in_range(o, int(a)):
                return o
    for o in options:
        if o.lower() == a:
            return o
    for o in options:
        if o.lower().startswith(a) or a.startswith(o.lower()):
            return o
    if a in ("yes", "no"):
        for o in options:
            if o.lower().startswith(a):
                return o
    if "decline" in a:
        for o in options:
            if re.search(r"decline|prefer not|don.?t wish|not to (say|disclose)", o, re.I):
                return o
    for o in options:
        if a in o.lower() or o.lower() in a:
            return o
    return None


CONFIRM = re.compile(r"thank(s| you)[^.]{0,60}(appl|submi|interest)|success\W+.{0,80}(submit|application)|appreciate you taking the time to submit|application (has been |was )?(submitted|received)|"
                     r"successfully (submitted|applied)|we('ve| have) received your application|you('ve| have) applied", re.I)
BLOCKED = re.compile(r"security code|verification code|verify (that )?you('re| are) (a )?human|captcha|"
                     r"flagged as (spam|possible spam)|suspicious|too many (requests|applications)", re.I)


def fill_and_submit(page, job, profile, resume_pdf, cover_text, submit=True, log=print):
    """Return (status, detail). status in {applied, needs_manual, failed, dry_run}."""
    page.goto(job["apply_url"], wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except Exception:
        pass
    time.sleep(2)
    if job["ats"] == "lever" and "/apply" not in page.url:
        page.goto(job["url"].rstrip("/") + "/apply", wait_until="networkidle")
    if job["ats"] == "ashby":
        tab = page.locator("a:has-text('Application'), button:has-text('Application')").first
        if tab.count():
            try:
                tab.click(timeout=3000)
                time.sleep(1.5)
            except Exception:
                pass

    ans = Answerer(profile, cover_text)
    unresolved, filled = [], []

    # 1) files: resume + cover letter upload slots (re-scan after every upload: the form may re-render)
    done_kinds = set()
    for _ in range(4):
        fields = page.evaluate(COLLECT_JS)
        todo = None
        for f in [f for f in fields if f["type"] == "file"]:
            lab = (f["label"] + " " + f["id"] + " " + f["name"]).lower()
            if "autofill" in lab:
                continue
            kind = "cover" if "cover" in lab else ("resume" if re.search(r"resume|cv|attach|upload", lab) or "resume" not in done_kinds else None)
            if kind and kind not in done_kinds:
                todo = (f, kind)
                break
        if not todo:
            break
        f, kind = todo
        path = resume_pdf
        if kind == "cover":
            path = resume_pdf.parent / "Cover-Letter-Leandro-Santos.pdf"
            _letter_pdf(page, cover_text, path)
        page.locator(f'[data-ja="{f["i"]}"]').set_input_files(str(path), timeout=10000)
        done_kinds.add(kind)
        filled.append(kind)
        time.sleep(4)  # some ATSs parse the resume and autofill; let it settle
    if "resume" not in done_kinds:
        body = page.inner_text("body")
        m = re.search(r"(apply|application)[^.]{0,80}(through|via|at|using) (the following )?(link|form|page)[^h]{0,40}(https?://\S+)", body, re.I)
        return "needs_manual", ("Employer asks to apply via external link: " + m.group(5)) if m else "No resume upload field on the form"
    fields = page.evaluate(COLLECT_JS)

    # 2) radio / checkbox groups
    groups = {}
    for f in fields:
        if f["type"] in ("radio", "checkbox"):
            gk = ("cb", f["group"]) if (f["type"] == "checkbox" and f["group"]) else (f["name"], f["group"])
            groups.setdefault(gk, []).append(f)
    for key, opts in groups.items():
        label = opts[0]["group"] or opts[0]["label"]
        req = any(o["required"] for o in opts)
        if len(opts) == 1 and opts[0]["type"] == "checkbox" and opts[0]["optLabel"].lower() in ("on", "") and job["ats"] == "ashby":
            continue  # hidden input behind an Ashby Yes/No button pair: handled in step 3
        if len(opts) == 1 and opts[0]["type"] == "checkbox":
            # single consent / acknowledgement checkbox
            if re.search(r"agree|consent|acknowledge|privacy|terms|confirm|accurate|true", (opts[0]["optLabel"] + " " + label), re.I):
                page.locator(f'[data-ja="{opts[0]["i"]}"]').check(force=True)
                filled.append(f"consent: {label[:50]}")
            elif req:
                unresolved.append(label)
            continue
        a = ans.answer(label, req)
        choice = best_option([o["optLabel"] for o in opts], a) if a else None
        if not choice and a and re.search(r"hear|find|learn", label, re.I):
            ol = [o["optLabel"] for o in opts]
            choice = best_option(ol, "Careers") or best_option(ol, "Company website") or best_option(ol, "Website") or best_option(ol, "Other")
        if choice:
            o = next(o for o in opts if o["optLabel"] == choice)
            el = page.locator(f'[data-ja="{o["i"]}"]')
            try:
                el.check(force=True, timeout=4000)
            except Exception:
                el.evaluate("e => (e.closest('[class*=option]') || e.parentElement).click()")
            if not el.is_checked():
                el.evaluate("e => (e.closest('[class*=option]') || e.parentElement).click()")
            filled.append(f"{label[:50]} -> {choice}")
        elif req:
            unresolved.append(label)

    # 3) Ashby yes/no button questions
    if job["ats"] == "ashby":
        for q in page.evaluate(YESNO_JS):
            a = ans.answer(q["label"], q["required"])
            if a and a.lower() in ("yes", "no"):
                page.locator(f'[data-jayn="{q["i"]}"] button:text-is("{a.capitalize()}")').first.click()
                filled.append(f"{q['label'][:50]} -> {a}")
            elif q["required"]:
                unresolved.append(q["label"])

    # 4) text / textarea / select / combobox
    seen_labels = set()
    for f in fields:
        if f["type"] in ("file", "radio", "checkbox"):
            continue
        loc = page.locator(f'[data-ja="{f["i"]}"]')
        label = f["label"]
        if f["combobox"] and label in seen_labels:
            continue
        a = ans.answer(label, f["required"])
        if a is None:
            if f["required"] and not f["value"]:
                unresolved.append(label)
            continue
        try:
            if f["tag"] == "SELECT":
                choice = best_option(f["options"], a)
                if not choice:
                    if f["required"]:
                        unresolved.append(f"{label} (no option matches '{a}')")
                    continue
                loc.select_option(label=choice)
            elif f["combobox"]:
                seen_labels.add(label)
                alts = [a]
                if re.search(r"hear|find out|learn about|source", label, re.I):
                    alts += ["Careers", "Company website", "Company careers", "Website", "Other"]
                if re.search(r"country", label, re.I):
                    alts = [profile.get("country") or a]
                choice = None

                def visible_options():
                    lb = loc.get_attribute("aria-controls") or loc.get_attribute("aria-owns")
                    o = page.locator(f'[id="{lb}"] [role=option]') if lb else page.locator("[role=listbox] [role=option]")
                    if not o.count():
                        o = page.locator("[class*=menu] [role=option], [class*=select__option]")
                    return o, [t.strip() for t in o.all_inner_texts()]

                # 1) open the list without typing and pick from the full set of options
                try:
                    loc.click(timeout=3000)
                except Exception:
                    loc.focus()
                page.keyboard.press("ArrowDown")
                time.sleep(1)
                optn, texts = visible_options()
                for term in alts:
                    choice = best_option(texts, term)
                    if choice:
                        break
                # 2) otherwise type each search term and look again
                if not choice:
                    for term in alts:
                        loc.fill("", force=True)
                        loc.press_sequentially(term[:40], delay=30)
                        time.sleep(1.2)
                        optn, texts = visible_options()
                        choice = best_option(texts, term) or best_option(texts, a)
                        if choice:
                            break
                if choice:
                    optn.nth(texts.index(choice)).click()
                    page.keyboard.press("Escape")
                if not choice:
                    page.keyboard.press("Escape")
                    if f["required"]:
                        unresolved.append(f"{label} (no dropdown option for '{a}')")
                    continue
            else:
                if f["value"] and f["value"].strip():
                    continue  # already autofilled
                try:
                    loc.fill(a, timeout=6000)
                except Exception:
                    page.keyboard.press("Escape")
                    loc.click(force=True, timeout=4000)
                    loc.fill(a, force=True, timeout=6000)
                if re.search(r"location|city", label, re.I):
                    time.sleep(1.5)  # location autocompletes
                    opt = page.locator("[role=option], .dropdown-location, .pac-item").first
                    if opt.count():
                        opt.click()
            filled.append(f"{label[:50]}")
        except Exception as e:  # noqa: BLE001
            try:
                cur = loc.input_value(timeout=2000)
            except Exception:
                cur = ""
            if cur.strip():
                filled.append(f"{label[:50]}")  # value is in place despite the actionability error
            elif f["required"]:
                unresolved.append(f"{label} (fill error: {str(e)[:60]})")

    time.sleep(1)
    unresolved += [m for m in page.evaluate(VERIFY_JS) if m]
    unresolved = list(dict.fromkeys(u for u in unresolved if u))
    if unresolved:
        return "needs_manual", "Unanswered required questions: " + " || ".join(u[:140] for u in unresolved)
    body = page.inner_text("body")
    if re.search(r"verification code was sent|enter the \d+-character code|security code", body, re.I):
        return "needs_manual", ("Site requires the verification code it emailed you (human check). Form is pre-filled in "
                                "the prepared files: open the link, upload them and paste the code")
    if not submit:
        return "dry_run", f"Filled {len(filled)} fields; ready to submit"

    btn = page.locator("button[type=submit], button:has-text('Submit Application'), button:has-text('Submit application'), "
                       "button:has-text('Submit'), input[type=submit]").last
    btn.scroll_into_view_if_needed()
    btn.click()
    for _ in range(30):  # up to ~30 s for confirmation
        time.sleep(1)
        body = page.inner_text("body")[:6000]
        if CONFIRM.search(body) or re.search(r"/thanks|/confirmation|application_confirmation|submitted", page.url):
            return "applied", "Confirmation page shown"
        challenge = any(("recaptcha" in f.url and "bframe" in f.url) or "hcaptcha.com" in f.url and "challenge" in f.url
                        for f in page.frames)
        if challenge:
            vis = page.evaluate("() => [...document.querySelectorAll('iframe')].some(f => /bframe|challenge/.test(f.src) && f.getBoundingClientRect().height > 100 && getComputedStyle(f.parentElement.parentElement).visibility !== 'hidden')")
            if vis:
                return "needs_manual", "Site showed an image CAPTCHA on submit (not bypassed): apply by hand with the prepared files"
        if BLOCKED.search(body):
            return "needs_manual", "Blocked by CAPTCHA / email verification: finish this one by hand"
    errs = page.locator("[class*=error], [role=alert], .error-message").all_inner_texts()
    errs = "; ".join(e.strip() for e in errs if e.strip())[:300]
    return "failed", f"No confirmation after submit. {errs}"
