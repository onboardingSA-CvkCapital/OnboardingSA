"""Build one page per big employer (employers/<slug>.html), an employers index page, the
"Jobs by employer" band on the homepage, and add the pages to sitemap.xml.
Runs after build_static.py (which writes sitemap.xml)."""
import json, os, re, sys, datetime, collections, html as _html
from build_static import HEAD, FOOT, SITE, LOGO_BASE, esc, fmt_date, days_left, base_salary
from employers_data import GROUPS, group_for

OUT_DIR = "employers"
MIN_JOBS = 5          # fewer live jobs than this: page stays up but is hidden from Google and the homepage
INDEX_FILE = "index.html"
ADS_TAG = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5134977183220630" crossorigin="anonymous"></script>\n'

EXTRA_CSS = """
.e-intro p{font-size:15px;margin:0 0 12px;white-space:normal}
.e-stats{font-size:14px;color:var(--muted);margin:10px 0 0}
.e-stats .soon{color:#B23B3B;font-weight:600}
.section ol{margin:0;padding-left:24px}
.section ol li{font-size:14.5px;color:var(--text);margin-bottom:6px;padding-left:4px}
.section ol li::marker{color:var(--muted);font-weight:600}
.detail{background:none;border:0;padding:0}
.summary{font-size:16px;line-height:1.65;color:var(--text);max-width:680px;margin:14px 0 4px}
.summary .soon{color:#B23B3B;font-weight:600}
.e-body h2.e-h{font-family:Poppins;font-weight:600;font-size:16px;color:var(--navy);margin:22px 0 4px}
.e-title{font-family:Poppins;font-weight:700;font-size:28px;color:var(--navy);margin:0;line-height:1.2}
.e-body{margin-top:14px}
ol.e-grid{margin:14px 0 0;padding-left:30px}
ol.e-grid li{border-bottom:1px solid var(--line)}
ol.e-list{margin:4px 0 0;padding-left:30px}
ol.e-list li{margin:0;padding:11px 0 11px 4px;border-bottom:1px solid var(--line-2)}
ol li::marker{color:var(--muted);font-weight:600}
.section ol.e-list{margin:4px 0 0;padding-left:30px}
.section ol.e-list li{margin:0;padding:11px 0 11px 4px;border-bottom:1px solid var(--line-2)}
.section ol.e-list li:last-child{border-bottom:0}
.e-list a{font-weight:600;font-size:15px;color:var(--navy);text-decoration:none}
.e-list a:hover{text-decoration:underline}
.e-list .meta{font-size:13.5px;color:var(--muted);margin-top:2px}
.e-list .soon{color:#B23B3B;font-weight:600}
.e-prov{font-family:Poppins;font-weight:600;font-size:14px;color:var(--navy);margin:22px 0 2px}
.e-empty{font-size:14.5px;color:var(--muted)}
.e-ana{margin-top:34px;border-top:2px solid var(--navy);padding-top:6px}
.e-about{font-size:15.5px;margin:4px 0 0;max-width:680px}
.e-towns{list-style:none;margin:6px 0 0;padding:0;columns:3;column-gap:28px;max-width:680px}
.e-towns li{margin:0 0 7px;break-inside:avoid;font-size:15px}
.e-towns a{color:var(--navy);text-decoration:underline;text-underline-offset:3px}
.e-towns a.on{font-weight:700;text-decoration:none}
.e-towns span{color:var(--muted);font-size:13px}
.e-ana .m{color:var(--muted);font-size:13px;display:block}
.e-ana .sal{font-family:Poppins;font-weight:600;color:var(--navy);margin-left:4px}
.fcount{font:500 13px Inter,system-ui,sans-serif;color:var(--muted);margin-left:6px}
@media(max-width:640px){.e-towns{columns:2}}
.e-ana h3{font-family:Poppins;font-weight:600;font-size:12.5px;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);margin:20px 0 6px}
.e-ana ul{margin:0;padding-left:20px}
.e-ana li{font-size:15px;color:var(--text);margin-bottom:5px}
.section ol.e-grid{margin:4px 0 0;padding-left:30px}
.e-grid li{border-bottom:1px solid var(--line)}
.e-grid li:last-child{border-bottom:0}
.e-grid a{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:13px 0;text-decoration:none}
.e-grid a:hover b{text-decoration:underline}
.e-grid b{font-family:Poppins;font-weight:600;font-size:15px;color:var(--navy)}
.e-grid span{font-size:13.5px;color:var(--muted);white-space:nowrap}
.nav{display:flex;gap:22px}
"""

PROV_ORDER = ["Eastern Cape", "Free State", "Gauteng", "KwaZulu-Natal", "Limpopo", "Mpumalanga",
              "North West", "Northern Cape", "Western Cape", "National"]


def page_id(jid):
    return re.sub(r"[^A-Za-z0-9_\-]", "-", jid or "")


def loc_line(j):
    l, p = (j.get("location") or "").strip(), (j.get("province") or "").strip()
    if len(l) > 90:
        l = l[:88].rsplit(" ", 1)[0] + "…"
    return l if (p and p.lower() in l.lower()) else ", ".join(x for x in (l, p) if x)


def job_card(j):
    bits = [esc(loc_line(j))] if loc_line(j) else []
    if j.get("salary"):
        bits.append(esc(j["salary"]))
    if j.get("closing_date"):
        dl = days_left(j["closing_date"])
        when = f"Closes {esc(fmt_date(j['closing_date']))}"
        if dl is not None and 0 <= dl <= 7:
            when = f'<span class="soon">{when} ({"today" if dl == 0 else f"{dl} day" + ("s" if dl != 1 else "") + " left"})</span>'
        bits.append(when)
    return (f'<li data-fam="{esc(_title_family(j.get("job_title")))}" data-town="{esc(_town(j))}"><a href="../jobs/{page_id(j.get("id"))}.html">{esc(j.get("job_title"))}</a>'
            f'<div class="meta">{" · ".join(bits)}</div></li>')


def month_year():
    return datetime.date.today().strftime("%B %Y")


def head(title, metadesc, canonical, schema, noindex):
    h = HEAD.replace(ADS_TAG, "").format(title=esc(title), employer="", metadesc=esc(metadesc), canonical=canonical,
                    schema=json.dumps(schema, ensure_ascii=False),
                    robots='<meta name="robots" content="noindex,follow">\n' if noindex else "")
    h = h.replace(" at  | OnboardingSA</title>", " | OnboardingSA</title>")
    h = h.replace("</style>", EXTRA_CSS + "</style>", 1)
    h = h.replace('<nav class="nav"><a href="../about.html">About</a></nav>',
                  '<nav class="nav"><a href="index.html">Employers</a><a href="../about.html">About</a></nav>')
    return h


def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                                for i, (n, u) in enumerate(items)]}


def money(n):
    return f"R{n/1e6:.1f}m".replace(".0m", "m") if n >= 1e6 else f"R{n:,.0f}"


def counted(counter, limit=5):
    items = counter.most_common()
    out = ", ".join(f"{esc(k)} {v}" for k, v in items[:limit])
    if len(items) > limit:
        out += f", {len(items) - limit} more"
    return out


def nice_list(items):
    items = [i for i in items if i]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def facts(jobs, short):
    """A short, plain summary written from the live jobs (no tables, no jargon)."""
    if not jobs:
        return ""
    n = len(jobs)
    out = []
    provs = [p for p, _ in collections.Counter(j.get("province") for j in jobs
                                                if j.get("province") and j.get("province") != "National").most_common()]
    s1 = f"There {'is' if n == 1 else 'are'} {n:,} {short.lower() if short == 'Government' else short} post{'s' if n != 1 else ''} open right now"
    if len(provs) == 1:
        s1 += f", in {provs[0]}" if n == 1 else f", all in {provs[0]}"
    elif len(provs) > 1:
        s1 += f", mostly in {nice_list(provs[:3])}" if len(provs) > 3 else f", in {nice_list(provs)}"
    out.append(s1 + ".")
    types = collections.Counter((j.get("employment_type") or "").lower() for j in jobs if j.get("employment_type"))
    def cat_word(c):
        c = c.split(",")[0].replace(" and Telecommunications", "").strip()   # 'Engineering, Technical, ...' -> 'Engineering'
        c = {"General Worker": "general work", "Social Services": "social services"}.get(c, c)
        return " ".join(w if w.isupper() else w.lower() for w in c.split())
    skip = {"government", "internship", "learnership", "apprenticeship", "other"}
    cats = []
    for c, _ in collections.Counter(cat_word(j.get("category")) for j in jobs if j.get("category")).most_common():
        if c not in skip and c not in cats:
            cats.append(c)
    cats = cats[:3]
    if types:
        top, cnt = types.most_common(1)[0]
        if n == 1 or cnt > n / 2:
            lead = "It is a" if n == 1 else "All are" if cnt == n else "Most are"
            s2 = f"{lead} {top}"
            s2 += (" post" if n == 1 else " posts") + (f" in {nice_list(cats)}" if cats else "")
            out.append(s2 + ".")
        elif cats:                                      # most adverts do not say: no type to name
            out.append(f"Most are in {nice_list(cats)}.")
    elif cats:
        out.append(f"Most are in {nice_list(cats)}.")
    yearly = []
    for j in jobs:
        b = base_salary(j.get("salary"))
        if b and b["value"]["unitText"] == "YEAR":
            v = b["value"]; yearly += [v.get("minValue", v.get("value")), v.get("maxValue", v.get("value"))]
    if yearly and min(yearly) != max(yearly):
        out.append(f"Pay ranges from {money(min(yearly))} to {money(max(yearly))} a year.")
    elif yearly:
        out.append(f"Pay is {money(min(yearly))} a year.")
    elif any((j.get("salary") or "").lower().startswith("market") for j in jobs):
        out.append("The salary is market related and not published in the advert." if n == 1 else
                   "Salaries are market related and not published in the adverts.")
    week = sum(1 for j in jobs if (lambda d: d is not None and 0 <= d <= 7)(days_left(j.get("closing_date"))))
    if week:
        out.append(f'<span class="soon">{week} close{"s" if week == 1 else ""} this week</span>, so don\'t wait.')
    return '<p class="summary">' + " ".join(out) + "</p>"


def stats_line(jobs):
    provs = {j.get("province") for j in jobs if j.get("province") and j.get("province") != "National"}
    week = sum(1 for j in jobs if (lambda d: d is not None and 0 <= d <= 7)(days_left(j.get("closing_date"))))
    bits = [f'{len(jobs)} open post{"s" if len(jobs) != 1 else ""}']
    if provs:
        bits.append(f'{len(provs)} province{"s" if len(provs) != 1 else ""}')
    if week:
        bits.append(f'<span class="soon">{week} closing this week</span>')
    return '<p class="e-stats">' + " · ".join(bits) + "</p>"


_PROV = {"gauteng", "western cape", "eastern cape", "northern cape", "free state", "kwazulu-natal", "limpopo",
         "mpumalanga", "north west", "national", "south africa"}


def _town(j):
    l = (j.get("location") or "").strip()
    m = re.search(r"\(([^)]+)\)", l)
    if m:
        l = m.group(1)
    l = l.split(",")[0].strip()
    if not l or len(l) > 30 or l.lower() in _PROV or re.search(r"office|head|various|regional|district|default|government|department", l, re.I):
        return ""
    from sa_places import TOWNS
    known = {x.lower(): x for v in TOWNS.values() for x in v}
    return known.get(l.lower(), "")


def snapshot(jobs, g=None):
    """Indeed style: a plain list of towns. Each one is a link that shows only that town's posts."""
    if len(jobs) < 3:
        return ""
    towns = collections.Counter(t for t in (_town(j) for j in jobs) if t)
    tw = towns.most_common(12)
    out = []
    if g and g.get("intro"):
        first = re.sub(r"<[^>]+>", "", g["intro"][0]).split(". ")[0].rstrip(".") + "."
        out.append(f'<h2 class="e-h">About {esc(g["short"])}</h2><p class="e-about">{esc(first)}</p>')
    if len(tw) >= 2:
        out.append('<h2 class="e-h">Jobs by town</h2><ul class="e-towns">'
                   + '<li><a href="#" class="ftown on" data-v="">All towns</a></li>'
                   + "".join(f'<li><a href="#" class="ftown" data-v="{esc(x)}">{esc(x)}</a> <span>{c}</span></li>' for x, c in tw)
                   + "</ul>")
    return "".join(out)


FILTER_JS = """<script>
(function(){var cur='';
function apply(){var shown=0;document.querySelectorAll('.e-list li').forEach(function(li){var ok=!cur||li.dataset.town===cur;li.style.display=ok?'':'none';if(ok)shown++;});
document.querySelectorAll('.e-prov').forEach(function(h){var l=h.nextElementSibling;var any=l&&[].some.call(l.children,function(c){return c.style.display!=='none'});h.style.display=any?'':'none';});
var c=document.getElementById('fcount');if(c)c.textContent=cur?shown+' in '+cur:'';}
document.querySelectorAll('.ftown').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();cur=a.dataset.v;
document.querySelectorAll('.ftown').forEach(function(x){x.classList.toggle('on',x===a)});apply();var h=document.querySelector('.e-body');if(h&&cur)h.scrollIntoView({behavior:'smooth'});});});
})();
</script>"""

def _title_family(t):
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t or "")
    t = re.sub(r"\s[-:|]\s.*$", "", t)
    t = re.sub(r"\b(x\s*\d+|\d+\s*posts?|re-?advert(isement)?|senior|junior|principal|chief|assistant|deputy|lead|trainee)\b", " ", t, flags=re.I)
    t = re.sub(r"\b(?:Grade|Gr\.?|Level|Lvl)\s*\d+(?:\s*(?:-|to|or|&|and)\s*\d+)*", " ", t, flags=re.I)   # "Grade 1 to 3"
    t = re.sub(r"\bProf\b\.?", "Professional", t)
    t = re.sub(r"[^A-Za-z&/ ]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"\b(Ii|Iii|Iv|Vi)\b", lambda m: m.group(1).upper(), t.title()) if t else ""


def analysis(jobs, g):
    """What the live adverts say: roles, places, requirements, pay, how to apply. Built from the data, no AI."""
    if len(jobs) < 3:
        return ""
    from job_extras import source_of, how_to_apply
    n = len(jobs)
    pct = lambda k: round(100 * k / n)
    sec = []
    fam = collections.Counter(f for f in (_title_family(j.get("job_title")) for j in jobs) if f)
    top = [(f, c) for f, c in fam.most_common(6) if c > 1][:5]
    top = None
    town = _town
    def _unused(j):
        l = (j.get("location") or "").strip()
        m = re.search(r"\(([^)]+)\)", l)
        if m:
            l = m.group(1)
        l = l.split(",")[0].strip()
        if not l or len(l) > 30 or l.lower() in PROV or re.search(r"office|head|various|regional|district|default|government|department", l, re.I):
            return ""
        from sa_places import province_of
        return l if province_of(l) else ""
    towns = collections.Counter(town(j) for j in jobs)
    tw = [(t, c) for t, c in towns.most_common(6) if t][:5]
    tw = None
    req = []
    def share(pat, label):
        k = sum(1 for j in jobs if re.search(pat, (j.get("requirements") or "") + " " + (j.get("about_role") or ""), re.I))
        if k >= max(2, n * 0.15):
            req.append((k, f"{label}: {pct(k)}% of posts ({k} of {n})"))
    share(r"\b(grade\s*12|matric|national senior certificate|nsc)\b", "Ask for matric")
    share(r"\b(degree|bachelor|b\.?tech|honours)\b", "Ask for a degree")
    share(r"\bdiploma\b", "Ask for a diploma")
    share(r"driver.?s?\s*licen[cs]e", "Ask for a driver's licence")
    share(r"\b(sanc|hpcsa|sace|sacssp|ecsa|saica|sapc|psira|sacpcmp|legal practice council)\b", "Ask for professional registration")
    share(r"computer literac|ms office|microsoft office|excel", "Ask for computer skills")
    yrs = [int(m) for j in jobs for m in re.findall(r"\b(\d{1,2})\s*(?:\+\s*)?years?'?\s*(?:of\s+)?(?:relevant\s+|working\s+|work\s+)?experience", j.get("requirements") or "", re.I) if 0 < int(m) < 30]
    if len(yrs) >= 3:
        yrs.sort()
        req.append((len(yrs), f"Experience asked for: {yrs[0]} years" if yrs[0] == yrs[-1] else
                    f"Experience asked for: usually {yrs[len(yrs)//2]} years (from {yrs[0]} to {yrs[-1]})"))
    if req:
        sec.append(("What they look for", [x for _, x in sorted(req, reverse=True)]))
    pay = []
    monthly = []
    for j in jobs:
        b = base_salary(j.get("salary"))
        if b:
            v = b["value"]; mult = 1 / 12 if v["unitText"] == "YEAR" else 1 if v["unitText"] == "MONTH" else None
            if mult:
                monthly += [x * mult for x in (v.get("minValue", v.get("value")), v.get("maxValue", v.get("value"))) if x]
    published = sum(1 for j in jobs if base_salary(j.get("salary")))
    byrole = collections.defaultdict(list)
    for j in jobs:
        b = base_salary(j.get("salary"))
        if b and b["value"]["unitText"] == "YEAR":
            v = b["value"]; byrole[_title_family(j.get("job_title"))].append(v.get("minValue", v.get("value")))
    roles = sorted(((f, sorted(v)) for f, v in byrole.items() if f and len(v) >= 2), key=lambda x: -len(x[1]))[:8]
    if roles:
        pay += [f'<b>{esc(f)}</b> <span class="sal">{money(round(sum(v) / len(v) / 12, -2))} per month</span> '
                f'<span class="m">average from {len(v)} adverts</span>' for f, v in roles]
    lv = sorted({int(m) for j in jobs for m in re.findall(r"Level\s*(\d+)", j.get("salary") or "")})

    if pay:
        sec.append(("Salaries", pay))
    how = []
    srcs = collections.Counter(source_of(j) for j in jobs)
    s0 = srcs.most_common(1)[0][0]
    steps = how_to_apply(jobs[0], s0).split("</li>")
    first = re.sub(r"<[^>]+>", "", steps[1] if s0 == "gov" else steps[0])
    first = re.sub(r"\s*Quote the post's reference number.*?advert\.", "", first)
    first = re.sub(r"\s*Our Z83 guide.*$", "", first)
    first = first.replace("for this post", "for each post")
    first = re.sub(r"\s*using the button above", "", first)     # there is no button on the employer page
    how.append(_html.unescape(first))
    open_days = []
    for j in jobs:
        try:
            a = datetime.date.fromisoformat(j["posted_date"][:10]); b = datetime.date.fromisoformat(j["closing_date"][:10])
            if 0 < (b - a).days < 120:
                open_days.append((b - a).days)
        except Exception:
            pass
    if len(open_days) >= 3:
        open_days.sort()
        days = open_days[len(open_days)//2]
        how.append(f"Posts usually stay open for about {days} days" + (", so apply early" if days <= 30 else ""))
    soon = sum(1 for j in jobs if (lambda d: d is not None and 0 <= d <= 7)(days_left(j.get("closing_date"))))   # posts closing today count too
    if soon:
        how.append(f"{soon} post{'s close' if soon != 1 else ' closes'} in the next 7 days")
    sec.append(("Good to know", how))
    out = [f'<div class="e-ana"><h2 class="e-h">About {esc(g["short"])} adverts</h2>']
    for h, items in sec:
        out.append(f'<h3>{esc(h)}</h3><ul>' + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
    out.append("</div>")
    return "".join(out)


def render_group(g, jobs):
    url = f"{SITE}/{OUT_DIR}/{g['slug']}.html"
    n = len(jobs)
    title = f"{g['short']} Jobs: Current Vacancies {month_year()}"
    metadesc = (f"{n} open {g['name']} vacancies, updated daily, with the official way to apply. "
                + re.sub(r"<[^>]+>", "", g["intro"][0]))[:155]
    logo = (f'<div class="avatar"><img src="{LOGO_BASE}{esc(g["logo"])}.png" alt="{esc(g["name"])} logo" loading="lazy"></div>'
            if g.get("logo") else "")
    parts = [head(title, metadesc, url, breadcrumb([("Home", SITE + "/"), ("Employers", f"{SITE}/{OUT_DIR}/index.html"),
                                                     (f"{g['short']} jobs", url)]), n < MIN_JOBS)]
    parts.append(f'''      <h1 class="e-title">{esc(g["short"])} jobs</h1>
      <p class="e-stats">Updated {esc(fmt_date(datetime.date.today().isoformat()))}</p>
      {facts(jobs, g['short'])}
      {snapshot(jobs, g)}
      <div class="e-body"><h2 class="e-h">Open posts <span id="fcount" class="fcount"></span></h2>''')
    if not jobs:
        parts.append('<p class="e-empty">There are no open posts right now. New posts are added every day, so check back soon.</p>')
    elif g.get("by_province") and len({j.get("province") for j in jobs}) > 1:
        byp = collections.defaultdict(list)
        for j in jobs:
            byp[j.get("province") or "Other"].append(j)
        for p in sorted(byp, key=lambda p: (PROV_ORDER.index(p) if p in PROV_ORDER else 99, p)):
            parts.append(f'<div class="e-prov">{esc(p)} ({len(byp[p])})</div><ol class="e-list">'
                         + "".join(job_card(j) for j in byp[p]) + "</ol>")
    else:
        parts.append('<ol class="e-list">' + "".join(job_card(j) for j in jobs) + "</ol>")
    parts.append("</div>\n")
    parts.append(analysis(jobs, g))
    parts.append(FILTER_JS)
    parts.append(FOOT.format(year=datetime.date.today().year))
    page = "".join(parts)
    page = page.replace('<a class="back-link" href="../index.html">← All jobs</a>',
                        '<a class="back-link" href="index.html">← All employers</a>')
    return page


def render_index(rows):
    url = f"{SITE}/{OUT_DIR}/index.html"
    title = f"Jobs by Employer: SAPS, Eskom, Health and more ({month_year()})"
    metadesc = "Browse current vacancies by employer: SAPS, Eskom, Sasol, Correctional Services, Health and other government departments. Updated daily."
    cards = "".join(f'<li><a href="{g["slug"]}.html"><b>{esc(g["short"])} jobs</b><span>{n} open post{"s" if n != 1 else ""}</span></a></li>'
                    for g, n in rows)
    body = f'''      <h1 class="e-title">Jobs by employer</h1>
      <ol class="e-grid">{cards}</ol>
'''
    page = head(title, metadesc, url, breadcrumb([("Home", SITE + "/"), ("Employers", url)]), False) + body + \
        FOOT.format(year=datetime.date.today().year)
    return page


LOGOS = [   # the homepage logo band, in this order; an employer with fewer than MIN_JOBS live jobs is left out
    ('government-jobs', '<a href="employers/government-jobs.html" title="Government jobs"><img src="government.png" alt="Government jobs" width="58" height="58"></a>'),
    ('saps-jobs', '<a href="employers/saps-jobs.html" title="SAPS jobs"><img src="saps.png" alt="SAPS jobs" width="58" height="58"></a>'),
    ('transnet-jobs', '<a href="employers/transnet-jobs.html" title="Transnet jobs"><img src="Transnet.png" alt="Transnet jobs" width="58" height="58"></a>'),
    ('rand-water-jobs', '<a href="employers/rand-water-jobs.html" title="Rand Water jobs"><img src="Rand-Water.png" alt="Rand Water jobs" width="58" height="58"></a>'),
    ('eskom-jobs', '<a href="employers/eskom-jobs.html" title="Eskom jobs"><img src="Eskom.png" alt="Eskom jobs" width="58" height="58"></a>'),
    ('valterra-platinum-jobs', '<a href="employers/valterra-platinum-jobs.html" title="Valterra Platinum jobs"><img class="wide" src="logos/Valterra-Platinum.png" alt="Valterra Platinum jobs"></a>'),
    ('sasol-jobs', '<a href="employers/sasol-jobs.html" title="Sasol jobs"><img src="Sasol.png" alt="Sasol jobs" width="58" height="58"></a>'),
    ('firstrand-jobs', '<a href="employers/firstrand-jobs.html" title="FirstRand jobs"><img class="wide" src="logos/FirstRand.png" alt="FirstRand jobs"></a>'),
    ('standard-bank-jobs', '<a href="employers/standard-bank-jobs.html" title="Standard Bank jobs"><img src="Standard-Bank.png" alt="Standard Bank jobs" width="58" height="58"></a>'),
    ('capitec-jobs', '<a href="employers/capitec-jobs.html" title="Capitec jobs"><img class="wide" src="logos/Capitec.png" alt="Capitec jobs"></a>'),
    ('pick-n-pay-jobs', '<a href="employers/pick-n-pay-jobs.html" title="Pick n Pay jobs"><img class="wide" src="logos/Pick-n-Pay.png" alt="Pick n Pay jobs"></a>'),
    ('outsurance-jobs', '<a href="employers/outsurance-jobs.html" title="OUTsurance jobs"><img src="OUTsurance.png" alt="OUTsurance jobs" width="58" height="58"></a>'),
    ('tfg-jobs', '<a href="employers/tfg-jobs.html" title="TFG jobs"><img src="TFG.png" alt="TFG jobs" width="58" height="58"></a>'),
    ('sab-jobs', '<a href="employers/sab-jobs.html" title="SAB jobs"><img src="SAB.png" alt="SAB jobs" width="58" height="58"></a>'),
    ('heineken-jobs', '<a href="employers/heineken-jobs.html" title="Heineken jobs"><img class="wide" src="logos/Heineken.png" alt="Heineken jobs"></a>'),
    ('aeci-jobs', '<a href="employers/aeci-jobs.html" title="AECI jobs"><img class="wide" src="logos/AECI.png" alt="AECI jobs"></a>'),
    ('omnia-jobs', '<a href="employers/omnia-jobs.html" title="Omnia jobs"><img src="Omnia.png" alt="Omnia jobs" width="58" height="58"></a>'),
]


def update_homepage(rows, total=None, counts=None):
    if not os.path.exists(INDEX_FILE):
        return
    h = open(INDEX_FILE, encoding="utf-8").read()
    if "<!--EMPLOYERS_START-->" not in h or "<!--EMPLOYERS_END-->" not in h:
        print("Homepage has no EMPLOYERS markers; skipped.", file=sys.stderr)
        return
    cards = "\n      ".join(f'<li><a href="employers/{g["slug"]}.html"><b>{_html.escape(g["short"])} jobs</b>'
                           f'<span>{n} open post{"s" if n != 1 else ""}</span></a></li>' for g, n in rows)
    block = f"<!--EMPLOYERS_START-->\n      {cards}\n      <!--EMPLOYERS_END-->"
    h = re.sub(r"<!--EMPLOYERS_START-->.*?<!--EMPLOYERS_END-->", lambda _m: block, h, flags=re.S)
    if counts is not None and "<!--LOGOS_START-->" in h:
        band = "\n".join("    " + a for slug, a in LOGOS if counts.get(slug, 0) >= MIN_JOBS)
        h = re.sub(r"<!--LOGOS_START-->.*?<!--LOGOS_END-->", lambda _m: f"<!--LOGOS_START-->\n{band}\n    <!--LOGOS_END-->", h, flags=re.S)
    if total is not None:   # live job count in the hero
        h = re.sub(r"<!--LIVECOUNT-->.*?<!--/LIVECOUNT-->", f"<!--LIVECOUNT-->{total:,}<!--/LIVECOUNT-->", h, flags=re.S)
    open(INDEX_FILE, "w", encoding="utf-8").write(h)


def update_sitemap(urls):
    if not os.path.exists("sitemap.xml"):
        return
    sm = open("sitemap.xml", encoding="utf-8").read()
    sm = re.sub(r"\s*<url><loc>[^<]*/employers/[^<]*</loc></url>", "", sm)
    add = "".join(f"\n  <url><loc>{u}</loc></url>" for u in urls)
    sm = sm.replace("\n</urlset>", add + "\n</urlset>") if "\n</urlset>" in sm else sm.replace("</urlset>", add + "\n</urlset>")
    open("sitemap.xml", "w", encoding="utf-8").write(sm)


GOVERNMENT = {   # all public-sector jobs on one page (the coat of arms on the homepage links here)
    "slug": "government-jobs", "short": "Government", "name": "South African government departments",
    "intro": ["Vacancies in national and provincial government departments, SAPS and other public bodies."],
    "by_province": True,
}


def is_government(j):
    return not re.match(r"^(Eskom|Sasol|Omnia|Transnet|AECI|Capitec|Pick n Pay|SAB|Heineken|TFG|FirstRand|Standard Bank|Rand Water|Valterra Platinum|OUTsurance)\b", j.get("employer") or "", re.I)


def main():
    jobs = json.load(open("jobs.json", encoding="utf-8"))
    by = collections.defaultdict(list)
    for j in jobs:
        g = group_for(j.get("employer"))
        if g:
            by[g["slug"]].append(j)
    os.makedirs(OUT_DIR, exist_ok=True)
    for fn in os.listdir(OUT_DIR):
        if fn.endswith(".html"):
            os.remove(os.path.join(OUT_DIR, fn))
    rows, urls = [], [f"{SITE}/{OUT_DIR}/index.html"]
    for g in GROUPS:
        js = sorted(by.get(g["slug"], []), key=lambda j: (j.get("closing_date") or "9999", j.get("job_title", "")))
        open(os.path.join(OUT_DIR, g["slug"] + ".html"), "w", encoding="utf-8").write(render_group(g, js))
        if len(js) >= MIN_JOBS:
            rows.append((g, len(js)))
            urls.append(f"{SITE}/{OUT_DIR}/{g['slug']}.html")
    gov = sorted((j for j in jobs if is_government(j)), key=lambda j: (j.get("closing_date") or "9999", j.get("job_title", "")))
    open(os.path.join(OUT_DIR, GOVERNMENT["slug"] + ".html"), "w", encoding="utf-8").write(render_group(GOVERNMENT, gov))
    if len(gov) >= MIN_JOBS:
        rows.append((GOVERNMENT, len(gov)))
        urls.append(f"{SITE}/{OUT_DIR}/{GOVERNMENT['slug']}.html")
    rows.sort(key=lambda r: -r[1])
    open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8").write(render_index(rows))
    counts = {g["slug"]: len(by.get(g["slug"], [])) for g in GROUPS}
    counts[GOVERNMENT["slug"]] = len(gov)
    update_homepage(rows, len(jobs), counts)
    update_sitemap(urls)
    print(f"Employer pages: {len(GROUPS)} built, {len(rows)} indexable.", file=sys.stderr)
    for g, n in rows:
        print(f"  {n:4}  {g['short']}", file=sys.stderr)


if __name__ == "__main__":
    main()
