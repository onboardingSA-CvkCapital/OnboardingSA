"""Extra sections on every job page, written by OnboardingSA from fixed rules (no AI).

Each job page gets help the employer's advert does not have:
  - How to apply for this job (the steps for that employer's application system)
  - What this job pays (the advertised salary turned into a monthly figure)
  - Documents to have ready (picked from the requirements in the advert)
  - Guides for this job, and similar open jobs
"""
import re
from urllib.parse import urlencode
import html

esc = lambda s: html.escape(str(s or ""), quote=True)

GOV_EMP = re.compile(r"^(department|office of|national|provincial|statistics|government|south african police|"
                     r"public service|state |the presidency|independent|civilian secretariat|gauteng|western cape|"
                     r"eastern cape|northern cape|free state|kwazulu|limpopo|mpumalanga|north west)", re.I)


def source_of(j):
    ref = (j.get("reference_no") or "").upper()
    emp = (j.get("employer") or "").lower()
    for pre, key in (("PSV-", "gov"), ("KZNH-", "gov"), ("TRANSNET-", "transnet"), ("AECI-", "sf"), ("CAPITEC-", "sf"),
                     ("SAB-", "workday"), ("PNP-", "workday"), ("FRB-", "workday"), ("SB-", "sr"), ("VP-", "sr"),
                     ("OUT-", "sr"), ("RW-", "randwater"), ("OMNIA-", "omnia"), ("HEINEKEN-", "heineken"), ("TFG-", "tfg")):
        if ref.startswith(pre):
            return key
    if ref.startswith("ESKOM_") or emp.startswith("eskom"):
        return "eskom"
    if ref.startswith("SASOL_") or emp.startswith("sasol"):
        return "sasol"
    if GOV_EMP.match(emp):
        return "gov"
    return "other"


def how_to_apply(j, src):
    emp = esc(j.get("employer"))
    ref = esc(re.sub(r"^(TRANSNET|AECI|CAPITEC|SAB|PNP|FRB|SB|VP|OUT|RW)-", "", j.get("reference_no") or ""))
    ref_line = " Quote the post's reference number exactly as it appears in the advert." if src == "gov" else ""
    if src == "gov":
        steps = [
            "Read the full official advert and check that you meet every minimum requirement. Government posts are screened strictly on these.",
            'Fill in the Z83 application form for this post, every section, and sign it. <a href="../z83.html?' + esc(urlencode({"post": j.get("job_title") or "", "dept": j.get("employer") or ""})) +
            '">Fill in the Z83 online</a> and download it ready to send.' + ref_line +
            ' Our <a href="../guide-z83-form-explained.html">Z83 guide</a> explains each part, and <a href="../guide-z83-mistakes.html">Z83 mistakes</a> lists the errors that get forms rejected.',
            "Attach a detailed CV with your qualifications and each job you have held, with dates and duties.",
            "Only attach certified copies of documents if the advert asks for them now. Many departments ask only shortlisted candidates to bring them. See our <a href=\"../guide-certified-copies.html\">certified copies guide</a>.",
            "Send your application to the exact address, email or portal in the advert before the closing date. Late applications are not considered.",
        ]
    elif src == "eskom":
        steps = ["Eskom takes applications only on its own careers portal. Create a profile there and keep your CV and qualifications up to date.",
                 "Open this post on the portal and apply before the closing date.",
                 'Our <a href="../guide-eskom-careers.html">Eskom careers guide</a> explains how Eskom adverts, grades and selection work.']
    elif src == "transnet":
        steps = ["Transnet takes applications on its Talent Portal. The application has several steps and starts with your name, surname and email address.",
                 "Have your CV ready to upload, and answer every screening question honestly.",
                 'Our <a href="../guide-transnet-careers.html">Transnet careers guide</a> explains its posts and selection process.']
    elif src == "workday":
        steps = [f"{emp} uses Workday for applications. When you click Apply, you can fill the form from your CV (\"Autofill with Resume\") or apply manually.",
                 "Workday usually asks you to create an account with your email address for this employer. Keep the password, because you will use it to track your application.",
                 "Check every field that was filled from your CV before you submit. Autofill often puts dates and job titles in the wrong place."]
    elif src == "sf":
        steps = [f"{emp} takes applications on its careers site. It usually asks you to create a candidate profile with your email address first.",
                 "Upload your CV and complete the profile fully. Recruiters search these profiles for other posts too.",
                 "Answer the screening questions honestly. They are often used to shortlist automatically."]
    elif src == "sr":
        steps = [f"{emp} uses a short online application form. You can upload your CV and fill in your details without creating an account.",
                 "Check your phone number and email address carefully, because that is how the recruiter will contact you.",
                 "Add a short message if the form allows one. Our <a href=\"../guide-cover-letter.html\">cover letter guide</a> shows how to keep it specific."]
    elif src == "tfg" and not re.search(r"\(\d+\s*h?r\)|store|sales|floor|cashier|merchandis|beauty|stock|consultant", j.get("job_title") or "", re.I):
        steps = ["TFG takes applications on its own careers site. It asks for your email address first.",
                 "Read the whole advert and make sure your CV shows each requirement clearly.",
                 "Apply before the closing date, and keep a note of the post and the date you applied."]
    elif src == "tfg":
        steps = ["TFG takes applications on its own careers site. It asks for your email address first.",
                 "Store jobs name the brand and the store in the title. Apply for stores you can reach easily, because shifts start early and end late.",
                 'Our <a href="../guide-retail-jobs.html">retail jobs guide</a> explains store hours, contracts and interviews.']
    else:
        steps = [f"Apply on {emp}'s official careers site using the button above. You may need to create a profile first.",
                 "Read the whole advert and make sure your CV shows each requirement clearly.",
                 "Apply before the closing date, and keep a note of the post and the date you applied."]
    return "".join(f"<li>{s}</li>" for s in steps)


MONEY = re.compile(r"R\s?([\d][\d,\s]*\d)")


def what_it_pays(j, src):
    sal = (j.get("salary") or "").strip()
    if not sal or re.match(r"market related", sal, re.I):
        out = ('<div class="pay-fig"><span class="pay-amt">Market related</span><span class="pay-per">agreed with you at offer stage</span></div>'
               f"<p>{esc(j.get('employer'))} has not published a salary for this post, so it is \"market related\": "
               "it depends on your experience and is agreed when you get an offer.</p>"
               "<p>Look up what similar posts pay before an interview so you can answer the salary question with a realistic range.</p>")
        return out
    nums = [int(re.sub(r"[,\s]", "", n)) for n in MONEY.findall(sal)]
    lvl = re.search(r"Level\s*(\d+)", sal)
    yearly = "a year" in sal or "per annum" in sal.lower()
    parts = []
    if nums and yearly:
        lo = nums[0]
        hi = nums[1] if len(nums) > 1 else None
        m_lo = round(lo / 12 / 100) * 100
        txt = f"R{m_lo:,}" if not hi else f"R{m_lo:,} to R{round(hi / 12 / 100) * 100:,}"
        parts.append(f'<div class="pay-fig"><span class="pay-amt">{txt}</span><span class="pay-per">a month, before tax</span></div>'
                     f"<p>Based on the advertised salary of {esc(sal)}.</p>")
    elif nums:
        parts.append(f"<p>The advertised pay is <strong>{esc(sal)}</strong>, before tax and other deductions.</p>")
    if lvl:
        n = int(lvl.group(1))
        mgmt = " Posts at Levels 11 and 12 are usually paid as an all-inclusive package, which already includes benefits." if n in (11, 12) else ""
        sms = " Levels 13 and above are Senior Management Service posts, paid as an all-inclusive package." if n >= 13 else ""
        contract = re.search(r"contract", j.get("employment_type") or "", re.I)
        perks = ("" if n >= 11 else
                 " This is a contract post: check the advert for which benefits, if any, come with it." if contract else
                 " Permanent posts at this level usually come with benefits on top, such as the Government Employees Pension Fund, a medical aid subsidy and a housing allowance for qualifying employees.")
        parts.append(f"<p>This is a <strong>Level {n}</strong> post on the public service salary scale.{perks}{mgmt}{sms} "
                     'Our <a href="../guide-government-salary-levels.html">salary levels guide</a> explains notches, packages and benefits.</p>')
    elif src == "gov":
        parts.append('<p>Our <a href="../guide-government-salary-levels.html">government salary levels guide</a> explains how public service pay and benefits work.</p>')
    return "".join(parts)


DOCS = [
    (r"driver\W{0,2}s?\W{0,2}\s*licen[cs]e|driving licen[cs]e", None),
    (r"\b(grade\s*12|matric|national senior certificate|nsc)\b", "Your Grade 12 (matric) certificate."),
    (r"\b(degree|diploma|bachelor|b\.?tech|nqf\s*(level\s*)?0?[5-9]|national diploma|honours|masters?|n[4-6])\b", "Your post-school qualification certificate and academic record."),
    (r"\bnqf\s*(?:level\s*)?0?4\b", "Your NQF level 4 certificate (Grade 12 or an equivalent qualification)."),
    (r"\bgrade\s*(?:8|9|10|11)\b|\babet\b|\baet\b", "Your highest school report or ABET/AET certificate (the advert asks for a level below Grade 12)."),
    (r"\b(sanc|nursing council)\b", "Proof of registration with the South African Nursing Council (SANC)."),
    (r"\bhpcsa\b|health professions? council", "Proof of registration with the Health Professions Council of South Africa (HPCSA)."),
    (r"\bsace\b|council for educators", "Proof of registration with the South African Council for Educators (SACE)."),
    (r"\bsacssp\b|social service professions", "Proof of registration with the South African Council for Social Service Professions (SACSSP)."),
    (r"\becsa\b|engineering council", "Proof of registration with the Engineering Council of South Africa (ECSA)."),
    (r"\bsapc\b|pharmacy council", "Proof of registration with the South African Pharmacy Council (SAPC)."),
    (r"\bpsira\b", "Your PSIRA registration certificate."),
    (r"\bsacpcmp\b", "Proof of registration with the SACPCMP."),
    (r"\bsacnasp\b", "Proof of registration with SACNASP."),
    (r"\beapasa\b|environmental assessment practitioners", "Proof of registration with the Environmental Assessment Practitioners Association of South Africa (EAPASA)."),
    (r"\beapa\b", "Proof of registration with the Employee Assistance Professionals Association (EAPA-SA)."),
    (r"\bsacpvp\b|council for the property valuers", "Proof of registration with the South African Council for the Property Valuers Profession (SACPVP)."),
    (r"\bsacap\b|council for the architectural profession", "Proof of registration with the South African Council for the Architectural Profession (SACAP)."),
    (r"\bsavc\b|veterinary council", "Proof of registration with the South African Veterinary Council (SAVC)."),
    (r"\bsagc\b|geomatics council", "Proof of registration with the South African Geomatics Council (SAGC)."),
    (r"\bsacqsp\b|quantity surveying profession", "Proof of registration with the SACQSP."),
    (r"\bsaclap\b|landscape architectural profession", "Proof of registration with the SACLAP."),
    (r"\bsacplan\b|council for planners", "Proof of registration with SACPLAN."),
    (r"legal practice council|admitted (as an )?attorney|\blpc\b", "Proof of admission as an attorney or advocate, or registration with the Legal Practice Council."),
    (r"trade test|red seal", "Your trade test certificate (Red Seal). Our <a href=\"../guide-artisan-trade-test.html\">artisan guide</a> explains it."),
    (r"\bre ?5\b|regulatory exam", "Your RE5 regulatory exam certificate."),
    (r"\bfais\b", "Proof of FAIS accreditation or a FAIS-recognised qualification."),
    (r"nyukela|sms pre-?entry|senior management (?:service )?pre-?entry|pre-?entry (?:certificate|programme)|sms pre-?employment", "Your Nyukela certificate (SMS pre-entry programme of the National School of Government). It must be in hand before appointment."),
    (r"persal (?:certificate|course|training)|persal\b[^.\n]{0,80}\bcertificates?\b", "Your PERSAL training certificate(s)."),
    (r"\bprdp\b|\bpdp\b|professional driv\w* permit", "Your professional driving permit (PrDP)."),
    (r"first aid", "Your first aid certificate."),
    (r"operating certificate|operator\W?s? certificate|machine operator certificate", "Your operator's certificate for the machinery named in the advert."),
    (r"security clearance|subject to (?:a |security )?(?:vetting|screening)|security vetting", None),
]
REGISTER = ("SANC", "HPCSA", "SACE", "SACSSP", "ECSA", "SAPC", "PSIRA", "SACPCMP", "SACNASP", "EAPASA", "EAPA-SA", "SACPVP", "SACAP", "SAVC",
            "SAGC", "SACQSP", "SACLAP", "SACPLAN")
OPTIONAL = re.compile(r"advantage|preferab|preferred|preference will be given|desir|beneficial|\bideal|recommended|would be nice|not essential|"
                      r"if (?:you are |applicable|available)|where applicable|\bmay\b", re.I)
# a unit or a service, not a requirement: "Driving License Card Account", "driving licence testing"
NOT_LICENCE = re.compile(r"driving licen[cs]e card account|\bdlca\b|licen[cs]e (?:testing|centre|card)|driving licen[cs]e test|"
                         r"(?:certified )?copies of (?:all )?qualifications[^.]{0,80}driver", re.I)   # the shortlist note, not a requirement
OPTIONAL_NOTE = {"Your RE5": ", if you have passed it", "Proof of FAIS": ", if you have one", "Your first aid": ", if you have one"}


def _lines(j):
    about = (j.get("about_role") or "").split("\n")[1:]          # not the summary line we wrote ("is hiring ... based in ...")
    text = "\n".join([j.get("requirements") or ""] + about)
    return [l for l in re.split(r"\n|(?<=[.;])\s+(?=[A-Z])", text) if l.strip()]


COVERED = re.compile(r"z83|\bcv\b|curriculum|r[eé]sum[eé]|identity|\bid\b|certified cop|copies|matric|grade 12|senior certificate|"
                     r"qualification|degree|diploma|registration|licen[cs]e|credit|criminal|check|vetting|reference|application form", re.I)


def _optional(line, pat):
    """True when every mention of the item in this line is worded as optional. Each mention is judged on its own
    clause: 'Bachelor's Degree in HRM (NQF 7), Honours Degree will be an added advantage, plus a driver's license'
    needs the degree and the licence; only the Honours degree is optional."""
    ms = list(re.finditer(pat, line, re.I))
    if not ms:
        return bool(OPTIONAL.search(line))
    bounds = [x.end() for x in re.finditer(r"[.;]\s|\.(?=\d)|,\s*(?:plus|and)\b|\bplus\b|,\s+(?=[A-Z])|,\s+(?=at least|minimum|with\b|coupled|and\b|(?:relevant |work |appropriate )?experience\b)", line)]
    for k, m in enumerate(ms):
        start = max([0] + [b for b in bounds if b <= m.start()])
        # the next mention that is a separate item ("Diploma/Undergraduate NQF Level 6" is one item; "..., a Bachelor's
        # Degree will be an added advantage" is another)
        nxt = next((ms[i].start() for i in range(k + 1, len(ms)) if ms[i].start() - ms[i - 1].end() > 25), len(line))
        end = min([nxt] + [b for b in bounds if b > m.end()])
        if not OPTIONAL.search(line[start:end]):
            return False
    return True


def documents(j, src, extra=()):
    lines = _lines(j)
    items = ["Your South African ID (or passport and work permit, if the advert accepts them).", "An up-to-date CV."]
    if src == "gov":
        items.insert(0, "A completed and signed Z83 form for this post.")
    regs = []                                                     # (line index, body name, text)
    for pat, line in DOCS:
        hits = [i for i, l in enumerate(lines) if re.search(pat, l, re.I)]
        if pat.startswith("driver"):
            hits = [i for i in hits if not NOT_LICENCE.search(lines[i])]
        if pat.startswith("nyukela"):                             # the shared SMS note in every DFFE/DPSA advert
            sms = re.search(r"\b(?:Deputy Director[- ]General|Chief Director|Director)\b", j.get("job_title") or "") and \
                not re.search(r"\bDeputy Director\b(?![- ]General)", j.get("job_title") or "") or \
                re.search(r"Level 1[3-6]\b", j.get("salary") or "")
            if not sms and not re.search(pat, j.get("requirements") or "", re.I):
                continue
        if not hits or (line or "").startswith(("Your NQF level 4", "Your highest school report")) and any(x.startswith(("Your Grade 12", "Your NQF level 4")) for x in items):
            continue
        optional = all(_optional(lines[i], pat) for i in hits)
        if pat.startswith("driver"):
            hit_text = " ".join(lines[i] for i in hits)
            m = re.search(r"\bcodes?\s*\(?\s*((?:EB|B|EC1|C1|EC|C|A1|A|08|8|10|14)\b(?:\s*(?:and|&|/|,|or)\s*(?:EB|B|EC1|C1|EC|C|A1|A|08|8|10|14)\b)*)", hit_text, re.I)
            codes = re.split(r"\s*(?:and|&|/|,|or)\s*", m.group(1), flags=re.I) if m else []
            codes = [c.upper() for c in codes if c]
            joiner = " or " if m and re.search(r"\bor\b|/", m.group(1), re.I) else " and "
            label = (" (code " + codes[0] + ")" if len(codes) == 1 else " (codes " + joiner.join(codes) + ")") if codes else ""
            line = f"Your valid driver's licence{label}. An expired card does not count."
            if optional:
                line = "Your driver's licence, if you have one (the advert lists it as an advantage)."
        elif pat.startswith("security"):
            line = "Be ready for security vetting. The employer checks your criminal record and verifies your qualifications."
        else:
            body = next((b for b in REGISTER if re.search(r"\(" + re.escape(b) + r"\)|\b" + re.escape(b) + r"\b", line)), None)
            if body:
                regs.append((hits, body, line, optional))
                continue
            if optional:
                tail = next((v for k, v in OPTIONAL_NOTE.items() if line.startswith(k)), ", if you have one")
                line = line.rstrip(".") + tail + " (the advert lists it as an advantage)."
            else:
                later = any(re.search(r"within|obtain|willing|complete|write", lines[i], re.I) for i in hits)
                tail = next((v for k, v in OPTIONAL_NOTE.items() if line.startswith(k) and k in ("Your RE5",) and later), "")
                line = line.rstrip(".") + tail + "."
        if line not in items:
            items.append(line)
    # registrations: "HPCSA or SACSSP or EAPA-SA" in one line means any one of them
    shared = {}
    for hits, body, line, optional in regs:
        for i in hits:
            shared.setdefault(i, []).append(body)
    done = set()
    for hits, body, line, optional in regs:
        if body in done:
            continue
        group = next((shared[i] for i in hits if len(shared[i]) > 1 and re.search(r"\bor\b|/", lines[i], re.I)), None)
        if group:
            names = [b for b in group if b not in done]
            done.update(group)
            items.append("Proof of registration with one of these bodies: " + ", ".join(names[:-1]) + " or " + names[-1]
                         + " (the advert accepts any one).")
            continue
        done.add(body)
        if optional:
            line = line.rstrip(".") + ", if you are registered (the advert lists it as an advantage)."
        items.append(line)
    for d in extra:                                               # asked for in this advert, not covered above
        d = re.sub(r"\s+", " ", str(d)).strip(" .;")
        if len(d) > 3 and not COVERED.search(d):
            line = d[0].upper() + d[1:] + "."
            if line not in items:
                items.append(esc(line))
    out = "".join(f"<li>{x}</li>" for x in items)
    if src == "gov":
        alltext = " ".join(j.get(k) or "" for k in ("about_role", "responsibilities", "requirements"))
        never = re.search(r"certified copies\W+(?:must|should|will)\s*not\s*be\s*submitted|do not (?:submit|attach) (?:any )?certified copies"
                          r"|certified copies[^.]{0,40}must\s*not", alltext, re.I)
        if never:
            out += "<li>Do not attach certified copies: this advert says they must not be sent with the application. Shortlisted candidates bring them later.</li>"
        else:
            out += '<li>Certified copies only if the advert asks for them at this stage. See our <a href="../guide-certified-copies.html">certified copies guide</a>.</li>'
    return out


GUIDE_RULES = [
    (r"^(?:south african police service|saps)\b", "guide-saps-police-trainee", "Joining SAPS"),
    (r"police trainee|\bconstable\b", "guide-saps-police-trainee", "Joining SAPS"),
    (r"^eskom", "guide-eskom-careers", "Eskom careers explained"),
    (r"^transnet", "guide-transnet-careers", "Transnet careers explained"),
    (r"(?<!veterinary )\bnurs", "guide-public-sector-nursing", "Nursing posts in the public sector"),
    (r"correctional", "guide-correctional-services-jobs", "Correctional Services jobs"),
    (r"traffic (?:officer|warden|police|law)|law enforcement officer|examiner of (?:vehicles|driving)", "guide-traffic-officer", "Becoming a traffic officer"),
    (r"^(capitec|firstrand|standard bank|outsurance)", "guide-bank-jobs", "Getting a job at a bank"),
    (r"^pick n pay", "guide-retail-jobs", "Getting a retail job"),
    (r"\bTFG\b.*\|.*(?:\(\d+\s*h?r\)|store|sales|floor|cashier|merchandis|beauty|stock|consultant)", "guide-retail-jobs", "Getting a retail job"),
    (r"learnership", "guide-learnership-stipends", "Learnership allowances"),
    (r"\bintern(?:s|ships?)?\b|graduate|trainee|in training", "guide-graduate-programmes", "Graduate programmes and internships"),
    (r"artisan|apprentice|electrician|\bfitter|boilermaker|millwright|plumber|\bmechanic\b|\bdiesel mechanic|welder|rigger", "guide-artisan-trade-test", "Becoming a qualified artisan"),
]


def guides(j, src):
    hay = f"{j.get('employer', '')} | {j.get('job_title', '')}"
    if (j.get("employment_type") or "").lower() in ("internship", "learnership"):
        hay += f" | {j['employment_type'].lower()}"          # "Budget Office" is an internship too
    picks = []
    for pat, slug, title in GUIDE_RULES:
        target = j.get("employer", "") if pat.startswith("^") else hay
        if re.search(pat, target, re.I) and slug not in [p[0] for p in picks]:
            picks.append((slug, title))
    if src == "gov":
        picks += [("guide-dpsa-circular", "How to read the DPSA vacancy circular"),
                  ("guide-interview-questions-public-sector", "Government interview questions")]
    picks += [("guide-cover-letter", "Writing a cover letter"), ("guide-real-job-advert", "How to tell if a job advert is real")]
    seen, out = set(), []
    for slug, title in picks:
        if slug not in seen:
            seen.add(slug)
            out.append(f'<li><a href="../{slug}.html">{esc(title)}</a></li>')
    return "".join(out[:4])


def similar(j, all_jobs, safe_id, group_for):
    me = j.get("id")
    g = group_for(j.get("employer"))
    # same employer first; a sister employer (same group) only in the same province: a KwaZulu-Natal nurse
    # is not helped by Department of Health posts in Pretoria
    same = [x for x in all_jobs if x.get("id") != me and x.get("status", "live") == "live" and x.get("employer") == j.get("employer")]
    if len(same) < 3:
        same += [x for x in all_jobs if x.get("id") != me and x not in same and x.get("status", "live") == "live" and g
                 and group_for(x.get("employer")) == g and x.get("province") == j.get("province")]
    gov = lambda x: str(x.get("id", "")).upper().startswith(("PSV-", "KZNH-", "SAPS-"))
    if len(same) < 3:                                   # a public-service director is not helped by a store manager post
        same += [x for x in all_jobs if x.get("id") != me and x not in same and x.get("status", "live") == "live" and
                 x.get("province") == j.get("province") and x.get("category") and x.get("category") == j.get("category")
                 and gov(x) == gov(j)]
    same.sort(key=lambda x: x.get("closing_date") or "9999")
    rows = []
    for x in same[:5]:
        where = x.get("location") or ""
        if not where or len(where) > 28 or "," in where:
            where = x.get("province") or ""
        cd = x.get("closing_date") or ""
        rows.append(f'<li><a href="{safe_id(x.get("id"))}.html"><span class="st">{esc(x.get("job_title"))}</span>'
                    f'<span class="sm">{esc(x.get("employer"))}{" · " + esc(where) if where else ""}</span></a></li>')
    return "".join(rows)


def _prose(html_items):
    """List items as one paragraph of sentences: a page with our own post has no bullets."""
    items = re.findall(r"<li[^>]*>(.*?)</li>", html_items, re.S)
    return "<p>" + " ".join(x.strip() if re.search(r"[.!?]$|</a>$", x.strip()) else x.strip() + "." for x in items) + "</p>"


def render_extras(j, all_jobs, safe_id, group_for, extra_docs=(), prose=False):
    src = source_of(j)
    pay = what_it_pays(j, src)
    g = guides(j, src)
    s = similar(j, all_jobs, safe_id, group_for)
    if prose:
        out = ['<section class="prep"><h2 class="prep-title">Before you apply</h2>']
        out.append(f'<div class="prep-block"><h3>Steps</h3>{_prose(how_to_apply(j, src))}</div>')
        if pay:
            out.append(f'<div class="prep-block"><h3>What it pays</h3>{pay}</div>')
        out.append(f'<div class="prep-block"><h3>Documents to have ready</h3>{_prose(documents(j, src, extra_docs))}</div>')
        if g:
            links = re.findall(r"<a [^>]*>.*?</a>", g)
            out.append('<div class="prep-block"><h3>Read first</h3><p>Our guides that help with this post: ' +
                       (", ".join(links[:-1]) + " and " + links[-1] if len(links) > 1 else links[0]) + ".</p></div>")
        out.append('</section>')
        if s:
            rows = re.findall(r'<a href="([^"]+)"><span class="st">(.*?)</span><span class="sm">(.*?)</span></a>', s)
            out.append('<section class="prep sim-wrap"><h2 class="prep-title">Similar jobs</h2>' +
                       "".join(f'<p><a href="{h}">{t}</a>, {m}.</p>' for h, t, m in rows) + '</section>')
        return "".join(out)
    out = ['<section class="prep"><h2 class="prep-title">Before you apply</h2>']
    out.append(f'<div class="prep-block"><h3>How to apply</h3><ol class="tl">{how_to_apply(j, src)}</ol></div>')
    out.append('<div class="prep-grid">')
    if pay:
        out.append(f'<div class="prep-block"><h3>What it pays</h3>{pay}</div>')
    out.append(f'<div class="prep-block"><h3>Documents to have ready</h3><ul class="chk">{documents(j, src, extra_docs)}</ul></div>')
    out.append('</div>')
    if g:
        out.append(f'<div class="prep-block"><h3>Read first</h3><ul class="gl">{g}</ul></div>')
    out.append('</section>')
    if s:
        out.append(f'<section class="prep sim-wrap"><h2 class="prep-title">Similar jobs</h2><ul class="simlist">{s}</ul></section>')
    return "".join(out)
