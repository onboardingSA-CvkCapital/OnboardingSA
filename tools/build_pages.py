"""Build simple content pages (editorial.html, cv.html) from the site shell (about.html)."""
import re, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
ADS = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5134977183220630" '
       'crossorigin="anonymous"></script>')
PAGES = {
    "editorial": dict(title="Editorial policy | OnboardingSA",
                      desc="How OnboardingSA finds jobs, what we change in adverts and what we never change, how we write our guides, and how to report a mistake.",
                      body="editorial_body.html", css="", scripts="", ads=False),
}

def build(name, extra=None):
    p = dict(PAGES.get(name, {}), **(extra or {}))
    shell = (ROOT / "about.html").read_text(encoding="utf-8")
    body = (ROOT / "tools" / p["body"]).read_text(encoding="utf-8")
    url = f"https://www.onboardingsa.co.za/{name}.html"
    h = re.sub(r"<title>.*?</title>", "<title>" + p["title"] + "</title>", shell, count=1, flags=re.S)
    h = re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="' + p["desc"] + '">', h, count=1)
    h = re.sub(r'<link rel="canonical"[^>]*>\n?', "", h)
    head_extra = p["css"] + "</style>\n" + '<link rel="canonical" href="' + url + '">' + p.get("ld", "") + ("\n" + ADS if p["ads"] else "")
    h = h.replace("</style>", head_extra, 1)
    s = h.index("</header>") + len("</header>"); e = h.index('<footer class="site">')
    h = h[:s] + "\n\n" + body.strip() + "\n\n" + h[e:]
    if p["scripts"]:
        h = h.replace('<script type="module" src="acct.js"></script>', p["scripts"] + '\n<script type="module" src="acct.js"></script>', 1)
    assert "—" not in h and "–" not in h, "dash found in " + name
    (ROOT / f"{name}.html").write_text(h, encoding="utf-8")
    print(f"{name}.html", len(h))

if __name__ == "__main__":
    for n in (sys.argv[1:] or PAGES):
        build(n)
