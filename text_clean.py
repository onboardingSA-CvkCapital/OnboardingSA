#!/usr/bin/env python3
"""
text_clean.py  -  OnboardingSA

Last cleaning pass on every job before the site is built (called from build_json.py,
after privacy_clean). It fixes problems found by reading the published pages:

  * officers' names and their phone numbers (ENQUIRIES / FOR ATTENTION / signatures)
  * OCR junk from scanned adverts (stamps, letterheads, bullet glyphs)
  * advert banners and slogans pasted into duties
  * the wrong reference number when one advert lists several posts
  * "e-mailed to: Or hand delivered" left behind when a personal mailbox was removed
  * impossible salaries and closing-date typos

Run on its own to clean a jobs file in place:  python3 text_clean.py jobs.json
"""

import datetime, json, re, sys

TEXT = ("about_role", "responsibilities", "requirements")

# ------------------------------------------------------------------ people

HON = r"(?i:Mr|Mrs|Ms|Miss|Mnr|Mev)"      # not Dr/Prof: "Dr CN Phatudi Hospital", "Dr AB Xuma Building" are places
INITIALS = r"(?:[A-Z]{1,3}(?:[./]\s*|\s+))+"
SURNAME = r"(?:[A-Z][a-z'\u2019\-]{2,}|[A-Z]{3,})\b"
# "Mrs. M.C Maqutu", "Mr Z.M Zulu", "MRS/V.T/ VILAKAZI", "Mr T.I MKWENA"
PERSON = re.compile(r"\b" + HON + r"\b\.?\s*/?\s*(?:" + INITIALS + r")" + SURNAME)
# "ATTENTION : BF Masondo", "FOR ATTENTION Mr Z.M Zulu", "For attention: Ms N Dlamini"
ATTN_PERSON = re.compile(r"\(?\s*(?i:(?:FOR\s+(?:THE\s+)?)?ATTENTION(?:\s+(?:TO|OF))?)\s*:?\s*(?:" + HON + r"\.?\s*)?"
                         + INITIALS + SURNAME + r"\)?")
ROLE_WORDS = re.compile(r"director|manager|officer|hrm|human|recruit|section|department|unit|office|registry|"
                        r"assistant|deputy|chief|head|clerk|admin", re.I)
# "ENQUIRIES Mrs. M.C Maqutu (039) 624 1545" up to the next heading
ENQUIRIES = re.compile(r"(?:\b(?:ENQU?IR(?:IES|Y)|ENQURIES)\b\s*[:\-]?|\b(?:Enquir(?:ies|y)|Contact\s+person)\s*[:\-])"
                       r".*?(?=\b(?:APPLICATIONS?|Applications?\s+(?:must|should|can|are)|CLOSING\s+DATE|FOR\s+ATTENTION|NOTE|NB|Hand\s+deliver|Courier)\b|\n|$)",
                       re.S)   # the heading only, never "handle enquiries" in a duty
NAME_LIKE = re.compile(r"\b[A-Z]{1,3}\.?\s*[A-Z]?\.?\s+[A-Z][a-z]{2,}|\b[A-Z][a-z]{2,}\s+[A-Z]{1,3}\b")
# personal mailboxes (firstname.surname@...) are an officer's own address
PERSONAL_MAIL = re.compile(r"\b[A-Za-z]+[._][A-Za-z]+@[\w.-]+\.\w+")
OFFICIAL_BOX = re.compile(r"appoint|recruit|vacanc|career|job|applica|hr\b|human|post|employ|admin|info|enquir", re.I)
RESIDUE = re.compile(r"(?:\s*(?:Tel(?:ephone)?|Cell|Fax)\.?\s*(?:No)?\.?\s*:?\s*(?:Ext\.?\s*\d*)?\s*(?:/|or|and|,)?)+(?=\s*(?:$|\n|[A-Z(]))")
EMPTY_LABEL = re.compile(r"\b(?:Contact\s+person|Enquir(?:ies|y)|ENQU?I?RI?ES)\s*[:\-]?\s*(?:at\s+)?(?=$|\n|[A-Z][a-z]+\s+(?:to|deliver)|\(|Hand|(?i:applications?|closing))", re.M)
PHONE = re.compile(r"\(?\b0\d{2}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}\b(?:\s*/\s*\(?0?\d{2,3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4})*")
# OCR of a signature block, uppercase only: "CHIEF EXECUTIVE OFFICER MRS/V.T/ VILAKAZI", "CHIE IVE OFFICER", "H ECUTIVE OFFICER"
SIGNATURE = re.compile(r"(?:\bACTING\s+)?(?:\bCHI[A-Z]*\s+|\bH\s+)?(?:\bEX[A-Z]*\s+)?\b[A-Z]*IVE\s+OFFICER\b(?P<rest>.*)$", re.M)
ADDRESS = re.compile(r"private\s+bag|p\.?\s?o\.?\s+box|\bbag\b|street|road|avenue|\b\d{4}\b", re.I)
SIGNED = re.compile(r"\bOriginal\s+(?:copy\s+)?signed(?:\s+by(?:\s+(?:the\s+)?(?:CEO|Chief Executive Officer))?)?\s*:?\s*|\bSIGNED\s+COPY\b", re.I)


def _signature(m):
    return m.group(0) if ADDRESS.search(m.group("rest")) else ""


def _attn(m):
    name = m.group(0)
    return name if ROLE_WORDS.search(name.split(":")[-1]) else ""


def _enq(m):
    seg = m.group(0)
    return "" if (PERSON.search(seg) or PHONE.search(seg) or NAME_LIKE.search(seg.split(":", 1)[-1])) else seg


def _mail(m):
    box = m.group(0).split("@")[0]
    return m.group(0) if OFFICIAL_BOX.search(box) else ""


def strip_people(t):
    t = ENQUIRIES.sub(_enq, t)
    t = PERSONAL_MAIL.sub(_mail, t)
    t = SIGNED.sub("", t)
    t = SIGNATURE.sub(_signature, t)
    t = ATTN_PERSON.sub(_attn, t)
    if PERSON.search(t):
        t = PERSON.sub("", t)
        t = PHONE.sub("", t)            # a landline next to a named officer is that officer's line
        t = RESIDUE.sub("", t)
    t = EMPTY_LABEL.sub("", t)
    return t


# ------------------------------------------------------------------ OCR junk

GLYPHS = re.compile(r"[\uf0b7\uf0a7\uf0d8\uf076]\s*")      # private-use bullets that render as boxes
BULLETS = re.compile(r"[\u25aa\u25cf\u2022\u00a2\u20ac\u00a5\u00ab\u2018\u201c]\s*|\s*>+\u00bb?\s*(?=[A-Z0-9])|\s*\u00bb\s*(?=[A-Z])"
                     r"|(?<=[A-Za-z.;:)%])\s+[eEY¢]\s+(?=[A-Z])|^\s*[eEY¢]\s+(?=[A-Z][a-z])", re.M)
BANNER = re.compile(r"^.*\bADVERT\s+FOR\b.*\bREF\b.*$|^.*\b(?:ASIBE\s+HEALTHY|GROWING\s+KWAZULU[- ]NATAL\s+TOGETHER)\b.*$"
                    r"|^.*\bKWAZULU[- ]NATAL\s+PROVINCE\b.{0,40}\bHEALTH\b.*$|^.*\bREPUBLIC\s+OF\s+SOUTH\s+AFRICA\b.*$", re.I | re.M)
WORD = re.compile(r"[A-Za-z]{2,}")
COMMON = set("""a an and or of to in on for with the as at by be is are must will from that this all any per
not no other than which who has have their its into within under after before during including such
ability knowledge skills experience nursing nurse patient patients health care hospital clinic management
staff service services quality registration current proof certificate degree diploma grade matric years
year post basic professional council south african sanc hpcsa act policies procedures report reports
plan plans programme programmes provide ensure manage maintain support implement monitor develop""".split())


def _junk(line):
    """True for a line that is mostly OCR noise (stamps, letterheads)."""
    s = line.strip()
    if len(s) <= 2:
        return True
    if len(s) < 4:
        return False
    words = WORD.findall(s)
    if not words:
        return not re.fullmatch(r"[\d\s.,/()-]+", s)       # "1994" from a wrapped Act name is not junk
    sym = sum(1 for c in s if not (c.isalnum() or c.isspace() or c in ".,;:()/'&-%"))
    if sym / len(s) > 0.12:
        return True
    short = sum(1 for w in words if len(w) <= 2 and not w.isupper() and w.lower() not in COMMON)
    return len(words) >= 4 and short / len(words) > 0.45


def strip_ocr(t):
    t = BULLETS.sub("\n", t)
    t = BANNER.sub("", t)
    lines = []
    for l in t.split("\n"):
        l = re.sub(r"^[^A-Za-z0-9(]+(?=[A-Za-z0-9(])", "", l)           # ". ' 7 .% Ensure ..." -> "Ensure ..."
        l = re.sub(r"^\d{1,2}\s*\.?%?\s+(?=[A-Z][a-z])", "", l)
        l = re.sub(r"\s+[~|]\s+", " ", l)
        l = re.sub(r"(?<=[.;])(?:\s*[.;])+\s*$", "", l)
        if not _junk(l):
            lines.append(l)
    return "\n".join(lines)


# ------------------------------------------------------------------ how to apply

SHORT_OK = {"a", "an", "and", "or", "of", "to", "at", "by", "in", "on", "the", "for", "via", "no", "box", "bag",
            "po", "cv", "hr", "hrm", "x", "&", "-", "rd", "st", "dr", "ave", "mr", "use", "new", "per", "is", "be", "can"}


def _junk_tok(t):
    w = t.strip(".,;:()'\u2019")
    if not w:
        return t not in ("-", "&")
    if re.search(r"[^A-Za-z0-9.,:;()'\u2019&/@\-_]", t):
        return True
    if w.isdigit():
        return len(w) == 1
    if re.fullmatch(r"\d+[a-z]+|[a-z]+\d+", w) and len(w) <= 3:
        return True
    if len(w) == 1:
        return w not in "xXaA&"
    return len(w) <= 3 and w.islower() and w not in SHORT_OK


def trim_junk(line):
    """Cut the OCR tail of a stamp or signature off an address line, and drop doubled words."""
    out = []
    for t in line.split():
        if out and t == out[-1] and (t.isdigit() or t[:1].isupper()) and t.lower() not in SHORT_OK:
            continue                                     # "Newcastle Newcastle", "2940 2940"
        out.append(t)
    keep = []
    for seg in re.split(r"\s+(?:\||~~+)\s*", " ".join(out)):   # pieces split at "|" or "~~"
        w = seg.split()
        if w and keep and sum(map(_junk_tok, w)) / len(w) >= 0.5:
            break
        keep.append(seg)
    w = " ".join(keep).split()
    for i in range(4, len(w)):
        rest = w[i:]
        if _junk_tok(w[i]) and sum(map(_junk_tok, rest)) / len(rest) >= 0.4:
            w = w[:i]
            break
    while len(w) > 4 and _junk_tok(w[-1]):
        w.pop()
    s = " ".join(w)
    if s.count(")") > s.count("("):
        s = re.sub(r"\)(?=[^)]*$)", "", s)
    return s


APPLY_SENT = re.compile(r"Applications?\s+(?:should|must|can|may|are\s+to)\s+be\s+(?:posted|forwarded|sent|submitted|delivered|hand[- ]delivered|e-?mailed)"
                        r"[^.\n]{10,260}?\b\d{4}\b")


def unscramble_apply(j):
    """Two-column scans interleave the address ("Shepstone Hospital, ... FOR Applications should be posted to: ..., Port").
    When the advert text holds the same sentence in order, use that one."""
    about = j.get("about_role") or ""
    m = re.search(r"^How to apply:\s*(.*)$", about, re.M)
    if not m:
        return
    line = m.group(1)
    body = (j.get("requirements") or "") + "\n" + (j.get("responsibilities") or "")
    c = APPLY_SENT.search(body)
    if not c:
        return
    cand = re.sub(r"\s+", " ", c.group(0)).strip()
    lw = set(re.findall(r"[a-z0-9]{3,}", line.lower()))
    cw = set(re.findall(r"[a-z0-9]{3,}", cand.lower()))
    if lw and len(lw - cw) <= 2 and cand.lower() not in line.lower():
        j["about_role"] = about.replace(m.group(0), "How to apply: " + cand)


def fix_apply(t, scanned=False):
    # "ALL APPLICATIONS SHOULD BE EMAILED TO : or Hand delivered to" -> mailbox was personal and removed
    t = re.sub(r"(?:all\s+)?applications?\s+(?:should|can|must|may)\s+be\s+e-?mailed\s+(?:to|at)\s*:?\s*(?:or\s+)?(?=(?:hand|application|or\b)|$)",
               "", t, flags=re.I)
    t = re.sub(r"\b(?:E-?mail(?:ed)?\s+to|Email)\s*:\s*(?=OR\b|Or\b|$)", "", t)
    t = re.sub(r"\s+or\s+e-?mail\s+to\s*(?=[(,.]|$)", " ", t, flags=re.I | re.M)       # its personal mailbox was removed
    t = re.sub(r"\bforwarded\s+to\s*:\s*OR\s+", "forwarded or ", t, flags=re.I)
    t = re.sub(r"\b(APPLICATIONS|CLOSING DATE)\s+(?=(?i:\1))", "", t)
    t = re.sub(r"(?:\s+(?:OR|Or|or|AND|and|\|))+\s*$", "", t, flags=re.M)        # dangling "... Kwamashu Or"
    t = re.sub(r"^(How to apply:\s*)(?:APPLICATIONS?|for this post should be submitted at:)\s*(?:OR|FOR)?\s*", r"\1", t, flags=re.M)
    if scanned:
        t = re.sub(r"^(How to apply:.*)$", lambda m: trim_junk(m.group(1)), t, flags=re.M)
    t = re.sub(r"(?:\s+(?:OR|Or|or|AND|and|\||Attention to|For attention))+\s*$", "", t, flags=re.M)
    return t


# ------------------------------------------------------------------ several posts in one advert

REF_PAIR = re.compile(r"(?:ADVERT\s+FOR\s+|,\s*|\bAND\s+)([A-Z][A-Z /&():\-]{3,90}?)\s*(?:X\s*\d+\s*-?\s*)?REF(?:ERENCE)?\s*(?:NO|NUMBER)?\.?\s*:?\s*"
                      r"([A-Z]{2,8}\s?\d{1,3}\s?/\s?\d{4})")


def _words(s):
    return {w for w in re.findall(r"[a-z]{3,}", (s or "").lower()) if w not in ("and", "the", "for", "grade", "nurse")}


def fix_reference(j):
    blob = " ".join(j.get(k, "") or "" for k in TEXT)
    pairs = REF_PAIR.findall(blob.replace("\n", " "))
    if len(pairs) < 2:
        return
    title = _words(j.get("job_title"))
    best = max(pairs, key=lambda p: len(_words(p[0]) & title) / (len(_words(p[0])) or 1))
    if not _words(best[0]) & title:
        return
    right = re.sub(r"\s+", " ", best[1]).strip()
    about = j.get("about_role", "")
    m = re.search(r"Reference number to quote:\s*(.+)", about)
    if m and re.sub(r"\W", "", right).lower() not in re.sub(r"\W", "", m.group(1)).lower():
        j["about_role"] = about.replace(m.group(0), "Reference number to quote: " + right)


# ------------------------------------------------------------------ numbers

def fix_salary(j):
    sal = j.get("salary", "") or ""
    nums = [int(n.replace(",", "").replace(" ", "")) for n in re.findall(r"R\s?(\d{1,3}(?:[ ,]\d{3})+)", sal)]
    if nums and max(nums) > 3_500_000:           # no public-service post pays this; it is a misread figure
        j["salary"] = "See the official advert"
        j["about_role"] = re.sub(r",\s*paying\s+R[\d, ]+(?:\s*a\s*year)?(?=\.)", "", j.get("about_role", ""))


def fix_closing(j):
    c = j.get("closing_date", "") or ""
    try:
        d = datetime.date.fromisoformat(c)
    except ValueError:
        return
    today = datetime.date.today()
    if (d - today).days > 300:                   # "24 December 2027" for a post advertised this month
        prev = d.replace(year=d.year - 1)
        if prev >= today:
            j["closing_date"] = prev.isoformat()
            j["about_role"] = (j.get("about_role", "") or "").replace(str(d.year), str(prev.year))


# ------------------------------------------------------------------ titles

def fix_title(j):
    t = j.get("job_title") or ""
    o = t
    for _ in range(3):                                        # FNB: "OBR(TALENTPOOL - ALL REGIONS External ) ( (Open)"
        t = re.sub(r"\s*\((?:[^()]*\bTALENT\s?POOL\b[^()]*)\)|\s*\(\s*\(Open\)|\s*\(Open\)", "", t, flags=re.I)
        t = re.sub(r"\s*\(\s*\)|\s*\(\s*$", "", t)
    t = re.sub(r"\s+OBR\s*$", "", t)
    t = t + ")" * (t.count("(") - t.count(")"))               # "Grade1 (uThukela Health District (Various"
    t = re.sub(r"(?<!\[)\]\s*$", "", t) if t.count("]") > t.count("[") else t
    t = re.sub(r"\s+(?:with|and|of|for|in|&|-)\s*$", "", t, flags=re.I)   # "Professional Nurse General with"
    if re.fullmatch(r"Medical Specialists?(?:\s*(?:Grade|Gr)\.?\s*[\d,&\s/and-]+)?", t, re.I):
        m = re.search(r"Medical Specialist in ([A-Z][a-z]+(?:\s+(?:and\s+|&\s+)?[A-Z][a-z]+){0,3})", j.get("requirements") or "")
        if m:
            t = f"{t} ({m.group(1)})"
    if t != o:
        j["job_title"] = t.strip()


# ------------------------------------------------------------------ category

FALSE_CATEGORY = {                     # category given by a keyword that means something else in this title
    "IT": re.compile(r"\bnetwork\b(?! (?:admin|engineer|specialist|technician|support|security|controller|analyst))", re.I),
    "Security": re.compile(r"\btraffic\b(?! (?:officer|warden|police|law|control))", re.I),
    "Social Services": re.compile(r"\b(?:credit|debt)\s+rehabilitation", re.I),
}


def fix_category(j):
    cat, title = j.get("category") or "", j.get("job_title") or ""
    pat = FALSE_CATEGORY.get(cat)
    if not pat or not pat.search(title):
        return
    from scrape_dpsa import guess_category
    new = guess_category(title, j.get("employer", ""))
    if new == "Government" and not re.match(r"department|office|national|provincial", j.get("employer", ""), re.I):
        new = {"Social Services": "Finance"}.get(cat, "Other")
    if new != cat:
        j["category"] = new


# ------------------------------------------------------------------ main

def tidy(t):
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


JOIN_AFTER = re.compile(r"\b(?:of|and|or|the|in|on|for|to|with|public|private|national|provincial|sector|policies)$", re.I)


def join_fragments(t):
    """Rejoin list items that a comma split broke apart ("Knowledge of public" / "Scholar" / "Rural transport")
    and abbreviations split at their full stop ("Financial Management/B." / "Com in Accounting")."""
    out, joined = [], False
    for l in t.split("\n"):
        s = l.strip()
        if out and s:
            prev = out[-1].rstrip()
            if joined and len(s.split()) <= 4 and not prev.endswith((".", ":")) and not s.endswith(":"):
                out[-1] = prev + ", " + (s[0].lower() + s[1:] if not s[:2].isupper() else s)
                continue
            joined = False
            if re.search(r"(?:^|[\s/])[A-Z]\.$", prev) and re.match(r"(?:Com|Tech|Sc|Admin|Ed|Cur|Soc|Proc|Juris|A\b)", s):
                out[-1] = prev + s
                continue
            if JOIN_AFTER.search(prev) and not prev.endswith((".", ":")) and len(s.split()) <= 4:
                out[-1] = prev + ", " + (s[0].lower() + s[1:] if not s[:2].isupper() else s)
                joined = True
                continue
            if re.match(r"\d{4}\s*:", s) and not prev.endswith((".", ":")):
                out[-1] = prev + " " + s
                continue
        out.append(l)
    return "\n".join(out)


def _same(a, b):
    """Equal apart from spaces and blank lines (line breaks still count: they split items on the page)."""
    n = lambda x: "\n".join(l.strip() for l in re.sub(r"[ \t]+", " ", x).split("\n") if l.strip())
    return n(a) == n(b)


def clean_job(j):
    fix_title(j)
    scanned = "kznhealth" in (j.get("source_url") or "")      # PDFs read with OCR
    if scanned:
        unscramble_apply(j)
    fix_reference(j)
    for k in TEXT:
        v = j.get(k)
        if isinstance(v, str) and v:
            new = strip_people(v)
            new = GLYPHS.sub("\n", new)
            if scanned:
                new = strip_ocr(new)
            if k == "about_role":
                new = fix_apply(new, scanned)
            else:
                new = join_fragments(new)
            new = tidy(new)
            if not _same(new, v):          # only real changes: whitespace alone would void the written post
                j[k] = new
    fix_salary(j)
    fix_closing(j)
    fix_category(j)
    return j


if __name__ == "__main__":
    for p in sys.argv[1:] or ["jobs.json"]:
        data = json.load(open(p, encoding="utf-8"))
        data = [clean_job(j) for j in data]
        json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(f"{p}: cleaned {len(data)} jobs", file=sys.stderr)
