"""Check every page of the built site. Prints each problem and exits with an error if any are found,
so the GitHub run turns red and GitHub emails the owner.

Checks:
  1. every internal link and image points to a file that exists
  2. every job page has a title, an employer, an apply or advert link, and valid JobPosting structured data
  3. every sitemap URL exists and is indexable; no noindex page is in the sitemap
  4. ads appear only on guides and the Z83 tool
  5. no em or en dashes in page text
  6. nothing links to apply.html (not public yet)
  7. job pages built from a post show every post section
  8. no officer's name (Mr/Mrs/Ms + initials + surname, or a name given as the enquiries contact) and no cellphone number on any page
"""
import glob, html, json, os, re, sys

SITE = "https://www.onboardingsa.co.za"
AD_OK = re.compile(r"^(guide-[\w-]+|z83)\.html$")
problems = []
PERSON = re.compile(r"\b(?i:Mr|Mrs|Ms|Miss)\b\.?\s*/?\s*(?:[A-Z]{1,3}(?:[./]\s*|\s+))+(?:[A-Z][a-z'\-]{2,}|[A-Z]{3,})\b")
FULL_PERSON = re.compile(r"\b(?:Mr|Mrs|Ms|Miss)\.?\s+(?!(?:Word|Excel|Office|Outlook|PowerPoint|Power|Teams|Project|Access|"
                         r"Visio|Windows|Exell|Dynamics|SharePoint|Sharepoint)\b)[A-Z][a-z]+\s+[A-Z][a-z'\-]{2,}\b")
NAMED = re.compile(r"\b(?:Mr|Mrs|Ms|Miss)\.\s+[A-Z][a-z]{2,}\b(?=\s*[/:])")     # "Ms. Ninifie / Ms. Fiki:"
GROUP = re.compile(r"\b(?:Mesdames|Messrs)\b|enquiries should be directed to (?:Mr|Mrs|Ms|Dr)\b")   # "Mesdames, Kotze Elizba, ..."
CONTACT = re.compile(r"(?i:enquiries|contact(?:\s+person)?)\s*:?\s*(?:(?i:Mr|Mrs|Ms|Dr)\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s*,?\s*(?i:Tel)")
CELL = re.compile(r"(?<!\d)(?:\+27\s?|0)(?:6\d|7\d|8[1-4])[\s.\-]?(?!000[\s.\-]?0000)\d{3}[\s.\-]?\d{4}(?!\d)")   # "072 000 0000" is a guide example


def bad(page, msg):
    problems.append(f"{page}: {msg}")


pages = sorted(glob.glob("*.html") + glob.glob("jobs/*.html") + glob.glob("employers/*.html"))
texts = {p: open(p, encoding="utf-8").read() for p in pages}

for p, t in texts.items():
    base = os.path.dirname(p)
    for ref in re.findall(r'(?:href|src)="([^"]+)"', t):
        if "${" in ref or re.match(r"^(https?:|mailto:|tel:|javascript:|#|data:)", ref):
            continue
        clean = ref.split("#")[0].split("?")[0]
        path = os.path.normpath(clean.lstrip("/") if clean.startswith("/") else os.path.join(base, clean))
        if clean.endswith("/"):
            path = os.path.join(path, "index.html")
        if path in ("", "."):
            continue
        if not os.path.exists(path):
            bad(p, f"broken link {ref}")
        if path.endswith("apply.html"):
            bad(p, "links to apply.html")
    body = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", t)
    visible = html.unescape(re.sub(r"<[^>]+>", " ", body))
    if "—" in visible or "–" in visible:
        bad(p, "contains an em or en dash")
    m = PERSON.search(visible) or FULL_PERSON.search(visible) or CELL.search(visible) or CONTACT.search(visible) or NAMED.search(visible) or GROUP.search(visible)
    if m:
        bad(p, f"shows a person's name or cellphone number: {m.group(0)!r}")
    has_ads = "adsbygoogle" in t
    if has_ads and not AD_OK.match(os.path.basename(p)) or (has_ads and "/" in p):
        bad(p, "carries ads but is not a guide or the Z83 tool")

for p in glob.glob("jobs/*.html"):
    t = texts[p]
    if "noindex" in t[:4000] and "<h1" not in t:
        continue
    if not re.search(r"<h1[^>]*>\s*\S", t):
        bad(p, "no job title")
    if 'class="apply"' not in t:
        bad(p, "no apply or official advert link")
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)
    if not m:
        bad(p, "no structured data")
    else:
        try:
            d = json.loads(m.group(1))
            for k in ("title", "datePosted", "hiringOrganization", "description"):
                if not d.get(k):
                    bad(p, f"structured data missing {k}")
            if d.get("@type") != "JobPosting":
                bad(p, "structured data is not a JobPosting")
        except ValueError:
            bad(p, "structured data is not valid JSON")
    if "Read this first:" in t:
        for h in ("What the role involves", "<h2>Requirements</h2>"):
            if h not in t:
                bad(p, f"post is missing the section {h}")

try:
    sm = open("sitemap.xml", encoding="utf-8").read()
except OSError:
    sm = ""
    bad("sitemap.xml", "missing")
for u in re.findall(r"<loc>([^<]+)</loc>", sm):
    path = u.replace(SITE, "").lstrip("/") or "index.html"
    if not os.path.exists(path):
        bad("sitemap.xml", f"lists a missing page {u}")
    elif 'name="robots" content="noindex' in texts.get(path, ""):
        bad("sitemap.xml", f"lists a noindex page {u}")

for line in problems[:300]:
    print(line)
print(f"Checked {len(pages)} pages: {len(problems)} problems.")
sys.exit(1 if problems else 0)
