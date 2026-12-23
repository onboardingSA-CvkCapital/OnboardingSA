import json, os, sys, html, re, datetime

SITE = "https://www.onboardingsa.co.za"
OUT_DIR = "jobs"
THIN_WORDS = 100  # pages with fewer unique content words get noindex + no sitemap entry
TODAY_ISO = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date().isoformat()   # SAST

try:
    from employers_data import group_for
except Exception:
    group_for = lambda emp: None

try:
    from sa_places import province_of
except Exception:
    province_of = lambda loc: ""

FOREIGN = {"Zimbabwe": "ZW", "Botswana": "BW", "Namibia": "NA", "Zambia": "ZM", "Mozambique": "MZ", "United Kingdom": "GB",
           "Singapore": "SG", "China": "CN", "Lesotho": "LS", "Eswatini": "SZ"}

def base_salary(text):
    """'R487,197 – R573,897 a year (Level 9)' -> schema.org MonetaryAmount; None when there's no number."""
    t = (text or "").replace("\u00a0", " ")
    nums = [float(n.replace(",", "").replace(" ", "")) for n in re.findall(r"R\s?(\d[\d, ]*(?:\.\d+)?)", t)]
    nums = [n for n in nums if n > 0]
    if not nums:
        return None
    low = t.lower()
    unit = ("HOUR" if "hour" in low else "DAY" if re.search(r"\bday\b|daily", low) else
            "WEEK" if "week" in low else "MONTH" if re.search(r"month|p\.?m\.?\b", low) else "YEAR")
    if unit == "YEAR" and max(nums) < 30000:   # a misread figure (e.g. 'R280 27'), not a real yearly salary
        return None
    val = {"@type": "QuantitativeValue", "unitText": unit}
    if len(nums) >= 2 and nums[1] > nums[0]:
        val.update(minValue=nums[0], maxValue=nums[1])
    else:
        val["value"] = nums[0]
    return {"@type": "MonetaryAmount", "currency": "ZAR", "value": val}

LOGO_BASE = "https://raw.githubusercontent.com/onboardingSA-CvkCapital/OnboardingSA/main/"

def esc(s):
    return html.escape((s or "").strip(), quote=True)

def slug_logo(name):
    return re.sub(r'[^A-Za-z0-9]+','-', (name or "").strip().replace("&","and")).strip('-')

def initials(name):
    parts = (name or "?").split()
    return "".join(w[0] for w in parts[:2]).upper() or "?"

def fmt_date(d):
    d=(d or "").strip()
    if not d: return ""
    try:
        t=datetime.date.fromisoformat(d[:10])
        return t.strftime("%-d %b %Y")
    except Exception:
        return d

def days_left(d):
    d=(d or "").strip()
    if not d: return None
    try:
        t=datetime.date.fromisoformat(d[:10])
        return (t - datetime.date.today()).days
    except Exception:
        return None

def to_list(text):
    if not text: return []
    parts = re.split(r'[\n;]|•', text)
    out = []
    for p in parts:
        p = re.sub(r"<[a-zA-Z/][^>]*>?$|^\s*(?:[a-z\-]+=\"[^\"]*\"\s*)+/?>|<[a-zA-Z/][^>]*$", "", p.strip()).strip()   # stray HTML tag fragments only: "Co>Op" is text
        if p and not re.fullmatch(r"[<>/\w\s=\"'-]*<\w*|<\w+", p):
            out.append(p)
    return out

def li_items(items):
    html_out = ""
    for r in items:
        if r.endswith(":") and len(r) <= 70:
            html_out += f'<li class="sub">{esc(r.rstrip(":"))}</li>'
        else:
            html_out += f"<li>{esc(r)}</li>"
    return html_out

def emptype_schema(t):
    t=(t or "").upper()
    if "PERMANENT" in t or "FULL" in t: return "FULL_TIME"
    if "PART" in t: return "PART_TIME"
    if "CONTRACT" in t: return "CONTRACTOR"
    if "TEMP" in t: return "TEMPORARY"
    if "INTERN" in t: return "INTERN"
    return None

HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} at {employer} | OnboardingSA</title>
<meta name="description" content="{metadesc}">
<link rel="canonical" href="{canonical}">
{robots}<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" type="image/png" sizes="96x96" href="/favicon-96x96.png">
<link rel="icon" type="image/png" sizes="192x192" href="/favicon-192x192.png">
<link rel="icon" type="image/svg+xml" href="/onboardingsa-icon.svg">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<script type="application/ld+json">{schema}</script>
<script type="module" src="../acct.js"></script>
<style>
:root{{--navy:#12294D;--gold:#E8A33D;--gold-600:#C9891F;--bg:#F4F6FA;--card:#FFFFFF;--line:#E4E9F1;--line-2:#EEF2F8;--text:#16213A;--muted:#5B6B85;--tint:#F0F4FB;--radius:14px;}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;overflow-x:hidden}}
body{{font-family:Inter,system-ui,sans-serif;color:var(--text);background:var(--bg);line-height:1.5}}
a{{color:inherit}}
.wrap{{max-width:820px;margin:0 auto;padding:0 20px}}
header.site{{position:sticky;top:0;z-index:40;background:#fff;border-bottom:1px solid var(--line)}}
.site .wrap{{max-width:1160px;display:flex;align-items:center;justify-content:space-between;height:64px}}
.brand>svg{{height:34px;width:auto;display:block}}
.nav{{display:flex;gap:22px}}
.nav a{{font-family:Inter;font-weight:500;font-size:15px;color:var(--muted);text-decoration:none}}
.nav a:hover{{color:var(--navy)}}
.nav a{{white-space:nowrap}}@media(max-width:480px){{.brand>svg{{height:28px}}.nav{{gap:14px}}.nav a{{font-size:14px}}}}
main{{padding:22px 0 60px}}
.back-link{{display:inline-flex;align-items:center;gap:6px;font-family:Poppins;font-weight:600;font-size:14px;color:var(--navy);text-decoration:none;margin-bottom:16px}}
.back-link:hover{{text-decoration:underline}}
.detail{{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:28px 30px}}
.d-head{{display:flex;gap:14px;align-items:flex-start}}
.avatar{{width:52px;height:52px;border-radius:12px;background:var(--navy);color:#fff;font-family:Poppins;font-weight:700;display:flex;align-items:center;justify-content:center;font-size:18px;flex:none;overflow:hidden}}
.avatar.gold{{background:var(--gold);color:var(--navy)}}
.avatar img{{width:100%;height:100%;object-fit:contain;background:#fff}}
.d-head h1{{font-family:Poppins;font-weight:700;font-size:26px;color:var(--navy);margin:0 0 6px;line-height:1.2}}
.d-emp{{font-size:15px;font-weight:600;color:var(--text)}}
.d-loc{{font-size:14px;color:var(--muted);margin-top:2px}}
.chips{{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0 4px}}
.chip{{font-size:12.5px;color:var(--text);background:var(--tint);border:1px solid var(--line-2);border-radius:6px;padding:5px 10px;white-space:nowrap}}
.close-soon{{color:#B23B3B;font-weight:600}}
.closed-note{{background:#FDECEC;border:1px solid #F3C4C4;color:#8A2A2A;padding:10px 12px;border-radius:8px;margin:10px 0}}
.actions{{display:flex;gap:10px;flex-wrap:wrap;margin:20px 0 6px}}
.apply{{display:inline-flex;align-items:center;gap:8px;font-family:Poppins;font-weight:600;font-size:15px;background:var(--gold);color:var(--navy);border-radius:10px;padding:13px 24px;text-decoration:none}}
.apply:hover{{background:var(--gold-600);color:#fff}}
.apply svg{{width:16px;height:16px}}
.share{{display:inline-flex;align-items:center;gap:8px;font-family:Poppins;font-weight:600;font-size:15px;background:#fff;color:var(--navy);border:1px solid var(--line);border-radius:10px;padding:13px 20px;cursor:pointer}}
.share:hover{{border-color:var(--navy)}}
.share svg{{width:16px;height:16px}}
.share.copied{{background:var(--tint);border-color:var(--gold)}}
.handoff{{font-size:12.5px;color:var(--muted);margin:2px 0 20px}}
.section{{border-top:1px solid var(--line);padding-top:18px;margin-top:18px}}
.section h2{{font-family:Poppins;font-weight:600;font-size:15px;color:var(--navy);margin:0 0 8px}}
.section p{{margin:0;font-size:14.5px;color:var(--text);white-space:pre-line}}
.section ul{{margin:0;padding-left:18px}}
.section li{{font-size:14.5px;color:var(--text);margin-bottom:6px}}
.section li.sub{{list-style:none;margin:14px 0 6px -18px;font-weight:600;color:var(--navy)}}
.section li.sub:first-child{{margin-top:0}}
.section ol{{margin:0;padding-left:20px}}
.section p+p{{margin-top:10px}}
.section a{{color:var(--navy);font-weight:500}}
.prep{{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:28px 30px;margin-top:18px}}
.prep-title{{font-family:Poppins;font-weight:700;font-size:20px;color:var(--navy);margin:0 0 20px}}
.prep h3{{font-family:Poppins;font-weight:600;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0 0 12px}}
.prep-block{{margin-bottom:26px}}.prep>.prep-block:last-child{{margin-bottom:0}}
.prep-grid{{display:grid;grid-template-columns:1fr 1fr;gap:26px 34px;margin-bottom:26px}}.prep-grid .prep-block{{margin:0}}
.tl{{list-style:none;counter-reset:s;margin:0;padding:0}}
.tl li{{counter-increment:s;position:relative;padding:0 0 16px 46px;font-size:14.5px;line-height:1.6}}
.tl li:before{{content:counter(s);position:absolute;left:0;top:-2px;width:30px;height:30px;border-radius:50%;background:var(--navy);color:#fff;font:700 13px Poppins;display:flex;align-items:center;justify-content:center}}
.tl li:after{{content:"";position:absolute;left:14px;top:30px;bottom:2px;width:2px;background:var(--line)}}
.tl li:last-child{{padding-bottom:0}}.tl li:last-child:after{{display:none}}
.tl a,.chk a,.prep p a{{color:var(--navy);font-weight:600}}
.pay-fig{{display:flex;flex-direction:column;margin-bottom:8px}}
.pay-amt{{font-family:Poppins;font-weight:700;font-size:28px;color:var(--navy);line-height:1.15}}
.pay-per{{font-size:13px;color:var(--muted)}}
.prep p{{font-size:14px;color:var(--text);margin:0 0 8px;white-space:normal}}
.chk{{list-style:none;margin:0;padding:0}}
.chk li{{position:relative;padding-left:28px;margin-bottom:9px;font-size:14.5px}}
.chk li:before{{content:"";position:absolute;left:0;top:3px;width:18px;height:18px;border-radius:50%;background:#E3F4EA url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%231E8E4E' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M5 12.5l4.5 4.5L19 7.5'/%3E%3C/svg%3E") center/12px no-repeat}}
.gl{{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:10px}}
.gl a{{display:inline-block;border:1.5px solid var(--navy);border-radius:999px;padding:7px 14px;font:600 13.5px Inter,system-ui,sans-serif;color:var(--navy);text-decoration:none}}
.gl a:hover{{background:var(--navy);color:#fff}}
.simlist{{list-style:none;margin:0;padding:0}}
.simlist li{{border-top:1px solid var(--line)}}.simlist li:first-child{{border-top:0}}
.simlist a{{display:flex;flex-direction:column;padding:13px 28px 13px 0;text-decoration:none;position:relative}}
.simlist a:after{{content:"›";position:absolute;right:4px;top:50%;transform:translateY(-50%);font-size:24px;color:var(--muted)}}
.simlist .st{{font-family:Poppins;font-weight:600;font-size:15px;color:var(--navy)}}
.simlist .sm{{font-size:13px;color:var(--muted)}}
.simlist a:hover .st{{text-decoration:underline}}
@media(max-width:640px){{.prep{{padding:22px 18px}}.prep-grid{{grid-template-columns:1fr}}.pay-amt{{font-size:24px}}}}
.sim-meta{{color:var(--muted);font-size:13px}}
.d-foot{{display:flex;justify-content:space-between;gap:12px;font-size:13px;color:var(--muted);margin-top:20px;flex-wrap:wrap}}
@media(max-width:640px){{.detail{{padding:22px 18px}}.d-head h1{{font-size:22px}}.actions .apply{{flex:1 1 100%;justify-content:center}}}}
footer.site{{border-top:1px solid var(--line);background:#fff;padding:24px 0;font-size:13px;color:var(--muted)}}
footer.site .wrap{{max-width:1160px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}}
footer.site a{{color:var(--navy);text-decoration:none;font-weight:500}}
</style>
<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5134977183220630" crossorigin="anonymous"></script>
</head>
<body>
<header class="site">
  <div class="wrap">
    <a class="brand" href="../index.html" aria-label="OnboardingSA home">
      <svg viewBox="0 0 640 160" xmlns="http://www.w3.org/2000/svg">
        <svg viewBox="0 0 240 240" x="8" y="20" width="120" height="120">
          <rect x="20" y="20" width="200" height="200" rx="46" fill="#12294D"/>
          <path d="M120 56 L160 112 L133 112 L133 168 L107 168 L107 112 L80 112 Z" fill="#E8A33D"/>
          <rect x="76" y="176" width="88" height="14" rx="7" fill="#E8A33D"/>
        </svg>
        <text x="150" y="101" font-family="Poppins,Arial,sans-serif" font-size="60" font-weight="600" letter-spacing="-0.5"><tspan fill="#12294D">Onboarding</tspan><tspan fill="#E8A33D">SA</tspan></text>
      </svg>
    </a>
    <nav class="nav"><a href="../employers/index.html">Employers</a><a href="../about.html">About</a><a href="../account.html" aria-label="My account" title="My account" style="display:inline-flex;align-items:center;vertical-align:middle"><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="10" r="3.2"/><path d="M6.3 18.6c1.3-2.3 3.3-3.5 5.7-3.5s4.4 1.2 5.7 3.5"/></svg></a></nav>
  </div>
</header>
<main>
  <div class="wrap">
    <a class="back-link" href="../index.html">← All jobs</a>
    <div class="detail">
"""

FOOT = """    </div>
  </div>
</main>
<footer class="site">
  <div class="wrap">
    <span>© {year} OnboardingSA · onboardingsa.co.za</span>
    <span><a href="../about.html">About</a> &nbsp;·&nbsp; <a href="../editorial.html">Editorial policy</a> &nbsp;·&nbsp; <a href="../z83.html">Z83 form filler</a> &nbsp;·&nbsp; <a href="../contact.html">Contact</a> &nbsp;·&nbsp; <a href="../privacy.html">Privacy</a> &nbsp;·&nbsp; <a href="../terms.html">Terms</a></span>
  </div>
</footer>
<script>
(function(){{
  var btn=document.getElementById('shareBtn');
  if(!btn) return;
  btn.addEventListener('click',async function(){{
    var url=location.href;
    var data={{title:document.title,text:document.title,url:url}};
    if(navigator.share){{ try{{ await navigator.share(data); return; }}catch(e){{}} }}
    try{{ await navigator.clipboard.writeText(url); }}catch(e){{}}
    btn.classList.add('copied');
    document.getElementById('shareLabel').textContent='Link copied!';
    setTimeout(function(){{ btn.classList.remove('copied'); document.getElementById('shareLabel').textContent='Share this job'; }},2000);
  }});
}})();
</script>
<script>
(function(){{
  var c=document.getElementById('closeChip'); if(!c) return;
  var d=c.getAttribute('data-close'); if(!/^\\d{{4}}-\\d{{2}}-\\d{{2}}$/.test(d)) return;
  var now=new Date(Date.now()+2*3600*1000).toISOString().slice(0,10);   // South African date
  var left=Math.round((Date.parse(d)-Date.parse(now))/86400000);
  var base=c.textContent.split(' \u00b7 ')[0];
  if(left<0){{
    c.textContent='Closed'; c.className='chip close-soon';
    var n=document.createElement('p'); n.className='closed-note';
    n.textContent='This post closed on '+base.replace('Closes ','')+'. Applications are no longer accepted. See the latest jobs on the home page.';
    var h=document.querySelector('main h1'); if(h&&h.parentNode) h.parentNode.insertBefore(n,h.nextSibling);
  }} else if(left<=7){{
    c.textContent=base+(left===0?' \u00b7 closes today':' \u00b7 '+left+' day'+(left===1?'':'s')+' left'); c.className='chip close-soon';
  }} else {{ c.textContent=base; c.className='chip'; }}
}})();
</script>
<script type="module" src="../applied.js"></script>
</body>
</html>
"""

ALL_JOBS = []

APPLY_LINE = re.compile(r"^(How to apply|Reference numbers? to quote|Centres?:|Centre and reference number|Closing date)\b", re.I)


try:
    from write_posts import scrub_all
    scrub_all()                                   # stored post records never keep officer names or direct lines
except Exception as e:
    print("post scrub skipped:", e, file=sys.stderr)


FILLER_SENT = re.compile(r"^(?:These (?:are|qualifications|competencies|skills|requirements)\b[^.]*\b(?:essential|compulsory|required|necessary)\b[^.]*"
                         r"|(?:There are )?[Nn]o (?:other|additional|further)\b[^.]*\b(?:mentioned|stated|listed|specified)\b[^.]*"
                         r"|The reference number[^.]*\bnot (?:mentioned|specified|given|stated)\b[^.]*"
                         r"|[^.]*\b(?:opportunit\w+ for growth|well-established company|growth within)\b[^.]*)\.$")


# Sentences about the advert itself, or about how a requirement should be read, instead of about the job.
META_SENT = re.compile(
    r"\b(?:the advert|the advertisement|the official advert)\b[^.]*\b(?:does not|doesn't|do not|did not|makes it|mentions? (?:a )?preference|"
    r"repeats?|also (?:does|notes))\b"
    r"|\b(?:not|nothing) (?:explicitly )?(?:specif\w*|stated|mentioned|listed|outlined)\b"
    r"|\bno (?:specific|particular|mention|other|additional|further)\b[^.]*\b(?:provided|mentioned|stated|specified|listed|required)\b"
    r"|^There (?:is|are) no (?:mention|specific|compulsory|mentions)\b"
    r"|\b(?:it is implied|it is expected that|is expected, though|should be disregarded|may help improve|repeated in the advert)\b"
    r"|\bas stated in the advert\b|\bwhich is compulsory\.$"
    r"|\bensures? the candidate\b|\bindicates the necessary\b|\bmeans the applicant must\b|\b(?:it|which) (?:refers to|stands for)\b"
    r"|\b(?:are|is) crucial for effectively\b|\bwhich (?:is|are) (?:a )?compulsory requirements?\b|\bwill help the candidate\b|\bthe only (?:qualifications|requirements)\b|\bmentioned in the requirements section\b"
    r"|^(?:While )?[Ss]ome (?:of (?:these|the) )?(?:competencies|skills|requirements)\b[^.]*\b(?:advantage\w*|preferred|mandatory|considered)\b"
    r"|^While some competencies\b|\badvantageous but (?:are )?not (?:required|mandatory)\b"
    r"|^All (?:requirements|the requirements) are based on\b|^(?:It|The requirements) (?:focuses|focus|are based) on\b"
    r"|^For further details, contact\b|^Applications should be sent to the (?:email or portal|specified online portal)\b"
    r"|^All applicants are encouraged to apply, but\b|^Candidates with the specified\b"
    r"|\b, meaning (?:the|that) (?:applicant|candidate)\b|\bunspecified location\b|^While [^.]* is required, other [^.]* (?:are|is) considered advantageous\b|^These (?:qualities|competencies|skills|attributes|traits) are (?:essential|critical|crucial|important|key) for\b|^No [\w ,]*(?:details|information) (?:is|are) (?:provided|given|listed)\b|^This is a compulsory requirement\.$|\bare listed as knowledge rather than\b|^While [^.]* are listed as required\b"
    r"|^The [A-Z][\w ]{2,30} (?:section|part) (?:outlines|emphasi[sz]es|highlights|lists|stresses)\b",
    re.I)
CAPS_SENT = re.compile(r"^[^a-z]{12,}$")          # a sentence shouted in capitals, copied from the advert's notes


def _same(a, b):
    """Two sentences that say the same thing (the writer sometimes repeats a sentence with a word changed)."""
    wa, wb = set(re.findall(r"[a-z0-9]+", a.lower())), set(re.findall(r"[a-z0-9]+", b.lower()))
    return len(wa) >= 6 and len(wb) >= 6 and len(wa & wb) / min(len(wa), len(wb)) >= 0.85


def _fix_text(x):
    x = re.sub(r"\bS,\s?ANC\b", "SANC", x)
    x = re.sub(r"\{([^{}]{1,30})\}", r"(\1)", x)
    x = re.sub(r"\bPret,\s?oria\b|\bPret oria\b|\bPret\.(?=\s|$)|\bPret, Pretoria\b", "Pretoria", x)
    x = re.sub(r"\b([A-Za-z]+),([A-Za-z.]+@[\w.-]+)", r"\1.\2", x)    # "kwadabekaCHC,HRJob@..." in an email address
    x = re.sub(r"^The advert (also )?(?:requires|asks for)\b", lambda m: "The role " + (m.group(1) or "") + "requires", x)
    x = re.sub(r"^The advert (also )?(?:lists|mentions|highlights|notes|specifies|states)\b", lambda m: "The role " + (m.group(1) or "") + "calls for", x)
    x = re.sub(r"\bcompanys\b", "company's", x)
    x = re.sub(r"^It also specifies\b", "It also calls for", x)
    x = re.sub(r"\bis listed as a minimum requirement\b", "is a minimum requirement", x)
    x = re.sub(r",? (?:but|though|although) this is not a (?:mandatory )?requirement(?=\.)", "", x)   # invented gloss on the EE line
    x = re.sub(r"\bZ8[.,]\s?[3T]\b|\bZ8\.T\b", "Z83", x)                  # "Z8,3" / "Z8.T" broken in the advert's PDF
    x = re.sub(r"\b([A-Z]{1,4}),([A-Z]{1,4}\d)", r"\1\2", x)               # "DH,ET06/12/2026"
    return x


def tidy_post(post, j):
    """Fixed rules on a finished post: no filler sentences about the advert, no line said twice, and for a
    company post a plain account of how to apply (the writer once sent readers to an email the advert never gave)."""
    for k in ("intro", "role", "requirements", "apply"):
        sents = [x for x in re.split(r"(?<=[.!?])\s+", post[k].strip()) if x]
        out, seen = [], set()
        for x in sents:
            x = _fix_text(x)
            key = "licence" if re.search(r"driv\w*.{0,3}s?\s*licen[cs]e", x, re.I) and len(x) < 90 else x.lower()
            if FILLER_SENT.match(x) or META_SENT.search(x) or CAPS_SENT.match(x) or key in seen or any(_same(x, o) for o in out):
                continue
            seen.add(key)
            out.append(x)
        post[k] = " ".join(out) if out else post[k]
    parts = [x.strip() for x in (j.get("job_title") or "").split(" - ")]
    if (j.get("employer") or "") == "TFG" and len(parts) >= 3:          # "Store Manager - Sneaker Factory - Philippi": a TFG shop brand,
        b = re.escape(parts[1])                                          # which the writer once took for a factory
        for k in ("intro", "role"):
            post[k] = re.sub(r"\bTFG, an? " + b + r" (?:based|located) in ([^.]*?), (is|are)\b", lambda m: f"TFG's {parts[1]} store in {m.group(1)} {m.group(2)}", post[k], flags=re.I)
            post[k] = re.sub(r"\b(their|its) " + b + r" (?:located|based) in ", lambda m: f"{m.group(1)} {parts[1]} store in ", post[k], flags=re.I)
    from job_extras import source_of
    ref = (j.get("reference_no") or "").strip()
    if source_of(j) == "gov" and ref and not re.match(r"(?:PSV|KZNH)-", ref) and ref.lower() not in post["apply"].lower() and not re.search(r"[A-Z]{2,}[\s/-]*\d", post["apply"]):
        post["apply"] = post["apply"].rstrip() + f" The reference number to quote is {ref}."
    if source_of(j) != "gov":
        emp = j.get("employer") or "the employer"
        when = f" before it closes on {fmt_date(j['closing_date'])}" if j.get("closing_date") else ", as soon as you can, because the post closes once it is filled"
        post["apply"] = (f"Applications go through {emp}'s own careers site. Use the button at the top of this page to open the "
                         f"official advert, create or sign in to your profile there and apply{when}.")
    return post


def our_post(j):
    """The OnboardingSA write-up of this advert (write_posts.py), if one passed its checks for this exact advert."""
    from write_posts import load, advert_hash
    from write_posts import writable
    rec = load(j.get("id", ""))
    if not writable(j):
        return None                                    # a one-line advert: no post can describe the job without inventing it
    if rec and rec.get("verified") and rec.get("post") and rec.get("hash") == advert_hash(j):
        from write_posts import tidy, check, advert
        post = tidy(dict(rec["post"]))
        # rules 6: the page is our own paragraphs only. A list post from before is not a finished post.
        if "role" not in post or check(dict(post), advert(j)):
            return None
        return tidy_post(post, j)
        # Only when the advert itself lists requirements and duties: with nothing to go on, the model invents them.
        if len((j.get("requirements") or "").split()) < 15 or len(post.get("duties") or []) < 2:
            return None
        # A compulsory registration always belongs in "Read this first", copied from the post's own requirement line.
        adv = (j.get("requirements") or "") + " " + (j.get("about_role") or "")
        if re.search(r"compulsory registration|registration with (the )?[A-Z]", adv) and "regist" not in post["read_first"].lower():
            reg = next((r for r in post.get("requirements", []) if "regist" in r.lower()), "")
            if reg:
                post["read_first"] = post["read_first"].rstrip() + " " + reg.rstrip(".") + "."
        post = _clean_post(post, j)
        # A required driver's licence always belongs in "Read this first" too: it rules people out.
        req_lines = [l for l in re.split(r"\n|(?<=[.;])\s+", j.get("requirements") or "") if re.search(r"driv\w*\s*licen[cs]e", l, re.I)]
        if req_lines and not any(OPTIONAL_WORDS.search(l) for l in req_lines) and post.get("read_first") \
                and not re.search(r"licen[cs]e", post["read_first"], re.I):
            code = re.search(r"\bcodes?\s*\(?\s*(EB|B|EC1|C1|EC|C|A1|A|08|10)\b", " ".join(req_lines), re.I)
            post["read_first"] = post["read_first"].rstrip() + " A valid driver's licence" + \
                (f" (code {code.group(1).upper()})" if code else "") + " is required."
        # The qualification asked for rules people out too: when the advert's first requirement names an NQF level,
        # degree or diploma and "Read this first" names no qualification, copy that line in.
        STRONG = (r"\bNQF\s*(?:level\s*)?0?[5-9]|\bdegree\b(?! of)|\bdiploma\b|bachelor|B\.?\s?Com\b|B\.?\s?Tech\b|\bLLB\b|"
                  r"honours|\bN[3-6]\b|post-?graduate|masters?\b|undergraduate|tertiary qualification")
        top = re.split(r"(?mi)^(?:Knowledge|Skills|Competencies|Generic|Technical|Personal Attributes|Core)\b[^\n]*$", j.get("requirements") or "", 1)[0]
        q = next((l.strip() for l in top.split("\n") if re.search(STRONG, l, re.I)), "")   # the qualification block, not the skills list
        if q and post.get("read_first") and not OPTIONAL_WORDS.search(q) and len(q) < 300 and \
                not re.search(STRONG + r"|\bR425\b|\bR683\b|\bM\.?Sc\b|\bB\.?Sc\b|\bMBCh?B\b|\bPhD\b|\bB\.?A\b|qualification (?:in|that allows)\b", post["read_first"], re.I):
            q = re.sub(r"^(?:An?|The)\s+", "", q.rstrip(". "))
            first = q.split(" ", 1)[0]
            if re.fullmatch(r"(?:Degree|Diploma|Bachelor\w*|Relevant|Appropriate|Recognised|Recognized|Undergraduate|Minimum|Senior|National)\b.*", first):
                q = q[0].lower() + q[1:]
            q = re.sub(r"(?<=\w )Qualification\b", "qualification", q)
            post["read_first"] = post["read_first"].rstrip() + " The advert asks for: " + q + "."
        # An SMS post needs the Nyukela certificate: say so when the advert asks for it.
        if re.search(r"nyukela|pre-?entry (?:certificate|programme)|senior management (?:service )?pre-?entry",
                     j.get("requirements") or "", re.I) and post.get("read_first") \
                and not re.search(r"nyukela|pre-?entry", post["read_first"], re.I):
            post["read_first"] = post["read_first"].rstrip() + " A Nyukela certificate (SMS pre-entry programme) is required before appointment."
        return post if post.get("read_first") else None
    return None


def A_AN(t):
    """'a SS&C Analyst' -> 'an SS&C Analyst' (letters read out), 'an Personal' -> 'a Personal'."""
    t = re.sub(r"\b([Aa]) (?=(?:[FHLMNRSX][A-Z&]{1,5}\b|[AEIO][a-z]+\b|[AEIOU][A-Z&]{1,5}\b))", lambda m: m.group(1) + "n ", t)
    return re.sub(r"\b([Aa])n (?=[B-DF-HJ-NP-TV-Z][a-z])", lambda m: m.group(1) + " ", t)


OPTIONAL_WORDS = re.compile(r"advantage|preferab|preferred|desir|beneficial|\bideal|recommended|if (?:applicable|available)|where applicable", re.I)
PREF = re.compile(r"\b(prefer\w*|ideal\w*|advantage\w*|beneficial|desirable|nice to have|bonus|will be an asset)\b", re.I)
# Words that mark the clause BEFORE them as preferred ("X will be an advantage", "X (preferable)").
# "preferably", "ideally" and "preference will be given" qualify what follows, not what came before.
POSTFIX = re.compile(r"\b(preferred|preferable|advantage|advantageous|beneficial|desirable|nice to have|will be an asset)\b", re.I)
PREF_HEAD = re.compile(r"^\W*(?:[A-Za-z&]+\s*){0,2}[\(:\-]?\s*(ideal|preferred|advantageous|beneficial|desirable|nice to have|added advantage|bonus)\b", re.I)
HEADING_LINE = re.compile(r"^[^.]{0,80}:\s*$")
NEED = re.compile(r"\b(must|required|require[sd]?|need|needs|essential|compulsory|mandatory)\b", re.I)
FILLER = re.compile(r"\b(no|not)\b[^.]*\b(mentioned|specified|stated|listed|given)\b|\bthere is no mention\b|\bno mention of\b", re.I)
NEGATIVE = re.compile(r"\b(no|not|none|without)\b", re.I)
RULE_WHERE = re.compile(r"\b(must|should|need to|required to|applicants?)\b[^.]*\b(be based|live|living|reside|residing|stay|staying|be from)\b"
                        r"|\b(must|should)\s+(?:be\s+)?(?:a\s+)?resident", re.I)
RESIDE = re.compile(r"\bresid\w*|\blive (?:in|within)|living (?:in|within)|staying (?:in|within)|within a radius|\blocal (?:resident|applicant|candidate)s?"
                    r"|from the (?:local )?(?:area|community|municipality)|\bproof of (?:residence|address)", re.I)
BENEFIT_HEAD = re.compile(r"(you will have access to|we offer|what we offer|benefits|you will get)", re.I)
BOILER = re.compile(r"(employment equity (plan|target)s?\b|equity plan and targets|equal opportunit|encourage[sd]? .{0,40}disabilit|committed to an organisational culture)", re.I)
WORD = re.compile(r"[A-Za-z][A-Za-z+#]{3,}")
STOP = {"with","from","that","this","have","must","will","your","their","they","applicants","candidates","required","need","needs","experience","years","least","minimum","relevant","appropriate","equivalent","qualification","also","should","able"}


def _words(s):
    return {w.lower() for w in WORD.findall(s or "")} - STOP


def _advert_lines(j):
    """Each advert line with the heading it sits under, so 'Ideal or Preferred' sections are known."""
    out, head = [], ""
    for part in ("requirements", "about_role", "responsibilities"):
        for l in (j.get(part) or "").split("\n"):
            l = l.strip()
            if not l:
                continue
            if HEADING_LINE.match(l):
                head = l
                continue
            out.append((l, head))
    return out


def _match(text, lines):
    """The advert line this text was taken from, if one clearly matches."""
    w = _words(text)
    best, score = None, 0.0
    for l, h in lines:
        lw = _words(l)
        if not lw or not w:
            continue
        common = len(w & lw)
        sc = common / min(len(w), len(lw)) + common / len(w | lw)
        nums = set(re.findall(r"\d+", text))
        if nums and nums <= set(re.findall(r"\d+", l)):
            sc += 1
        if sc > score:
            best, score = (l, h), sc
    if not best:
        return None
    bw = _words(best[0])
    common = len(w & bw)
    if (common >= 3 and common / min(len(w), len(bw)) >= 0.6) or (common >= 2 and w == bw):
        return best
    # a short sentence ("A tertiary qualification in IT is required") whose every word is in one advert line
    if 1 <= len(w) <= 2 and w <= bw:
        return best
    return None


def _preferred(text, hit):
    """True when the advert marks this item as preferred: under a preferred heading such as
    "Qualifications (Ideal or Preferred):", or in the clause that ends "will be an advantage"."""
    line, head = hit
    if head and PREF_HEAD.search(head):
        return True
    w = _words(text)
    for m in POSTFIX.finditer(line):
        before = line[:m.start()]
        clause = re.split(r"(?<=[.;,])\s+|\.(?=[A-Z])|\s+(?=(?:A|An) [a-z]+ )", before)[-1]
        cw = _words(" ".join(clause.split()[-14:]))
        if w and cw and len(w & cw) >= 2 and len(w & cw) / min(len(w), len(cw)) >= 0.6:
            return True
    return False


_BODY = re.compile(r"\b(?:[A-Z][a-z’']+\s+(?:(?:of|for|and)\s+)?)+(?:Council|Board|Institute|Authority|Association|Agency|"
                   r"Commission|Society)(?:\s+(?:of|for)\s+(?:[A-Z][a-z]+\s?)+)?")
_PROVS = ("Eastern Cape", "Free State", "Gauteng", "KwaZulu-Natal", "Limpopo", "Mpumalanga", "North West",
          "Northern Cape", "Western Cape")


def _norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower().replace("’", "'"))


def _unsupported(s, j, where_only=False):
    """A name in our sentence (a council, a body, a place) that the advert never mentions was made up:
    'They must be registered with the Legal Practice Council' when the advert names no council."""
    where = _norm(" ".join(str(j.get(k) or "") for k in ("location", "province", "job_title")))
    for p in _PROVS:                                    # a province the post is not in
        if p in s and _norm(p) not in where:
            return p
    if where_only:
        return None
    full = " " + _norm(" ".join(str(j.get(k) or "") for k in ("job_title", "employer", "location", "province",
                                                                "about_role", "requirements", "responsibilities"))) + " "
    m = re.search(r"\bregist\w*\s+(?:with|at|by)\s+(?:the\s+)?([^.,;]+)", s, re.I) or \
        re.search(r"\b([A-Z][A-Za-z]*[A-Z]{2,}[A-Za-z]*)\s+registration\b", s)          # "SAQA registration is compulsory"
    if m:                                               # "must be registered with SAQA": the advert must say registration
        toks = [t for t in re.findall(r"[A-Za-z]+", m.group(1)) if t[0].isupper()]
        sents = re.split(r"(?<=[.\n])\s", " ".join(str(j.get(k) or "") for k in ("requirements", "about_role", "responsibilities")))
        if toks and not any(re.search(r"regist", x, re.I) and any(t.lower() in x.lower() for t in toks) for x in sents):
            return m.group(0)
    for m in _BODY.finditer(s):                         # councils, boards, institutes: by full name or initials
        name = m.group(0)
        initials = "".join(w[0] for w in name.split() if w[0].isupper()).lower()
        if f" {_norm(name).strip()} " not in full and f" {initials} " not in full:
            return name
    return None


DUTY_START = (r"(?:supervise|provide|carry out|analyse|prepare|review|evaluate|research|ensure|correct|keep|study|compile|"
              r"manage|maintain|monitor|conduct|develop|coordinate|co-ordinate|facilitate|liaise|implement|draft|assist|"
              r"support|attend|administer|render|oversee|identify|perform|capture|process|update|verify|check|receive|"
              r"record|file|arrange|plan|organise|organize|advise|investigate|report|submit|handle|send|sort|open|"
              r"operate|hand|lock|undertake|electronic|distribute|frank|scan)\b")


def _clean_post(post, j):
    """Deterministic checks against the advert: preferred is never shown as required, no invented
    location rules, no filler, and benefits or equity statements are not listed as requirements."""
    lines = _advert_lines(j)
    advert = " ".join([j.get("requirements") or "", j.get("responsibilities") or ""]
                      + (j.get("about_role") or "").split("\n")[1:])      # not our own "is hiring ... based in" line
    lives = RESIDE.search(advert)
    keep = []
    for s in re.split(r"(?<=[.!?])\s+", (post.get("read_first") or "").strip()):
        if not s:
            continue
        if FILLER.search(s):
            continue
        if _unsupported(s, j):
            continue                                   # names a body, place or document the advert does not
        if RULE_WHERE.search(s) and not lives:
            continue                                   # "You must live in Limpopo": the advert sets no such rule
        hit = _match(s, lines)
        if NEGATIVE.search(s) and not (hit and NEGATIVE.search(hit[0])):
            continue                                   # "No licence is needed": the advert does not say so
        if hit and NEED.search(s) and not PREF.search(s) and _preferred(s, hit):
            continue
        keep.append(s)
    if keep:
        keep[0] = re.sub(r"^They (must|should|need to) also\b", r"Applicants \1", keep[0])
        keep[0] = re.sub(r"^They also\b", "Applicants", keep[0])
    post["read_first"] = " ".join(keep)
    if isinstance(post.get("intro"), str):              # a province the post is not in
        sents = [x for x in re.split(r"(?<=[.!?])\s+", post["intro"].strip()) if x]
        ok = [x for x in sents if not _unsupported(x, j, where_only=True)]
        post["intro"] = " ".join(ok if ok else sents[:1])
        if ok != sents and not ok:
            post["intro"] = ""
    for k in ("intro", "read_first"):
        if isinstance(post.get(k), str):
            post[k] = A_AN(post[k])
    req_lines = [(l.strip(), "") for l in (j.get("requirements") or "").split("\n") if l.strip()]
    duty_lines = [(l.strip(), "") for l in (j.get("responsibilities") or "").split("\n") if l.strip()]
    reqs = []
    for r in post.get("requirements") or []:
        if BOILER.search(r):
            continue
        dh = _match(r, duty_lines) if duty_lines and str(j.get("id", "")).startswith(("PSV-", "KZNH-")) else None
        if dh and not _match(r, req_lines) and re.match(DUTY_START, dh[0], re.I) and \
                not re.search(r"knowledge|skill|experience|abilit|qualif|degree|diploma|licen|certificate", r, re.I):
            continue                                   # a duty turned into a requirement ("Must be able to scan files")
        hit = _match(r, lines)
        if hit and BENEFIT_HEAD.search(hit[1]):
            continue
        if hit and not PREF.search(r) and _preferred(r, hit):
            r = r.rstrip(". ") + " (preferred)"
        reqs.append(r)
    post["requirements"] = reqs
    return post


def apply_lines(j):
    """The advert's own application instructions, kept word for word: addresses and references must be exact."""
    return [l.strip() for l in (j.get("about_role") or "").split("\n") if APPLY_LINE.match(l.strip())]


def render(j):
    post=our_post(j)
    title=esc(j.get("job_title"))
    employer=esc(j.get("employer"))
    jid=j.get("id","")
    canonical=f"{SITE}/{OUT_DIR}/"+re.sub(r'[^A-Za-z0-9_\-]','-',jid)+".html"
    _loc, _prov = (j.get("location","") or "").strip(), (j.get("province","") or "").strip()
    loc_line = _loc if (_prov and _prov.lower() in _loc.lower()) else ", ".join([x for x in [_loc, _prov] if x])
    dl=days_left(j.get("closing_date"))
    soon = dl is not None and dl<=7
    # avatar
    base=slug_logo(j.get("employer"))
    if str(jid).upper().startswith(("PSV-", "KZNH-")):   # DPSA circular / provincial department posts: government logo
        base="government"
    elif str(jid).upper().startswith("SAPS-"):   # SAPS posts: SAPS logo
        base="saps"
    gold=" gold" if j.get("featured","").lower()=="yes" else ""
    ini=esc(initials(j.get("employer")))
    if base:
        logo_img=(f'<img src="{LOGO_BASE}{esc(base)}.png" alt="{employer} logo" loading="lazy" '
                  f'onerror="this.onerror=null;this.replaceWith(document.createTextNode(\'{ini}\'))">')
        avatar=f'<div class="avatar{gold}">{logo_img}</div>'
    else:
        avatar=f'<div class="avatar{gold}">{ini}</div>'
    # meta description
    body_txt=(post["intro"] if post else (j.get("about_role","") or j.get("responsibilities","") or j.get("requirements","")))
    metadesc=esc((f"{j.get('job_title','')} at {j.get('employer','')}. " + body_txt)[:155])
    # schema
    region=j.get("province","")
    if not region or region=="National":
        region=province_of(j.get("location",""))
    schema={
        "@context":"https://schema.org/","@type":"JobPosting",
        "title":re.split(r" - ", j.get("job_title",""))[0].strip() if j.get("employer")=="TFG" else j.get("job_title",""),   # the job only, not "- JD Sports - Canal Walk"
        "description":("".join(f"<p>{esc(post[k])}</p>" for k in ("intro", "role", "requirements", "apply")) if post else   # Google wants paragraph breaks
                       (j.get("about_role","")+" "+j.get("responsibilities","")+" "+j.get("requirements","")).strip()) or j.get("job_title",""),
        "datePosted":j.get("posted_date","") or TODAY_ISO,
        "validThrough":j.get("closing_date","") or None,
        "employmentType":emptype_schema(j.get("employment_type","")),
        "hiringOrganization":{"@type":"Organization","name":j.get("employer","")},
        "jobLocation":{"@type":"Place","address":{k:v for k,v in {"@type":"PostalAddress",
            "addressLocality":j.get("location","") or j.get("province",""),
            "addressRegion":region if j.get("province","") not in FOREIGN else "","addressCountry":FOREIGN.get(j.get("province",""),"ZA")}.items() if v}},
        "baseSalary":base_salary(j.get("salary","")),
        "directApply":False,
    }
    schema={k:v for k,v in schema.items() if v is not None}
    schema_json=json.dumps(schema, ensure_ascii=False)

    # thin pages (little unique content) get noindex and are left out of the sitemap
    # a page is indexed only with a finished OnboardingSA post for its current advert; the employer's text alone is not
    unique_words=len(" ".join(post[k] for k in ("intro", "role", "requirements", "apply")).split()) if post else 0
    is_thin = not post or unique_words < THIN_WORDS
    robots = '<meta name="robots" content="noindex,follow">\n' if is_thin else ''

    head=HEAD.format(title=title, employer=employer, metadesc=metadesc,
                     canonical=canonical, schema=schema_json, robots=robots)
    # Job pages carry the employer's own advert text, so they never carry ads (AdSense "low value content").
    # Ads stay only on pages with OnboardingSA's own writing: guides and tools. Not the homepage (a list of adverts).
    if True:
        head=head.replace('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5134977183220630" crossorigin="anonymous"></script>\n','')

    chips=""
    if j.get("employment_type"): chips+=f'<span class="chip">{esc(j.get("employment_type"))}</span>'
    if j.get("salary"): chips+=f'<span class="chip">{esc(j.get("salary"))}</span>'
    if j.get("category") and j.get("category","").lower()!=(j.get("employment_type") or "").lower(): chips+=f'<span class="chip">{esc(j.get("category"))}</span>'
    if j.get("closing_date"):
        cd=esc(fmt_date(j.get("closing_date")))
        extra=(" · closes today" if dl==0 else f" · {dl} day{'s' if dl!=1 else ''} left") if (soon and dl is not None and dl>=0) else ""
        chips+=f'<span class="chip {"close-soon" if soon else ""}" id="closeChip" data-close="{esc(j.get("closing_date",""))[:10]}">Closes {cd}{extra}</span>'
    else:
        chips+='<span class="chip">Open until filled</span>'

    apply=""
    apply_url=j.get("official_apply_url","")
    is_pdf = apply_url.lower().split("?")[0].endswith(".pdf")
    if apply_url and is_pdf:
        apply=(f'<a class="apply" href="{esc(apply_url)}" target="_blank" rel="noopener">'
               f"View the official advert (PDF) "
               f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 17L17 7M17 7H8M17 7v9"/></svg></a>')
    elif apply_url:
        apply=(f'<a class="apply" href="{esc(apply_url)}" target="_blank" rel="noopener">'
               f"Apply on {employer}'s official site "
               f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 17L17 7M17 7H8M17 7v9"/></svg></a>')
    if is_pdf:
        handoff=('<p class="handoff">Follow the “How to apply” instructions below and quote the reference number. '
                 'Government posts are free to apply for. OnboardingSA never charges you and never collects your application.</p>')
    else:
        handoff=(f'<p class="handoff">You\'ll be taken to {employer}\'s official careers page to apply. '
                 f'OnboardingSA never charges you and never collects your application.</p>') if apply_url else ""

    sections=""
    paras=lambda t: "".join(f"<p>{esc(x.strip())}</p>" for x in re.split(r"\n\s*\n|\n", t) if x.strip())
    if post:
        sections+=f'<div class="section">{paras(post["intro"])}</div>'
        sections+=f'<div class="section"><h2>What the job involves</h2>{paras(post["role"])}</div>'
        sections+=f'<div class="section"><h2>What you need</h2>{paras(post["requirements"])}</div>'
        sections+=f'<div class="section"><h2>How to apply</h2>{paras(post["apply"])}</div>'
    elif j.get("about_role"):
        sections+=f'<div class="section"><h2>About the role</h2><p>{esc(j.get("about_role"))}</p></div>'
    resp=[] if post else to_list(j.get("responsibilities"))   # the post already covers the duties
    if resp:
        sections+='<div class="section"><h2>Responsibilities</h2><ul>'+li_items(resp)+'</ul></div>'
    reqs=[] if post else to_list(j.get("requirements"))
    if reqs:
        sections+='<div class="section"><h2>Requirements</h2><ul>'+li_items(reqs)+'</ul></div>'
    elif not post and not re.search(r"(?i)qualification|experience|degree|diploma|matric|grade 12",
                                    (j.get("about_role") or "")+(j.get("responsibilities") or "")):
        sections+=('<div class="section"><h2>Requirements</h2><p>The advert text we could read does not list the '
                   'requirements. Read them in the official advert before you apply.</p></div>')

    foot_meta=""
    ref=str(j.get("reference_no") or "")
    if ref.startswith("eskom_"):                       # our own page name, not Eskom's number: use the advert's own
        m=re.search(r"Reference [Nn]umber:\s*([A-Z0-9/-]+)", j.get("about_role") or "")
        ref=m.group(1) if m else ""
    ref=re.sub(r"^sasol_", "", ref)                    # Sasol's own requisition number
    if ref and not ref.startswith(("OMNIA-", "HEINEKEN-", "TFG-")): foot_meta+=f'<span>Ref: {esc(re.sub(r"^(TRANSNET|AECI|CAPITEC|SAB|PNP|FRB|SB|VP|OUT|RW)-", "", ref))}</span>'
    else: foot_meta+="<span></span>"
    if j.get("posted_date"): foot_meta+=f'<span>Posted {esc(fmt_date(j.get("posted_date")))}</span>'

    featured_badge=('<div style="font-family:Poppins;font-weight:600;font-size:11px;color:var(--gold-600);margin-bottom:4px">★ FEATURED</div>'
                    if j.get("featured","").lower()=="yes" else "")

    from job_extras import render_extras
    extras=render_extras(j, ALL_JOBS, lambda i: re.sub(r'[^A-Za-z0-9_\-]', '-', i or ''), group_for,
                         extra_docs=(post or {}).get("documents") or [], prose=bool(post))
    grp=group_for(j.get("employer"))
    more=(f'<div class="section"><a href="../employers/{grp["slug"]}.html" style="font-family:Poppins;font-weight:600;font-size:14.5px;color:var(--navy)">'
          f'See all {esc(grp["short"])} jobs →</a></div>') if grp else ""
    body=f"""      <div class="d-head">
        {avatar}
        <div>
          {featured_badge}
          <h1>{title}</h1>
          <div class="d-emp">{employer}</div>
          <div class="d-loc">{esc(loc_line)}</div>
        </div>
      </div>
      <div class="chips">{chips}</div>
      <div class="actions">{apply}<button class="share" id="shareBtn"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12v7a1 1 0 001 1h14a1 1 0 001-1v-7"/><path d="M16 6l-4-4-4 4"/><path d="M12 2v14"/></svg><span id="shareLabel">Share this job</span></button></div>
      {handoff}
      {sections}
      {more}
      <div class="d-foot">{foot_meta}</div>
    </div>
    {extras}
    <div>
"""
    foot=FOOT.format(year=datetime.date.today().year)
    return head+body+foot, is_thin

def main():
    with open("jobs.json","r",encoding="utf-8") as f:
        jobs=json.load(f)
    global ALL_JOBS
    ALL_JOBS=[x for x in jobs if x.get("status","live")=="live"]
    os.makedirs(OUT_DIR, exist_ok=True)
    # clear old pages
    for fn in os.listdir(OUT_DIR):
        if fn.endswith(".html"):
            os.remove(os.path.join(OUT_DIR, fn))
    urls=[]
    thin_count=0
    for j in jobs:
        jid=j.get("id","")
        if not jid: continue
        safe=re.sub(r'[^A-Za-z0-9_\-]', '-', jid)
        path=os.path.join(OUT_DIR, safe+".html")
        html_str, is_thin = render(j)
        with open(path,"w",encoding="utf-8") as f:
            f.write(html_str)
        if is_thin:
            thin_count+=1            # noindexed: page exists for users, but kept out of the sitemap
        else:
            urls.append(f"{SITE}/{OUT_DIR}/{safe}.html")
    print(f"Wrote static job pages ({len(urls)} indexable, {thin_count} thin/noindex).", file=sys.stderr)
    # sitemap with main pages + all job pages
    main_pages=["/","/index.html","/about.html","/contact.html","/privacy.html","/terms.html",
               "/guide-index.html","/z83.html","/editorial.html","/guide-ats-friendly-cv.html","/guide-z83-form-explained.html",
               "/guide-learnerships.html","/guide-bursaries.html","/guide-job-scams.html",
               "/guide-first-interview.html"]
    sm=['<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in main_pages:
        sm.append(f"  <url><loc>{SITE}{p}</loc></url>")
    for u in urls:
        sm.append(f"  <url><loc>{u}</loc></url>")
    sm.append("</urlset>")
    with open("sitemap.xml","w",encoding="utf-8") as f:
        f.write("\n".join(sm))
    print(f"Wrote sitemap.xml with {len(main_pages)+len(urls)} urls.", file=sys.stderr)

if __name__=="__main__":
    main()
