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
        parts.append(f"<p>This is a <strong>Level {n}</strong> post on the public service salary scale. Permanent posts below management level usually come with benefits on top, such as the Government Employees Pension Fund, a medical aid subsidy and a housing allowance for qualifying employees.{mgmt}{sms} "
                     'Our <a href="../guide-government-salary-levels.html">salary levels guide</a> explains notches, packages and benefits.</p>')
    elif src == "gov":
        parts.append('<p>Our <a href="../guide-government-salary-levels.html">government salary levels guide</a> explains how public service pay and benefits work.</p>')
    return "".join(parts)


DOCS = [
    (r"driver.?s?\s*licen[cs]e|driving licen[cs]e", None),
    (r"\b(grade\s*12|matric|national senior certificate|nsc)\b", "Your Grade 12 (matric) certificate."),
    (r"\b(degree|diploma|bachelor|b\.?tech|nqf\s*(level\s*)?[5-9]|national diploma|honours|masters?)\b", "Your post-school qualification certificate and academic record."),
    (r"\b(sanc|nursing council)\b", "Proof of registration with the South African Nursing Council (SANC)."),
    (r"\bhpcsa\b|health professions council", "Proof of registration with the Health Professions Council of South Africa (HPCSA)."),
    (r"\bsace\b|council for educators", "Proof of registration with the South African Council for Educators (SACE)."),
    (r"\bsacssp\b|social service professions", "Proof of registration with the South African Council for Social Service Professions (SACSSP)."),
    (r"\becsa\b|engineering council", "Proof of registration with the Engineering Council of South Africa (ECSA), if you are registered."),
    (r"\bsapc\b|pharmacy council", "Proof of registration with the South African Pharmacy Council (SAPC)."),
    (r"\bpsira\b", "Your PSIRA registration certificate."),
    (r"\bsacpcmp\b", "Proof of registration with the SACPCMP, if you are registered."),
    (r"\bsacnasp\b", "Proof of registration with SACNASP, if you are registered."),
    (r"legal practice council|admitted (as an )?attorney|\blpc\b", "Proof of admission as an attorney or advocate, or registration with the Legal Practice Council."),
    (r"trade test|red seal", "Your trade test certificate (Red Seal). Our <a href=\"../guide-artisan-trade-test.html\">artisan guide</a> explains it."),
    (r"\bre ?5\b|regulatory exam", "Your RE5 regulatory exam certificate, if you have passed it."),
    (r"\bfais\b", "Proof of FAIS accreditation or a FAIS-recognised qualification, if you have one."),
    (r"first aid", "Your first aid certificate, if you have one."),
    (r"security clearance|vetting", None),
]


def documents(j, src):
    text = " ".join([j.get("requirements") or "", j.get("about_role") or "", j.get("job_title") or ""])
    items = ["Your South African ID (or passport and work permit, if the advert accepts them).", "An up-to-date CV."]
    if src == "gov":
        items.insert(0, "A completed and signed Z83 form for this post.")
    for pat, line in DOCS:
        if not re.search(pat, text, re.I):
            continue
        if pat.startswith("driver"):
            code = re.search(r"\bcode\s*\(?\s*(EB|B|EC1|C1|EC|C|A1|A)\b", text, re.I)
            line = f"Your valid driver's licence{' (code ' + code.group(1).upper() + ')' if code else ''}. An expired card does not count."
        elif pat.startswith("security"):
            line = "Be ready for security vetting. The employer checks your criminal record and verifies your qualifications."
        if line not in items:
            items.append(line)
    out = "".join(f"<li>{x}</li>" for x in items)
    if src == "gov":
        out += '<li>Certified copies only if the advert asks for them at this stage. See our <a href="../guide-certified-copies.html">certified copies guide</a>.</li>'
    return out


GUIDE_RULES = [
    (r"\bsaps\b|police service|police trainee|constable", "guide-saps-police-trainee", "Joining SAPS"),
    (r"^eskom", "guide-eskom-careers", "Eskom careers explained"),
    (r"^transnet", "guide-transnet-careers", "Transnet careers explained"),
    (r"\bnurs", "guide-public-sector-nursing", "Nursing posts in the public sector"),
    (r"correctional", "guide-correctional-services-jobs", "Correctional Services jobs"),
    (r"traffic", "guide-traffic-officer", "Becoming a traffic officer"),
    (r"^(capitec|firstrand|standard bank|outsurance)", "guide-bank-jobs", "Getting a job at a bank"),
    (r"^(pick n pay|tfg)", "guide-retail-jobs", "Getting a retail job"),
    (r"learnership", "guide-learnership-stipends", "Learnership allowances"),
    (r"intern|graduate|trainee|in training", "guide-graduate-programmes", "Graduate programmes and internships"),
    (r"artisan|apprentice|electrician|fitter|boilermaker|millwright|plumber|mechanic|welder|rigger", "guide-artisan-trade-test", "Becoming a qualified artisan"),
]


def guides(j, src):
    hay = f"{j.get('employer', '')} | {j.get('job_title', '')}"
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
    same = [x for x in all_jobs if x.get("id") != me and x.get("status", "live") == "live" and
            (x.get("employer") == j.get("employer") or (g and group_for(x.get("employer")) == g))]
    if len(same) < 3:
        same += [x for x in all_jobs if x.get("id") != me and x not in same and x.get("status", "live") == "live" and
                 x.get("province") == j.get("province") and x.get("category") and x.get("category") == j.get("category")]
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


def render_extras(j, all_jobs, safe_id, group_for):
    src = source_of(j)
    pay = what_it_pays(j, src)
    g = guides(j, src)
    s = similar(j, all_jobs, safe_id, group_for)
    out = ['<section class="prep"><h2 class="prep-title">Before you apply</h2>']
    out.append(f'<div class="prep-block"><h3>How to apply</h3><ol class="tl">{how_to_apply(j, src)}</ol></div>')
    out.append('<div class="prep-grid">')
    if pay:
        out.append(f'<div class="prep-block"><h3>What it pays</h3>{pay}</div>')
    out.append(f'<div class="prep-block"><h3>Documents to have ready</h3><ul class="chk">{documents(j, src)}</ul></div>')
    out.append('</div>')
    if g:
        out.append(f'<div class="prep-block"><h3>Read first</h3><ul class="gl">{g}</ul></div>')
    out.append('</section>')
    if s:
        out.append(f'<section class="prep sim-wrap"><h2 class="prep-title">Similar jobs</h2><ul class="simlist">{s}</ul></section>')
    return "".join(out)
