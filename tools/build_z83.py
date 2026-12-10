"""Build z83.html from the site shell (about.html) and tools/z83_body.html."""
import re, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
shell = (ROOT / "about.html").read_text(encoding="utf-8")
body = (ROOT / "tools" / "z83_body.html").read_text(encoding="utf-8")

TITLE = "Z83 Form Filler: Fill In the Official Z83 Online, Free | OnboardingSA"
DESC = ("Fill in the official government Z83 application form online and download it as a ready, signed PDF. "
        "Free, private and saved on your device for your next application.")
URL = "https://www.onboardingsa.co.za/z83.html"

CSS = """
.z83 [hidden]{display:none!important}
.z83 fieldset{border:0;margin:40px 0 0;padding:0;min-width:0}
.z83 legend{display:block;width:100%;font-family:Poppins;font-weight:600;color:var(--navy);font-size:20px;padding:0 0 8px;margin:0 0 14px;border-bottom:2px solid var(--navy)}
.z83 legend span{display:inline-block;min-width:28px;color:var(--gold)}
.z83 label{display:block;font-size:14.5px;font-weight:500;margin:0 0 14px}
.z83 label em,.z83 .q em{font-weight:400;color:var(--muted);font-style:normal}
.z83 input:not([type=radio]):not([type=checkbox]),.z83 select,.z83 textarea{display:block;width:100%;margin-top:5px;font:inherit;font-weight:400;font-size:16px;
  color:var(--text);background:#fff;border:1px solid #C9D2E0;border-radius:8px;padding:10px 12px}
.z83 input:focus,.z83 select:focus,.z83 textarea:focus{outline:2px solid var(--navy-700);outline-offset:0;border-color:var(--navy-700)}
.z83 .hint{color:var(--muted);font-size:14.5px;margin:0 0 14px}
.z83 .row2{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}
.z83 .radio{margin:0 0 16px;font-size:14.5px}
.z83 .radio .q{display:block;font-weight:500;margin-bottom:6px}
.z83 .radio label{display:inline-flex;align-items:center;gap:7px;font-weight:400;margin:0 20px 6px 0;font-size:15px;cursor:pointer}
.z83 .radio input{width:19px;height:19px;accent-color:var(--navy);margin:0}
.z83 .yn{border-bottom:1px solid var(--line);padding-bottom:10px}
.z83 .yn .opts{display:block}
.z83 .radio label.det{display:block;font-weight:500;margin:8px 0 4px;font-size:14.5px}
.z83 .rowset{display:grid;grid-template-columns:22px 1fr 1fr auto auto;gap:0 12px;align-items:end;border-bottom:1px solid var(--line);margin-bottom:12px}
.z83 #langs .rowset,.z83 #quals .rowset,.z83 #refs .rowset{grid-template-columns:22px 2fr 2fr 1fr}
.z83 #jobs .rowset{grid-template-columns:22px 1fr 1fr 110px 110px 1fr}
.z83 .rn{font-family:Poppins;font-weight:600;color:var(--muted);padding-bottom:26px}
.z83 small{display:block;font-weight:400;font-size:13px;margin-top:4px;color:var(--muted)}
.z83 small.ok{color:#1E7B45}.z83 small.bad{color:#B42318}
.z83 .sigwrap{margin:0 0 14px}
.z83 #sig{display:block;width:100%;max-width:520px;aspect-ratio:900/260;background:#fff;border:1px solid #C9D2E0;border-radius:8px;touch-action:none;cursor:crosshair}
.z83 .check{display:flex;gap:10px;align-items:flex-start;font-weight:400}
.z83 .check input{width:20px;height:20px;flex:none;margin-top:2px;accent-color:var(--navy)}
.z83 .actions{display:flex;gap:12px;flex-wrap:wrap;margin:26px 0 10px}
.z83 .btn{font-family:Poppins;font-weight:600;font-size:16px;background:var(--navy);color:#fff;border:0;border-radius:10px;padding:14px 24px;cursor:pointer}
.z83 .btn:hover{background:var(--navy-700)}.z83 .btn:disabled{opacity:.6;cursor:wait}
.z83 .btn.ghost{background:#fff;color:var(--navy);border:1px solid var(--navy)}
.z83 .link{background:none;border:0;padding:0;font:inherit;color:var(--navy);font-weight:600;text-decoration:underline;cursor:pointer}
.z83 .add{display:block;margin:0 0 18px}
.z83 .small{font-size:13.5px;color:var(--muted)}
.z83 .z-facts{list-style:none;padding:0;margin:26px 0 0}
.z83 .z-facts li{margin:0 0 8px;font-size:15px}
.z83 .z-note,.z83 .z-warn{border-left:4px solid var(--gold);padding:4px 0 4px 14px;margin:20px 0 0;font-size:15px}
.z83 .z-warn{border-color:#B42318}
.z83 details{border-bottom:1px solid var(--line);padding:12px 0}
.z83 summary{font-weight:600;cursor:pointer;color:var(--navy)}
.z83 details p{margin:10px 0 0;color:var(--text)}
@media(max-width:640px){.z83 .row2{grid-template-columns:1fr}
  .z83 .rowset,.z83 #langs .rowset,.z83 #quals .rowset,.z83 #refs .rowset,.z83 #jobs .rowset{grid-template-columns:1fr 1fr}
  .z83 .rowset .rn{grid-column:1/-1;padding:4px 0}
  .z83 .rowset label:not(.s){grid-column:1/-1}}
"""

ADS = ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5134977183220630" '
       'crossorigin="anonymous"></script>')

LD = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebApplication","name":"Z83 Form Filler",'
      '"url":"' + URL + '","applicationCategory":"BusinessApplication","operatingSystem":"Any","isAccessibleForFree":true,'
      '"offers":{"@type":"Offer","price":"0","priceCurrency":"ZAR"},'
      '"publisher":{"@type":"Organization","name":"OnboardingSA","url":"https://www.onboardingsa.co.za/"}}</script>')

html = shell
html = re.sub(r"<title>.*?</title>", "<title>" + TITLE + "</title>", html, count=1, flags=re.S)
html = re.sub(r'<meta name="description"[^>]*>', '<meta name="description" content="' + DESC + '">', html, count=1)
html = re.sub(r'<link rel="canonical"[^>]*>\n?', "", html)
html = html.replace("</style>", CSS + "</style>\n" + '<link rel="canonical" href="' + URL + '">\n' + LD + "\n" + ADS, 1)
start = html.index("</header>") + len("</header>")
end = html.index('<footer class="site">')
html = html[:start] + "\n\n" + body.strip() + "\n\n" + html[end:]
html = html.replace('<script type="module" src="acct.js"></script>',
                    '<script src="js/pdf-lib.min.js" defer></script>\n<script src="js/z83-fill.js" defer></script>\n'
                    '<script src="js/z83-page.js" defer></script>\n<script type="module" src="acct.js"></script>', 1)
assert "—" not in html and "–" not in html, "dash found"
(ROOT / "z83.html").write_text(html, encoding="utf-8")
print("z83.html", len(html))
