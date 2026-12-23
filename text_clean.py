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
# "Ms Fikile Kwape": an honorific (exact case, so not "MS Word") and a full name with no initials
FULL_PERSON = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mnr|Mev)\.?\s+(?!(?:Word|Excel|Office|Outlook|PowerPoint|Power|Teams|Project|"
                         r"Access|Visio|Windows|Exell|Dynamics|SharePoint|Sharepoint)\b)[A-Z][a-z]+(?:\s+[A-Z][a-z'\u2019\-]{2,})\b")
ENQUIRIES = re.compile(r"(?:\b(?:ENQU?IR(?:IES|Y)|ENQURIES)\b\s*[:\-]?|\b(?:Enquir(?:ies|y)|Contact\s+person)\s*[:\-]|"
                       r"\b(?:For\s+)?(?:application\s+)?[Ee]nquiries\s+contact\s*:)"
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
    return "" if (PERSON.search(seg) or FULL_PERSON.search(seg) or PHONE.search(seg)
                  or NAME_LIKE.search(seg.split(":", 1)[-1])) else seg


def _mail(m):
    box = m.group(0).split("@")[0]
    return m.group(0) if OFFICIAL_BOX.search(box) else ""


def strip_people(t):
    t = ENQUIRIES.sub(_enq, t)
    t = PERSONAL_MAIL.sub(_mail, t)
    t = SIGNED.sub("", t)
    t = SIGNATURE.sub(_signature, t)
    t = ATTN_PERSON.sub(_attn, t)
    if PERSON.search(t) or FULL_PERSON.search(t):
        t = FULL_PERSON.sub("", PERSON.sub("", t))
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


APP_ENQ = re.compile(r"\s*(?:For\s+)?(?:application\s+)?enquiries\s+contact\s*:\s*[^\n]*?Tel\.?\s*No\.?\s*:?\s*\(?0\d{2}\)?[\s-]?\d{3}[\s-]?\d{4}\.?", re.I)


CENTRE_CONTACT = re.compile(r"(\b[A-Z][\w ]{2,40}?:)((?:[^.:]|\b(?:Mr|Ms|Mrs|Miss)\.|\b[A-Z]\.|Enquiries\.)*?"
                            r"(?::(?:[^.:]|\b(?:Mr|Ms|Mrs|Miss)\.|\b[A-Z]\.)*?)?)\s*(?=Hand[ -]deliver)")


def _centre(m):
    """'Nelson Mandela District: / / : / 1232 / 1230 Hand deliver to': what is left of named officers and their
    lines between a centre and its address goes; 'Head Office: Qonce Hand deliver to' stays."""
    body = m.group(2)
    if re.search(r"private\s+bag|p\.?\s?o\.?\s+box|\bbox\b|\bstreet\b|\broad\b|\bavenue\b|,\s*\d{4}\b", body, re.I):
        return m.group(0)                                   # a postal address, not a contact
    if re.search(r"Enquir|Attention|Tel\b|\bM(?:r|s|rs|iss)\b\.?|/\s*\d|\d\s*/|(?:^|\s)/(?=\s|$)", body):
        keep = re.match(r"\s*([A-Z][a-z]+)(?=\s+(?:Enquir|Attention))", body)       # "Qonce Enquiries ..."
        return m.group(1) + (" " + keep.group(1) if keep else "") + " "
    return m.group(0)


def fix_apply(t, scanned=False):
    # "For application enquiries contact: Vanessa Cox Tel No: (010) 593 1998": a person and a direct line
    t = APP_ENQ.sub("", t)
    # "All General enquiries should be directed to Mesdames, Kotze Elizba, ... & Mr. Nduli J.S. @ (015) 298 7000.": named officers
    t = re.sub(r"\s*(?:All\s+)?(?:General\s+)?[Ee]nquiries\s+(?:should|must|may|can)\s+be\s+(?:directed|addressed)\s+to\b[^\n]*?"
               r"(?:@\s*)?\(?0\d{2}\)?[\s-]?\d{3}[\s-]?\d{4}\.?", "", t)
    t = re.sub(r"\s*(?:All\s+)?(?:General\s+)?[Ee]nquiries\s+(?:should|must|may|can)\s+be\s+(?:directed|addressed)\s+to\s+"
               r"(?:Mesdames|Messrs|M(?:r|s|rs)\.?\s)[^\n]*?(?=$|\n)", "", t)
    t = re.sub(r"^How to apply:\s*can (?:also )?be ", "How to apply: Applications can be ", t, flags=re.M)   # sentence lost its start
    t = re.sub(r"(?:Applications\s+)?can also be emailed to this address:\s*E-?\s?Recruitment Email:\s*", "email ", t)
    t = re.sub(r"(?<=, )REFERENCE NUMBER:\s*", "", t)
    if re.search(r"Hand[ -]deliver", t):
        t = "\n".join(CENTRE_CONTACT.sub(_centre, l) if l.startswith("How to apply") else l for l in t.split("\n"))
        t = re.sub(r"(?<=\.)\s\(\d{2,3}\)\s(?=[A-Z])", " ", t)            # "Komani Hospital. (07) Joe Gqabi"
    t = re.sub(r"\s*For application enquiries contact:\s*(?=Reference)", "\n", t)
    t = re.sub(r"\s*For application enquiries contact:\s*$", "", t, flags=re.M)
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


def fix_ref_missing_multi(j):
    """A post advertised at several centres lost its per-centre reference numbers: say where to find them."""
    about = j.get("about_role") or ""
    if re.search(r"^Reference numbers? to quote:", about, re.M):
        return
    if not (j.get("location") or "").strip() and re.search(r"^[^\n]*\bhiring \d+ ", about) and \
            not re.search(r"relevant Cent(?:er|re)s", about):
        line = "Centres: the official advert lists where each post is based."
        if line in about:
            return
        new = re.sub(r"^(How to apply:.*)$", lambda m: m.group(1) + "\n" + line, about, count=1, flags=re.M)
        j["about_role"] = new if new != about else re.sub(r"^([^\n]*)", lambda m: m.group(1) + "\n" + line, about, count=1)
        return
    if not (j.get("location") or "").strip() and re.search(r"relevant Cent(?:er|re)s", about):
        line = "Centre and reference number: not stated in the circular text. Copy them from the official advert."
        if line in about:
            return
        new = re.sub(r"^(How to apply:.*)$", lambda m: m.group(1) + "\n" + line, about, count=1, flags=re.M)
        j["about_role"] = new if new != about else about.rstrip() + "\n" + line
        return
    if ";" not in (j.get("location") or ""):
        return
    if not re.search(r"Hand[ -]deliver|post(?:ed)? to|e-?mail|forwarded|Private Bag", about, re.I):
        return
    line = "Reference numbers to quote: each centre has its own number. Copy it from the official advert."
    if line in about:
        return
    new = re.sub(r"^(How to apply:.*)$", lambda m: m.group(1) + "\n" + line, about, count=1, flags=re.M)
    j["about_role"] = new if new != about else about.rstrip() + "\n" + line


def fix_duties_in_requirements(j):
    """'... prescripts. DUTIES Coordinate and implement employee performance management ...' in the requirements:
    the duties go to the duties list."""
    req = j.get("requirements") or ""
    m = re.search(r"(?:^|\n|\.\s)\s*(?:DUTIES|KEY RESPONSIBILITIES|RESPONSIBILITIES)\s*[:,]?\s*(?:Key result areas?/outputs?\s*:\s*)?(?=[A-Z])", req)
    if not m:
        return
    duties = req[m.end():].strip()
    j["requirements"] = req[:m.start() + (1 if req[m.start()] == "." else 0)].strip()
    if not (j.get("responsibilities") or "").strip():
        j["responsibilities"] = duties


def fix_ref_repeat(j):
    """'Reference number to quote: 0121 0121' -> '0121'."""
    about = j.get("about_role") or ""
    m = re.search(r"^(Reference numbers? to quote:\s*)(.+)$", about, re.M)
    if m:
        toks = m.group(2).split()
        half = len(toks) // 2
        if half and len(toks) % 2 == 0 and toks[:half] == toks[half:]:
            j["about_role"] = about.replace(m.group(0), m.group(1) + " ".join(toks[:half]), 1)


def fix_ref_without_number(j):
    """A reference that lost its number ("DEDAT", "LDARD", "RECRUIT") would be quoted wrong: say where to find it."""
    about = j.get("about_role") or ""
    m = re.search(r"^Reference number to quote:\s*(.+)$", about, re.M)
    if m and re.fullmatch(r"[A-Z][a-z]+(?:-[A-Z][a-z]+)+", m.group(1).strip()):
        return                                             # "Wage-Admin" is a whole reference, not one cut short
    mm = re.fullmatch(r"([A-Z]{4,})\s+\d{1,2}|([A-Z]{3}:)\s*\d{1,2}|(OTP:? ?\d{1,2}/\d{2}|[A-Z]{2,}:? ?[\d/]*\d(?=/$))/?",
                      m.group(1).strip()) if m else None   # "OTP: 11", "OTP: 11/26", "OTP: 11/" were cut short
    if not mm and m:                                       # "NWP/OOP/2026/": the number after the last slash is missing
        mm = re.fullmatch(r"((?:[A-Z]{2,}/)+20\d\d)/", m.group(1).strip())
    if mm:                                                 # "DARDEA 18": cut before "/12/26"
        j["about_role"] = about.replace(m.group(0), "Reference number to quote: copy it from the official advert "
                                        f"(it starts with {(mm.group(1) or mm.group(2) or mm.group(3)).rstrip(':')}).")
        return
    if m and not re.search(r"\d", m.group(1)):
        word = m.group(1).split()[0].strip("/- ")
        if word.lower() == "copy":                       # already rewritten on an earlier run
            mm = re.search(r"\(it starts with ([^)]+)\)", m.group(1))
            word = mm.group(1) if mm and mm.group(1) != "copy" else ""
        # NPA: the ref is the mailbox name ("Recruit2026441@npa.gov.za" = RECRUIT 2026/441)
        boxes = set(re.findall(r"\b([A-Za-z]+)(20\d\d)(\d{2,4})@", about))
        if word and len(boxes) == 1:
            w, y, n = boxes.pop()
            if w.lower() == word.lower():
                j["about_role"] = about.replace(m.group(0), f"Reference number to quote: {w.upper()} {y}/{n}")
                return
        if m.group(1).startswith("copy it from"):
            if word:
                return
            j["about_role"] = about.replace(m.group(0), "Reference number to quote: copy it from the official advert.")
            return
        start = re.sub(r"[\s/\-]+$", "", m.group(1).split()[0])
        j["about_role"] = about.replace(m.group(0), "Reference number to quote: copy it from the official advert"
                                        + (f" (it starts with {start})" if start else "") + ".")


# ------------------------------------------------------------------ numbers

def fix_salary(j):
    sal = j.get("salary", "") or ""
    nums = [int(n.replace(",", "").replace(" ", "")) for n in re.findall(r"R\s?(\d{1,3}(?:[ ,]\d{3})+)", sal)]
    if nums and max(nums) > 3_500_000:           # no public-service post pays this; it is a misread figure
        j["salary"] = "See the official advert"
        j["about_role"] = re.sub(r",\s*paying\s+R[\d, ]+(?:\s*a\s*year)?(?=\.)", "", j.get("about_role", ""))
        return
    about = j.get("about_role", "") or ""
    m = re.fullmatch(r"(R[\d,]+)\s+to\s+(R[\d,]+)(.*)", sal.strip())
    if m and len(nums) == 2 and nums[1] < nums[0]:           # "R1,317,108 to R1,504": the top figure was cut off
        new = m.group(1) + m.group(3)
        j["about_role"] = about.replace(sal.strip(), new, 1)
        j["salary"] = sal = new
        about = j["about_role"]
        nums = nums[:1]
    ml = re.fullmatch(r"(R[\d,]+(?:\s+to\s+R[\d,]+)?)(\s*\(Level \d+\))?", sal.strip())
    if nums and min(nums) >= 60_000 and ml:
        new = ml.group(1) + " a year" + (ml.group(2) or "")    # a public-service package is yearly
        j["salary"] = new
        j["about_role"] = re.sub(re.escape(ml.group(1)) + r"(?!\s*a\s*(?:year|month))", ml.group(1) + " a year", about, count=1)


def fix_salary_line(j):
    """'Market related' on the card while the advert says 'SALARY R280 278 per annum (Level 06)'."""
    about = j.get("about_role") or ""
    m = re.search(r"^SALARY\s*[;:]?\s*R\s?(\d{1,3}(?:[ ,]\d{3})+)\s+per annum(?:\s*\(Level\s*0?(\d+)\))?\.?\s*$\n?", about, re.M)
    mi = re.search(r"\s+SALARY\s*[;:]?\s*R\s?(\d{1,3}(?:[ ,]\d{3})+)(?:\s+to\s+R\s?(\d{1,3}(?:[ ,]\d{3})+))?\s+per annum", about)
    if not m and mi and not (j.get("salary") or "").startswith("R"):     # "... Services SALARY R144 024 to R169 656 per annum, based in"
        f = lambda x: "R" + f"{int(re.sub(r'[ ,]', '', x)):,}"
        amt = f(mi.group(1)) + (f" to {f(mi.group(2))}" if mi.group(2) else "")
        j["salary"] = f"{amt} a year"
        about = about.replace(mi.group(0), "", 1)
        j["about_role"] = re.sub(r"(This is a permanent post)\.", rf"\1, paying {amt} a year.", about, count=1)
        return
    if not m or (j.get("salary") or "").startswith("R"):
        return
    amt = "R" + f"{int(re.sub(r'[ ,]', '', m.group(1))):,}"
    j["salary"] = f"{amt} a year" + (f" (Level {m.group(2)})" if m.group(2) else "")
    about = about.replace(m.group(0), "")
    about = re.sub(r"(This is a permanent post)\.", rf"\1, paying {amt} a year.", about, count=1)
    j["about_role"] = about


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

def fix_summary(j):
    """"Legal Services and Parliamentary Affairs ( in Corporate Services": a bracket left by a cut title."""
    about = j.get("about_role") or ""
    for ab, full in (("Cd", "Chief Directorate"), ("Dir", "Directorate"), ("Sd", "Sub-directorate"), ("Div", "Division")):
        about = re.sub(rf"(?<=\s){ab}:\s*", full + ": ", about)     # DWS units: "Corporate Support Services Cd: ..."
    first0 = about.split("\n", 1)[0]
    def _readv(m):                                     # "(Re-advertisement) Sub Directorate: X" / "(Re-Advertisement Applicants who ...)"
        note, rest = m.group(1).strip(" )"), m.group(2).strip()
        out = "This is a re-advertisement."
        if note:
            out += " " + note[0].upper() + note[1:].rstrip(".") + "."
        unit = re.match(r"(?:Branch|Division|(?:Chief |Sub[- ]?)?Directorate|Unit|Component|Programme)\s*:\s*(.+)$", rest)
        if rest and not (unit and unit.group(1).strip().lower() in first0.lower()):
            out += "\n" + re.sub(r"\s+(?=Purpose:\s)", "\n", rest)
        return out
    about = re.sub(r"(?mi)^\(Re-?\s?advert(?:isement)?\b[ :,-]*([^)\n]*)\)?[ \t]*(.*)$", _readv, about)
    def _count(m):                                     # "(1x POST) Directorate: Office Of the Director General"
        rest = m.group(1).strip()
        unit = re.match(r"(?:Branch|Division|(?:Chief |Sub[- ]?)?Directorate|Unit|Component|Programme)\s*:\s*(.+)$", rest, re.I)
        if not rest or (unit and unit.group(1).strip().lower() in (first0 + " " + (j.get("job_title") or "")).lower()):
            return "\x00"
        return rest
    about = re.sub(r"(?mi)^\(\s*(?:X\s*)?\d+\s*(?:X\s*)?POSTS?\s*\)[ \t]*(.*)$", _count, about).replace("\x00\n", "").replace("\x00", "")
    def _unit(m):                                      # "Sub Directorate: Veterinary Clinical Services" already in the summary
        u = m.group(1).strip().rstrip(".").lower()
        return "\x00" if u in (first0 + " " + (j.get("job_title") or "")).lower() else m.group(0)
    about = re.sub(r"(?m)^(?:Sub[- ]?)?(?:Chief )?(?:Directorate|Division|Component|Unit|Branch)\s*:\s*([^\n]+)$", _unit, about)
    about = about.replace("\x00\n", "").replace("\x00", "")
    if about != (j.get("about_role") or ""):
        j["about_role"] = about
    first = about.split("\n", 1)[0]
    new = re.sub(r"\s+\(\s*(?=in |, based|\.|$)", " ", first)
    new = re.sub(r"(?<=[a-z] )And(?= [A-Z])", "and", new)
    new = re.sub(r"\s+,", ",", new)                                    # "Land Use Planner , based"
    if re.search(r"\s+This is a re-?advertisement(?: of the post)?(?=, based|\.)", new):   # notice caught in the unit
        new = re.sub(r"\s+This is a re-?advertisement(?: of the post)?(?=, based|\.)", "", new)
        about = about.replace(first, first + "\nThis is a re-advertisement.", 1) if "re-advert" not in about.split("\n", 1)[-1].lower() else about
    t = j.get("job_title") or ""
    m = re.search(r"\b(?:hiring|offering) .*?(?<!based) in ([^.]+?)(?=, based in|\. )", new)
    if m and t and m.group(1).strip().lower() in t.lower() and \
            m.group(1).strip().lower() in new.replace(" in " + m.group(1), "", 1).lower() and \
            not re.search(r"internships?,", new.replace(" in " + m.group(1), "", 1)):
        new = new.replace(" in " + m.group(1), "", 1)          # "Marketing and Communication in Marketing and Communication"
    m = re.search(r"\b(?:hiring|offering) .*(?<!based) in ([^.:]+?)(?=, based in|\. )", new)
    if m and t and m.group(1).strip().lower() in t.lower() and new.count(" in ") > 1 and \
            m.group(1).strip().lower() in (new[:m.start(1) - 4] + new[m.end(1):]).lower() and \
            not re.search(r"internships?,", new[:m.start(1) - 4] + new[m.end(1):]):
        new = new[:m.start(1) - 4] + new[m.end(1):]           # "internship in Private Office ...: Communications in Private Office ..."
    new = re.sub(r"(Management: )(Fs|Ec|Nc|Mp|Lp|Nw|Gp|Kzn|Wc)\b", lambda x: x.group(1) + x.group(2).upper(), new)
    new = re.sub(r"\.\.(?=\s|$)", ".", new)
    new = re.sub(r"\b(hiring an?) \d+\s*:\s*", r"\1 ", new)          # "hiring a 1 : Registrar"
    new = re.sub(r"\b(hiring \d+) \d+\s*:\s*", r"\1 ", new)          # "hiring 8 5 : Professional Nurse ... posts"
    new = re.sub(r"\b(internships? in) \d+\s*:\s*", r"\1 ", new)
    new = re.sub(r"is offering an internship in ((?:\w+ ){0,4}Internship)\b", r"is offering a \1", new)   # "an internship in Pharmacist Internship"
    new = re.sub(r"(\bhiring \d+ .*?\b\w{3,}(?:or|er|ist|ant|ent|ian|se|cer|rk))s posts\b", r"\1 posts", new)   # "4 Sport Coordinators posts"
    new = re.sub(r"\bhiring an? ([aeiouAEIOU])", r"hiring an \1", new)
    new = re.sub(r"\bhiring a ([FHLMNRSX][A-Z]{1,5}\b)", r"hiring an \1", new)        # "an HR Registry Clerk"
    new = re.sub(r"\bhiring an (?![FHLMNRSX][A-Z]{1,5}\b)([^aeiouAEIOU\d])", r"hiring a \1", new)
    if new != first:
        j["about_role"] = new + about[len(first):]


def fix_title(j):
    t = j.get("job_title") or ""
    o = t
    for _ in range(3):                                        # FNB: "OBR(TALENTPOOL - ALL REGIONS External ) ( (Open)"
        t = re.sub(r"\s*\((?:[^()]*\bTALENT\s?POOL\b[^()]*)\)|\s*\(\s*\(Open\)|\s*\(Open\)", "", t, flags=re.I)
        t = re.sub(r"\s*\(\s*\)|\s*\(\s*$", "", t)
    t = re.sub(r"\s+OBR\s*$", "", t)
    t = re.sub(r"(?<=[a-z]{3})\.$", "", t.strip())                  # "Management and Development."
    t = t + ")" * (t.count("(") - t.count(")"))               # "Grade1 (uThukela Health District (Various"
    if t.count(")") > t.count("(") and t.endswith(")"):       # "Asset and Inventory Management)"
        t = t[:-1].rstrip()
    t = re.sub(r"(?<!\[)\]\s*$", "", t) if t.count("]") > t.count("[") else t
    t = re.sub(r"\s+(?:with|and|of|for|in|&|-)\s*$", "", t, flags=re.I)   # "Professional Nurse General with"
    if re.fullmatch(r"Medical Specialists?(?:\s*(?:Grade|Gr)\.?\s*[\d,&\s/and-]+)?", t, re.I):
        m = re.search(r"Medical Specialist in ([A-Z][a-z]+(?:\s+(?:and\s+|&\s+)?[A-Z][a-z]+){0,3})", j.get("requirements") or "")
        if m:
            t = f"{t} ({m.group(1)})"
    t = re.sub(r"\b(Opd|Icu|Ems|Phc|Chc|Hiv|Tb|Scm|Ict|Hr|Hrm|Hrd|Mec|Hod|Pic|Dsd|Ohs|Epwp|Ec|Baa|Aea|Ecp|Ect|Cca|Ilс|Prdp|Cdc|Chc|Cwp|Wc|Nc|Dcrs|Npa|Dpp|Cpp|Ocj|Sita|Saps|Fosad|Jcps|Igr|Mpp|Idp|Coid|Coida|Rpl|Emis|Lurits|Sasams|Pmds|Persal|Ltsm|Nsnp|Pn|Pnd|Oda|Aprm)\b", lambda m: m.group(1).upper(), t)
    t = re.sub(r"\s+\(?1 Post\)?$", "", t)                                    # "... Administration 1 Post"
    t = re.sub(r"(?<=\w) /(?=\w)|(?<=\w)/ (?=\w)", "/", t)                          # "Driver /Messenger"
    t = re.sub(r"^((?:Deputy |Chief |Assistant )?Director) (?!General\b|of\b|-)(?=[A-Z])", r"\1: ", t)   # "Deputy Director Risk Based ..."
    t = re.sub(r"\[\s*[Gg]rade ([^\]]+)\]", r"(Grade \1)", t)                      # "Civil Engineer [grade A-C]"
    t = re.sub(r"\b(Anti|Co|Non|Pre|Post|Re|Sub|Inter|Multi|Socio|Cross) ?- ?(?=[A-Z][a-z])", r"\1-", t)   # "Anti -Corruption"
    t = re.sub(r"(?<=\w) -(?=[A-Z][a-z])", " - ", t)                                # "IT/OT -Group Technology"
    t = re.sub(r"(?<=[a-z]) (And|Of|The|In|For|To|With|On|At) (?=[A-Z])", lambda m: " " + m.group(1).lower() + " ", t)   # "Risk And Accounting"
    for ln in (j.get("about_role") or "").split("\n")[1:]:   # the advert repeats the title with its acronyms: "IGR, ODA, IR & APRM"
        if ln.strip().lower() == t.lower() and ln.strip() != t:
            tw, lw = t.split(" "), ln.strip().split(" ")
            if len(tw) == len(lw):
                t = " ".join(l if re.fullmatch(r"[A-Z&]{2,6}[,:]?", l) else w for w, l in zip(tw, lw))
            j["about_role"] = "\n".join(x for x in j["about_role"].split("\n") if x != ln)
            break
    t = re.sub(r"\bM&e\b", "M&E", t)
    m_re = re.match(r"Re-?\s*Advert(?:isement)?\s*:?\s*", t, flags=re.I)              # "Re - Advert: Risk and Accounting Officer"
    if m_re:
        t = t[m_re.end():]
        if not re.search(r"re-?advert", j.get("about_role") or "", re.I):
            j["about_role"] = re.sub(r"^([^\n]*)", r"\1\nThis is a re-advertisement.", j.get("about_role") or "", count=1)
    t = re.sub(r"\bGrade ([1-3A-C])\s*-\s*([1-3A-C])\b", r"Grade \1-\2", t)            # "Grade 1 -3", "Grade A - C"
    t = re.sub(r"\bMr(-?\d)\b", r"MR\1", t)                                      # "(Mr3 to Mr5)", "(Mr-6)" legal salary levels
    if re.search(r"[:\s]Grade$", t):                                          # "Professional Nurse (PN-A2): Grade" (cut off)
        rq = j.get("requirements") or ""
        grades = sorted(set(re.findall(r"\bGrade\s?([1-3])\b", rq)))
        t = t + " " + "-".join([grades[0], grades[-1]]) if len(grades) >= 2 else re.sub(r"[:\s]+Grade$", "", t)
    t = re.sub(r"\]\)", ")", t)                                              # "(PN - B3])(shifts)"
    t = re.sub(r"\)\(", ") (", t)
    t = re.sub(r"\((shifts?)\)", lambda m: "(" + m.group(1).title() + ")", t)
    t = re.sub(r"\bPN\s*-\s*([AB]\d+)\b", r"PN-\1", t)
    out, depth = [], 0                                                       # "Grade 1-2 )(shift": brackets that do not pair
    for ch in t:
        if ch == ")" and depth == 0:
            continue
        depth += (ch == "(") - (ch == ")")
        out.append(ch)
    t = re.sub(r"\s+\)", ")", re.sub(r"\s{2,}", " ", "".join(out).rstrip() + ")" * depth))
    t = re.sub(r"\((shifts?)\)", lambda m: "(" + m.group(1).title() + ")", t)
    def _acr(m):                                              # "South African Development Community (Sadc)"
        ab = m.group(1)
        words = [w for w in re.findall(r"[A-Za-z]+", t[:m.start()]) if w[0].isupper()]
        return f"({ab.upper()})" if "".join(w[0] for w in words[-len(ab):]).lower() == ab.lower() else m.group(0)
    t = re.sub(r"\(([A-Z][a-z]{1,5})\)", _acr, t)
    t = re.sub(r"\bB-?Bbee\b", "B-BBEE", t)
    t = re.sub(r"\bKwazulu[- ]Natal\b", "KwaZulu-Natal", t)
    t = re.sub(r"\bGisc\b", "GISc", t)
    t = re.sub(r"\s*\(These posts are based [^)]*\)?", "", t)                    # "Principal (These posts are based in Community)"
    t = re.sub(r"^\(([^()]+)\),?\s+(.+)$", r"\2 (\1)", t)                              # "(Business Solutions), Head of Marketing"
    t = re.sub(r":?\s*\((?:\d+ Years? )?Contract Position Available[^)]*\)", "", t)   # ": (2 Years Contract Position Available- 2 Positions Available)"
    t = re.sub(r"\s*-\s*\d+ Positions? Available(?=\))", "", t)                   # "(Specialised Production- 4 Positions Available)"
    t = re.sub(r"^Principal \(TVET\) Colleges:.*$", "Principal: TVET Colleges", t)     # "Principal (TVET) Colleges: Tshwane North TVET"
    ini = "".join(w[0] for w in re.findall(r"\b[A-Z][a-z]+", j.get("employer") or "") if w not in ("And", "Of", "The"))
    if len(ini) >= 3:
        t = re.sub(r"\((" + ini[0] + ini[1:].lower() + r")\)", "(" + ini + ")", t)   # "(Gtac)" for Government Technical Advisory Centre
    t = re.sub(r"\bGrade ([A-D1-4])[’'](?=\s)", r"Grade \1", t)             # "Grade A’ Ruminants"
    t = re.sub(r"\s*:(?=[A-Za-z])", ": ", t)                    # "Construction Project Manager:mid", "Director :Pharmaceutical"
    t = re.sub(r"\s+:\s", ": ", t)
    t = re.sub(r":\s([a-z]{2,4})$", lambda m: ": " + m.group(1).upper(), t)   # a short lowercase unit is an acronym (MID)
    for bad, good in (("Surveyour", "Surveyor"), ("Investement", "Investment"), ("Accomodation", "Accommodation"),
                      ("Technican", "Technician"), ("Clek", "Clerk"), ("Intergovermental", "Intergovernmental"),
                      ("Remuniration", "Remuneration"), ("Offcer", "Officer"), ("Patroler", "Patroller"), ("Ennvironmental", "Environmental"), ("^Unior", "Junior"), ("^Ecretary", "Secretary"), ("Assest", "Assets"), ("Adolencent", "Adolescent"), (r"\bC ape\b", "Cape"),
                      ("Administrative Office(?=:)", "Administrative Officer"), (r"\bComplianc\b", "Compliance")):
        t = re.sub(rf"\b{bad}\b", good, t)                   # misspelt titles ("Quantity Surveyour")
    t = re.sub(r"\((\d)ohrs?\)", r"(\g<1>0hr)", t)                   # "Floor Supervisor (4ohr)"
    t = re.sub(r"\s*\((?:(?:" + "|".join(PROVINCES) + r")\s*){2,}\)", "", t)          # "Somerset West, Western Cape (Western Cape Western Cape)"
    if re.match(r"Talent Pool(?:ing)?:\s*\S", t):          # "Talent Pooling: Senior Buyer": say so in the text, not the title
        t = re.sub(r"^Talent Pool(?:ing)?:\s*", "", t)
        note = "This is a talent pool for future roles, not an open vacancy."
        about = j.get("about_role") or ""
        if note not in about:
            first, _, rest = about.partition("\n")
            j["about_role"] = first + "\n" + note + ("\n" + rest if rest else "")
    t = re.sub(r"\s+\|\s+((?:Fixed[- ]term |Temporary )?Contract|Temporary|Part[- ]time)$", r" (\1)", t, flags=re.I)  # "Clerk | Fixed-term Contract"
    t = re.sub(r"\b([A-Z]{2,4}, [A-Z]{2,4}, )([A-Z][a-z])\b", lambda m: m.group(1) + m.group(2).upper(), t)   # "IGR, MPP, Rr"
    t = re.sub(r"\b([A-Z]{2,4}, [A-Z]{2,4}, [A-Z]{2,4}, )([A-Z][a-z])\b", lambda m: m.group(1) + m.group(2).upper(), t)
    body = " ".join(str(j.get(k) or "") for k in ("about_role", "responsibilities", "requirements"))
    COMMON = {"Head", "Unit", "Area", "Data", "Main", "Desk", "Fleet", "Pay", "Bid", "Art", "Arts", "Law", "Land", "Port", "Care"}
    t = re.sub(r"\b([A-Z][a-z]{2,4})\b(?= System| Controller| Officer| Clerk| Administrator)",   # "Bas System Controller" when the advert says BAS
               lambda m: m.group(1).upper() if m.group(1) not in COMMON and
               len(re.findall(rf"\b{m.group(1).upper()}\b", " ".join(str(j.get(k) or "") for k in ("responsibilities", "requirements")))) >= 2
               else m.group(1), t)
    t = re.sub(r"\b([A-Z][a-z]{2,5})\b",                    # "Assistant Director: Mcep" when the advert says "(MCEP)"
               lambda m: m.group(1).upper() if re.search(rf"\({m.group(1).upper()}\)", body) else m.group(1), t)
    mx = re.search(r"\s*\(\s*[Xx]\s*(\d+)\s*Posts?\s*\)|\s+[Xx]\s?(\d{1,2})$", t)   # "... Monitoring (X2 Posts)", "Administration Clerk X5"
    if mx and not mx.group(1) and not re.search(r"\bhiring an? " + re.escape(o) + r"(?=[,.]| in )", j.get("about_role") or ""):
        mx = None                                              # no summary to carry the count: keep "X6" in the title
    if mx:
        nposts = mx.group(1) or mx.group(2)
        t = (t[:mx.start()] + t[mx.end():]).strip(" -")
        j["about_role"] = re.sub(r"\bhiring an? " + re.escape(o) + r"(?=[,.]| in )",
                                 f"hiring {nposts} {t} posts", j.get("about_role") or "", count=1)
        o2 = o
    m = re.search(r"\s*\(Ref(?:erence)?\.?\s*(?:No\.?)?\s*:\s*([^)]+)\)", t)      # "Wage Administrator (Ref: Wage-Admin)"
    if not m:                                                  # "Asset Services No: Coghsta 71/26"
        m = re.search(r"\s+(?:Ref(?:erence)?\.?\s*)?No\.?\s*:\s*([A-Za-z]+\s*\d+/\d+)$", t)
        if m:
            t2 = t[:m.start()] + t[m.end():]
            j["_ref_from_title"] = m.group(1).upper()
    if m:
        ref = j.pop("_ref_from_title", None) or m.group(1).strip()
        t = (t[:m.start()] + t[m.end():]).strip()
        about = j.get("about_role") or ""
        if not re.search(r"^Reference numbers? to quote:", about, re.M):
            line = f"Reference number to quote: {ref}"
            new = re.sub(r"^(How to apply:.*)$", lambda x: x.group(1) + "\n" + line, about, count=1, flags=re.M)
            j["about_role"] = new if new != about else about.rstrip() + "\n" + line
    if t != o:
        j["job_title"] = t.strip()
        about = j.get("about_role") or ""
        first, _, rest = about.partition("\n")
        pat = r"\s*".join(re.escape(c) for c in o if not c.isspace())         # same title, other spacing or case
        first = re.sub(pat, lambda x: j["job_title"], first, count=1, flags=re.I)
        j["about_role"] = first + ("\n" + rest if rest or about.endswith("\n") else "")


# ------------------------------------------------------------------ location

PROVINCES = ("Eastern Cape", "Free State", "Gauteng", "KwaZulu-Natal", "Limpopo", "Mpumalanga", "Northern Cape",
             "North West", "Western Cape")


try:
    from sa_places import province_of
except ImportError:                                        # pragma: no cover
    province_of = lambda loc: ""


def fix_ref_items(j):
    """'Reference numbers to quote: DARDLEA/NKA/2026/12/110, vation and Construction Team': an item with no number is
    a cut-off unit name, not a reference."""
    about = j.get("about_role") or ""
    m = re.search(r"^Reference numbers to quote:\s*(.+)$", about, re.M)
    if not m:
        return
    items = [x.strip() for x in m.group(1).split(",")]
    keep = [x.rstrip(" &") for x in items if re.search(r"\d", x)]
    if keep and (len(keep) < len(items) or any(x.endswith("&") for x in items)) and all(len(x) < 60 for x in items):
        line = ("Reference numbers to quote: " if len(keep) > 1 else "Reference number to quote: ") + ", ".join(keep)
        j["about_role"] = about.replace(m.group(0), line, 1)


def fix_ref_closing_glued(j):
    """'Reference number to quote: MOPANI - S.4/3/9/213, VHEMBE - Closing date: 30 December 2026': the advert's list
    of centre numbers was cut and ran into the closing date."""
    about = j.get("about_role") or ""
    m = re.search(r"^(Reference numbers? to quote:.*?)[,;]?\s*(Closing date:.*)$", about, re.M)
    if not m:
        return
    ref, close = m.group(1).rstrip(" ,;"), m.group(2)
    cut = re.search(r"[,;]\s*[A-Z][A-Za-z ]{2,30}\s*-\s*$", ref)
    if cut:
        ref = ref[:cut.start()].rstrip(" ,;") + ". The other centres' numbers are in the official advert."
        ref = re.sub(r"^Reference number to quote:", "Reference numbers to quote:", ref)
    about = about.replace(m.group(0), ref + "\n" + close, 1)
    j["about_role"] = about


def fix_ref_in_location(j):
    """'CPP Cape Town - Recruit 2026/453; CPP Wynberg - Recruit 2026/454' or 'Malamulele Roads Maintenance- S.4/3/10/38':
    the refs belong in the reference line."""
    loc = j.get("location") or ""
    REF = r"(?:(?:RECRUIT|Recruit|REF|Ref)\s*\d{4}/\d+|S\.\d+(?:/\d+){2,})"
    refs = re.findall(r"\s*-\s*(" + REF + r")", loc)
    if not refs:
        return
    new = re.sub(r"\s*-\s*" + REF, "", loc).strip(" ,;")
    about = (j.get("about_role") or "").replace(loc, new)
    j["location"] = new
    m = re.search(r"^Reference numbers? to quote:\s*(.*)$", about, re.M)
    if not m:
        line = ("Reference numbers to quote: " if len(refs) > 1 else "Reference number to quote: ") + ", ".join(refs)
        about = re.sub(r"^(How to apply:.*)$", lambda m: m.group(1) + "\n" + line, about, count=1, flags=re.M)
        if line not in about:
            about = about.rstrip() + "\n" + line
    else:
        have = [x.strip() for x in m.group(1).split(",") if x.strip()]
        add = [r for r in refs if re.sub(r"\W", "", r).lower() not in {re.sub(r"\W", "", h).lower() for h in have}]
        if add:
            allr = sorted(have + add, key=lambda r: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", r)])
            about = about.replace(m.group(0), "Reference numbers to quote: " + ", ".join(allr), 1)
    j["about_role"] = about


def fix_truncated_centres(j):
    """'CPP Bloemfontein; CPP Queenstown (Elliot); ...; CPP…' was cut off: the apply line names every centre
    ('CPP: Bloemfontein e-mail: ...; CPP: Komani (Queenstown) e-mail: ...')."""
    loc = j.get("location") or ""
    if not (loc.endswith("…") and ";" in loc):
        return
    about = j.get("about_role") or ""
    apply = next((l for l in about.split("\n") if l.startswith("How to apply:")), "")
    centres = re.findall(r"\b([A-Z]{2,4}):\s*([A-Z][\w' -]*?(?:\s*\([^)]*\))?)\s+e[- ]?mail", apply)
    if len(centres) < 2:
        return
    new = "; ".join(f"{a} {b.strip()}" for a, b in centres)
    j["location"] = new
    j["about_role"] = about.replace(loc, new, 1)


def fix_location_label(j):
    """Eskom gives 'South Africa' as the place but the advert says 'Location: South CLN, Mpumalanga'."""
    loc = (j.get("location") or "").strip()
    if loc not in ("", "South Africa") or j.get("province"):
        return
    m = re.search(r"\bLocation:\s*([^.\n]+)", j.get("about_role") or "")
    if not m:
        return
    for p in PROVINCES:
        if p.lower() in m.group(1).lower():
            j["province"] = p
            return


def fix_readvert_in_location(j):
    loc = j.get("location") or ""
    new = re.sub(r"\s*\((?:re-?advert(?:isement)?|readvertised)\)", "", loc, flags=re.I).strip()
    new = re.sub(r"\s+[-–]?\s*Re-?advert(?:isement)?\b(?=\s*(?:;|$| and other))", "", new, flags=re.I)   # "Paediatrics Re-advert;"
    new = re.sub(r"^(?:Discipline|Centre|Facility|Institution)\s+(?=[A-Z])", "", new)                      # table header
    if new != loc:
        j["location"] = new
        j["about_role"] = (j.get("about_role") or "").replace(loc, new)


def fix_ref_from_mailbox(j):
    """NPA adverts name each post's mailbox after its ref (Recruit2026460@npa.gov.za = RECRUIT 2026/460)."""
    about = j.get("about_role") or ""
    if re.search(r"^Reference numbers? to quote:", about, re.M):
        return
    boxes = re.findall(r"\b[Rr]ecruit(20\d\d)(\d{2,4})@npa\.gov\.za", about)
    if not boxes:
        return
    refs = list(dict.fromkeys(f"RECRUIT {y}/{n}" for y, n in boxes))
    line = ("Reference numbers to quote: " if len(refs) > 1 else "Reference number to quote: ") + ", ".join(refs)
    new = re.sub(r"^(How to apply:.*)$", lambda m: m.group(1) + "\n" + line, about, count=1, flags=re.M)
    j["about_role"] = new if new != about else about.rstrip() + "\n" + line


def fix_stipend_leak(j):
    """'... in Economic Services STIPEND R140 139 per annum CENTRE Pretoria.': the next table cells ran into the summary."""
    about = j.get("about_role") or ""
    m = re.search(r"\s+STIPEND\s+R\s?(\d{1,3}(?:[ ,]\d{3})+)\s+per annum\s+CENTRE\s+([A-Z][A-Za-z' -]+?)\.", about)
    if not m:
        return
    amt = "R" + f"{int(re.sub(r'[ ,]', '', m.group(1))):,}"
    place = m.group(2).strip()
    j["about_role"] = about.replace(m.group(0), f", based in {place}. The stipend is {amt} a year.", 1)
    if not (j.get("salary") or "").startswith("R"):
        j["salary"] = f"{amt} a year"
    if not j.get("location"):
        j["location"] = place
    if j.get("province") in ("", "National"):
        j["province"] = province_of(place) or j.get("province", "")


def fix_intern_table(j):
    """Treasury's internship table gives a division and a unit: 'Budget Office' / 'Public Sector Remuneration Analysis'.
    The title becomes 'Budget Office Intern: Public Sector Remuneration Analysis & Forecasting', and the
    'Undergraduate Law Undergraduate Finance' cell becomes a readable list."""
    if (j.get("employment_type") or "") != "Internship":
        return
    about = j.get("about_role") or ""
    m = re.search(r"is offering (an internship|\d+ internships) in (.+?) in (.+?)(?=, based in|\. The stipend)", about)
    if not m:
        return
    div, unit = re.sub(r"\s+Intern$", "", m.group(2).strip()), m.group(3).strip()
    title = j.get("job_title") or ""
    if not (title.startswith(div) and (":" not in title)):
        return
    if unit.lower() in div.lower():                          # "Office of the Director-General in Office of the Director-General"
        new_title, where = f"{div} Intern", div
    else:
        new_title, where = f"{div} Intern ({unit})", f"{div} ({unit})"
    j["job_title"] = new_title
    j["about_role"] = about.replace(m.group(0), f"is offering {m.group(1)} in {where}", 1)
    req = (j.get("requirements") or "").strip().rstrip(".")
    LEVEL = r"(?:Undergraduate/Postgraduate|Undergraduate|Postgraduate|Diploma|Degree|Honours|Masters)"
    parts = re.findall(rf"({LEVEL})\s+(.+?)(?=\s+{LEVEL}\s|$)", req)
    clean_cells = re.match(rf"{LEVEL}\s+[A-Z]", req) and not any(re.match(r"(?:in|or)\b", f) for _, f in parts)
    if parts and clean_cells and "\n" not in req:                # "Undergraduate Law Undergraduate Finance" only
        groups = {}
        llb = any(re.search(r"\s+LLB$", f) for _, f in parts)
        parts = [(l, re.sub(r"\s+LLB$", "", f)) for l, f in parts]
        for lvl, field in parts:
            groups.setdefault(lvl, []).append(field.strip())
        def words(xs):
            return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " or " + xs[-1]
        name = {"Undergraduate/Postgraduate": "An undergraduate or postgraduate qualification",
                "Undergraduate": "An undergraduate qualification", "Postgraduate": "A postgraduate qualification",
                "Diploma": "A diploma", "Degree": "A degree", "Honours": "An Honours degree", "Masters": "A Master's degree"}
        lines = [f"{name[l]} in {words(f)}." for l, f in groups.items()] + (["An LLB degree."] if llb else [])
        j["requirements"] = ("One of these qualifications:\n" if len(lines) > 1 else "") + "\n".join(lines)


def fix_employer(j):
    """'Public Service (KwaZulu-Natal)' for posts of the KZN Department of Education (kzndoe.gov.za, KZNDOE refs)."""
    if (j.get("employer") or "") == "Public Service (KwaZulu-Natal)" and \
            re.search(r"kzndoe\.gov\.za|\bKZNDOE/|Head of Department of Education", " ".join(
                str(j.get(k) or "") for k in ("about_role", "responsibilities")), re.I):
        j["employer"] = "Department of Education (KwaZulu-Natal)"
        j["about_role"] = (j.get("about_role") or "").replace("Public Service (KwaZulu-Natal) is hiring",
                                                              "The Department of Education (KwaZulu-Natal) is hiring", 1)
        return
    e = j.get("employer") or ""
    if re.match(r"Department of the (?!Premier\b)[A-Z]", e):        # "Department of the Local Government (Western Cape)"
        new = e.replace("Department of the ", "Department of ", 1)
        j["about_role"] = (j.get("about_role") or "").replace(e, new)
        j["employer"] = new
    m = re.match(r"Public Service \((.+)\)$", j.get("employer") or "")
    if m:                                               # "Public Service (Northern Cape)" with "Post To: Department of Economic ..."
        d = re.search(r"\b(Department of (?:the )?[A-Z][A-Za-z,&' ]+?)(?=\s*(?:P/?\s*Bag|Private Bag|,|\.|\(|$))", j.get("about_role") or "")
        if d and len(d.group(1).split()) <= 9:
            new = f"{d.group(1).strip()} ({m.group(1)})"
            j["about_role"] = (j.get("about_role") or "").replace(f"Public Service ({m.group(1)}) is hiring", f"The {new} is hiring", 1)
            j["employer"] = new


def fix_province(j):
    """A missing province hides the job from province filters: fill it from the town."""
    loc = j.get("location") or ""
    if loc.strip().lower() in ("south africa default location", "default location"):
        j["location"] = "South Africa"
        j["about_role"] = (j.get("about_role") or "").replace(loc, "South Africa", 1)
        loc = "South Africa"
    if loc.strip().lower() == "kimberly":
        j["location"] = "Kimberley"
        j["about_role"] = (j.get("about_role") or "").replace("Kimberly", "Kimberley")
        loc = "Kimberley"
    # Several centres in different provinces ("Bellville; Durban"): name each province and set none,
    # so the job is not filed under one province it only partly belongs to.
    if "other places listed in the official advert" in loc and not re.search(r"\((?:" + "|".join(PROVINCES) + r")\)$", j.get("employer") or ""):
        j["province"] = ""                                 # a national department's list of colleges: not one province
        return
    m = re.fullmatch(r"([A-Z][\w' ]+?)(?: -)? (" + "|".join(PROVINCES) + r")(?:,\s*(?:" + "|".join(PROVINCES) + r"))?", loc.strip())
    if m:                                                   # "Kuruman Northern Cape, Western Cape": the town's own province
        j["about_role"] = (j.get("about_role") or "").replace(loc, m.group(1), 1)
        j["location"], loc, j["province"] = m.group(1), m.group(1), m.group(2)
    prov = j.get("province") or ""
    if prov and re.fullmatch(re.escape(prov).replace("\\-", "[- ]"), re.sub(r",\s*" + re.escape(prov) + "$", "", loc.strip()), re.I):
        j["about_role"] = (j.get("about_role") or "").replace(loc, prov, 1)     # "Kwazulu Natal, KwaZulu-Natal"
        j["location"], loc = prov, prov
    prov = j.get("province") or ""
    if prov and loc.strip() != prov:                        # "Northern Suburbs (Western Cape), Western Cape": the page adds the province
        new = re.sub(r"\bC ape\b", "Cape", loc.strip())
        new = re.sub(rf"\s*\({re.escape(prov)}\)|\s*[,-]\s*{re.escape(prov)}(?=\s*\(|$)", "", new).strip(" ,-")
        if new and new != loc.strip():
            j["about_role"] = (j.get("about_role") or "").replace(loc, new, 1)
            j["location"], loc = new, new
    if loc.strip() in PROVINCES:                            # "Store Manager (45hr) - Exact - Piketberg" filed as "Western Cape"
        segs = [x.strip() for x in (j.get("job_title") or "").split(" - ")]
        segs = [x for x in segs[1:] if x not in PROVINCES]
        segs = ["Cape Town" if x in ("CPT", "Cpt") else "Johannesburg" if x in ("JHB", "Jhb") else x for x in segs]
        if segs and (province_of(segs[-1]) == loc.strip() or len(segs) >= 2 and
                               (j.get("employer") == "TFG" and re.fullmatch(r"[A-Z][A-Za-z' ]{2,30}", segs[-1]))):
            new = segs[-1]
            j["about_role"] = (j.get("about_role") or "").replace(f"based in {loc.strip()}", f"based in {new}", 1)
            j["location"], loc = new, new
    if not loc.strip():                                     # "BDR Pipeline (Hartswater)" with no location
        m = re.search(r"\(([A-Z][A-Za-z' -]{2,30})\)\s*$", j.get("job_title") or "")
        if m and province_of(m.group(1)):
            j["location"], loc = m.group(1), m.group(1)
            if not j.get("province"):
                j["province"] = province_of(m.group(1))
    named = [p for p in PROVINCES if p.lower() in loc.lower()]
    if len(named) >= 2:                                    # "Limpopo, Mpumalanga and North West region"
        j["province"] = ""
        return
    parts = [x.strip() for x in loc.split(";") if x.strip()]
    if len(parts) > 1 and not re.search(r"region\s*:", loc, re.I):   # "X region: A; B" names its own areas
        provs = [province_of(x) for x in parts]
        if all(provs) and len(set(provs)) > 1:
            named = lambda x, p: p.lower() in x.lower() or (p == "KwaZulu-Natal" and re.search(r"\bKZN\b", x))
            new = "; ".join(x if named(x, p) else f"{x}, {p}" for x, p in zip(parts, provs))
            j["about_role"] = (j.get("about_role") or "").replace(loc, new, 1)
            j["location"], j["province"] = new, ""
            return
    if j.get("province") == "National" and province_of(loc):   # "King William's Town, National"
        j["province"] = province_of(loc)
        return
    if j.get("province"):
        return
    low = loc.lower()
    for p in PROVINCES:
        if p.lower() in low:
            j["province"] = p
            return
    p = province_of(loc)
    if p:
        j["province"] = p


def fix_location(j):
    """'Department of Agriculture, Western Cape Government' is the employer, not a place;
    'Gauteng Pretoria' is 'Pretoria' (the province is shown next to it)."""
    loc = j.get("location") or ""
    REG = r"Overberg|Cape Winelands|Garden Route|Central Karoo|West Coast|North West Coast|Swartland|Cape Metropole|Eden"
    m = re.search(rf":\s*((?:{REG})(?:\s+and\s+(?:{REG}))?)\s*$", j.get("job_title") or "")
    if m and loc.strip() in ("", j.get("province") or "-", "Western Cape"):   # "Senior Agricultural Advisor: Overberg" filed as "Western Cape"
        j["about_role"] = (j.get("about_role") or "").replace(f"based in {loc}", f"based in {m.group(1)}", 1)
        j["location"] = loc = m.group(1)
    for bad, good in ((r"\bCap (South|North)\b", r"Capricorn \1"), (r"\bMopan (East|West)\b", r"Mopani \1"),
                      (r"\bSekhukune\b", "Sekhukhune")):             # cut-off Limpopo district names
        if re.search(bad, loc):
            loc2 = re.sub(bad, good, loc)
            j["about_role"] = (j.get("about_role") or "").replace(loc, loc2)
            j["location"] = loc = loc2
    j["about_role"] = re.sub(r"\b(In|Pre|Post|Non) - (?=[A-Z])", r"\1-", j.get("about_role") or "")   # "Teacher In - Service"
    m = re.fullmatch(r"(.+?)\s+-\s+(" + "|".join(PROVINCES) + r")", loc.strip())
    if m and (not j.get("province") or j.get("province") == m.group(2)):     # "Worcester - Western Cape"
        j["location"], j["province"] = m.group(1), m.group(2)
        j["about_role"] = (j.get("about_role") or "").replace(loc, m.group(1), 1)
        return
    if re.match(r"(?:[A-Z][\w-]*\s+)?Region,\s+[A-Z]", loc):  # "Region, Klerksdorp", "North-West Region, Klerksdorp"
        new = loc.split(",", 1)[1].strip()
        j["location"] = new
        j["about_role"] = (j.get("about_role") or "").replace(f"based in {loc}", f"based in {new}", 1)
        return
    m = re.fullmatch(r"(?:Directorate\s+)?District Office\s+(?:[A-Z][\w-]+\s+)?\(([A-Z][^()]+)\)", loc.strip())
    if m:                                                   # "Directorate District Office Limpopo (Waterberg)"
        j["location"] = m.group(1).strip()
        j["about_role"] = (j.get("about_role") or "").replace(loc, j["location"], 1)
        return
    for p in PROVINCES:
        if loc.startswith(p + " ") and len(loc) > len(p) + 2 and not loc[len(p) + 1:].startswith(("Province", "Government", "Department", "region", "Region", "and ")):
            new = loc[len(p) + 1:].strip(" ,")
            j["location"] = new
            j["about_role"] = (j.get("about_role") or "").replace(f"based in {loc}", f"based in {new}", 1)
            return
    if not re.match(r"(?:the\s+)?(?:department|office|government)\b|.*\bgovernment$", loc, re.I):
        return
    m = re.search(r"\(([A-Z][^()]{2,40})\)\s*$", j.get("job_title") or "")
    if not m:
        m = re.search(r"\s-\s([A-Z][A-Za-z ]+(?:Research Farm|Farm)?,\s*[A-Z][A-Za-z ]+)$", j.get("job_title") or "")
    cand = m.group(1).strip() if m else ""
    if re.search(r"management|level|governance|region\b|government|services?|unit\b|programme|office|support|directorate|"
                 r"section|position|contract|posts?\b|grade|\d", cand, re.I) or re.fullmatch(r"[A-Z]{2,4}|[A-Z][a-z]{1,3}", cand):
        cand = ""                                          # "(Records Management)", "(Production Level)", "(Gmt)" are not places
    new = cand or (j.get("province") or "")
    if new and new != loc:
        j["location"] = new
        j["about_role"] = (j.get("about_role") or "").replace(f"based in {loc}", f"based in {new}", 1)


# ------------------------------------------------------------------ not a contract

CONTRACT_WORDS = re.compile(r"\d+[- ]?(?:month|year)s?\W{0,3}contract|fixed[- ]term|contract (?:post|position|appointment|period|basis|of)|"
                            r"\bon (?:a )?contract\b|\(\s*contract\s*\)|contract post|contract ends|until \d{4}", re.I)


def fix_contract(j):
    """'Director: Contract Management' is a permanent post: the word was in the title, not the terms."""
    if j.get("employment_type") == "Student Job":        # Eskom's label for the YES year-long work posts
        j["employment_type"] = "Contract"
    if j.get("employment_type") != "Contract":
        return
    t = j.get("job_title") or ""
    if not re.search(r"contracts?\s+(?:management|manager|administrat|officer|practitioner|specialist|law)", t, re.I):
        return
    rest = re.sub(r"contracts?\s+(?:management|manager|administrat\w*|officer|practitioner|specialist|law)", "", t, flags=re.I)
    text = " ".join(j.get(k) or "" for k in ("about_role", "requirements"))
    text = re.sub(r"This is a contract post", "", text)
    if re.search(r"contract", rest, re.I) or CONTRACT_WORDS.search(text):
        return
    j["employment_type"] = "Permanent"
    j["about_role"] = (j.get("about_role") or "").replace("This is a contract post", "This is a permanent post", 1)


# ------------------------------------------------------------------ not an internship

TRAINEE = re.compile(r"\bintern(?:s|ships?)?\b|learner|graduate|trainee|in-?service|student|apprentic|bursar|\byes\b|youth", re.I)


def fix_internship(j):
    """'International Trade' matched 'intern', and Level 7-13 posts were read as stipends: these are jobs."""
    if j.get("employment_type") != "Internship" or TRAINEE.search(j.get("job_title") or ""):
        return
    sal = j.get("salary") or ""
    nums = [int(n.replace(",", "")) for n in re.findall(r"R\s?(\d{1,3}(?:,\d{3})+)", sal)]
    if not (re.search(r"Level\s*\d+", sal) or (nums and max(nums) >= 250_000)):
        return
    about = j.get("about_role") or ""
    kind = "contract" if re.search(r"\bcontract\b", about, re.I) else "permanent"
    j["employment_type"] = kind.capitalize()
    t = j.get("job_title") or ""
    art = "an" if t[:1].lower() in "aeiou" else "a"
    about = re.sub(r"is offering (?:an internship|\d+ internships) in " + re.escape(t), f"is hiring {art} {t}", about, count=1)
    about = re.sub(r"The stipend is (R[^.]+)\.", lambda m: f"This is a {kind} post, paying {m.group(1)}.", about, count=1)
    j["about_role"] = about
    if j.get("category") in ("Internship", ""):
        from scrape_dpsa import guess_category
        j["category"] = guess_category(t, j.get("employer", ""))


# ------------------------------------------------------------------ category

FALSE_CATEGORY = {                     # category given by a keyword that means something else in this title
    "IT": re.compile(r"\bnetwork\b(?! (?:admin|engineer|specialist|technician|support|security|controller|analyst))", re.I),
    "Security": re.compile(r"\btraffic\b(?! (?:officer|warden|police|law|control))", re.I),
    "Social Services": re.compile(r"\b(?:credit|debt)\s+rehabilitation", re.I),
    "Legal": re.compile(r"\btraffic law\b", re.I),
    "Finance": re.compile(r"\bforensic(?:s)? pathology\b|\bresourcing\b(?!.*\b(?:financ|account|budget|procure))", re.I),
    "Agriculture": re.compile(r"\bwork environment\b", re.I),
    "Education": re.compile(r"^(?!.*\b(?:school|deputy)\s+principal)(?=.*\bprincipal\s+(?!educator|teacher)[a-z])", re.I),
}


PUBLIC_EMPLOYER = r"department|office of|public service|municipal|province|government|\bsaps\b|police|national prosecuting|court"
CATEGORY_ALIASES = {
    "Administration": "Admin", "Secretarial": "Admin", "Business Support Services": "Admin", "Human Resources": "HR",
    "Electrical Engineering": "Engineering", "Engineering, Technical, Production and Manufacturing": "Engineering",
    "Energy and Power Engineering": "Engineering", "Electronic Engineer": "Engineering", "Maintenance": "Engineering",
    "Construction Engineering/Civil Engineering": "Engineering", "Chemical , Petrochemical, Oil and Gas": "Engineering",
    "Quality Assurance": "Engineering", "Construction, Design, Architecture and Property": "Engineering", "Mining": "Engineering",
    "Construction Project Management": "Management", "Management/Projects": "Management", "General Management": "Management",
    "IT-Management": "IT", "Telecommunication and Mobile Systems": "IT", "Financial Management": "Finance",
    "Compliance, Security and Auditing": "Finance", "Contracts Management": "Finance",
    "Health, Fitness, Medical and Optometry": "Medical", "Nursing Staff": "Medical",
    "Customer Service": "Sales", "Retail Operations": "Sales", "Marketing": "Sales",
}
COMPANY_RULES = [                                           # company job titles the public-service rules do not know
    ("Internship", r"\bintern(?:s|ship)?\b|graduate|learnership|bursar|trainee|apprentice|\bYES\b|youth"),
    ("Sales", r"\bsales\b|\bBDR\b|business development|account (?:manager|executive)|merchandis|\bretail\b|store manager|"
              r"floor supervisor|stockroom|furniture consultant|"
              r"cashier|teller|banker|consultant: sales|advisor|adviser|broker|customer service|client service|call centre"),
    ("IT", r"developer|software|\bdata\b|\bIT\b|network|cyber|\bsystems?\b|devops|cloud|\bSAP\b|analytics|digital|"
           r"business analyst|technical specialist"),
    ("Engineering", r"engineer|artisan|technician|technologist|millwright|electrician|fitter|maintenance|mechanic|machine|"
                    r"instrument|boilermaker|welder|operator|process|production|plant|metallurg|geolog|surveyor|miner\b|mining|"
                    r"shift (?:boss|supervisor)|chemist|laboratory|quality|\bQA\b|packaging|brew|SHEQ|safety|machinist|"
                    r"upholster|pattern|assembly|foreman|material handler"),
    ("Finance", r"account|financ|audit|credit|actuar|tax|treasury|payroll|procure|buyer|risk|invest|underwrit|claims|"
                r"lending|banking|commercial portfolio|acquisitions|syndication|\bdeal"),
    ("HR", r"\bHR\b|human|talent|recruit|people|learning and development|payroll|\bER consultant|reward"),
    ("Logistics", r"driver|chauffeur|warehouse|logistic|supply chain|distribution|dispatch|fleet|transport|planner|allocator"),
    ("Legal", r"legal|compliance|attorney|counsel|company secretar"),
    ("Management", r"manager|head of|director|\blead\b|executive|chief|superintendent|team leader|channel head|\bEVP\b|project management"),
    ("Admin", r"admin|clerk|assistant|coordinator|secretar|receptionist|office"),
]


def fix_category(j):
    cat, title = j.get("category") or "", j.get("job_title") or ""
    if re.search(r"talent pipeline|talent pool", title, re.I) and re.search(r"\bplann|allocat", title, re.I) and cat != "Logistics":
        j["category"] = "Logistics"                       # "Planning Talent Pipeline" is a merchandise planning post, not HR
        return
    if re.search(r"\banimal health\b|\bveterinar|^environmental (?:control )?officer|\bbiodiversity officer|\bnature conservation",
                 title, re.I) and cat != "Agriculture":
        j["category"] = "Agriculture"                     # "Animal Health Technician" is not a medical post
        return
    if cat == "Internship" and (j.get("employment_type") or "") not in ("Internship", "Learnership") and \
            re.search(PUBLIC_EMPLOYER, j.get("employer") or "", re.I):
        from scrape_dpsa import guess_category              # "Deputy Director: Learner Support" is not an internship
        bare = re.sub(r"\blearner\w*|\bintern\w*|\bgraduate\w*|\btrainee\w*", "", title, flags=re.I)
        new = guess_category(bare, j.get("employer", ""))
        j["category"] = new if new not in ("Internship", "Government", "Other", "") else (
            "Education" if re.search(r"learner|college|school", title, re.I) else "Government")
        return
    if cat != "General Worker" and (re.match(r"(?:General Worker|General Assistant|Cleaner|Groundsman|Gardener|Handyman)\b", title)
                                    or re.search(r"\b(?:foreman|supervisor)\b.*\bcleaning\b|\bcleaning and grounds\b|^road worker\b|^food (?:aide?|service)", title, re.I)):
        j["category"] = "General Worker"                  # "General Worker: Assets, Disposal and Financial Systems"
        return
    if cat == "Education" and re.match(r"(?:Deputy |Chief )?Director\b", title) and \
            not re.search(r"education|school|college|university|higher", (j.get("employer") or "") + " " + title, re.I):
        j["category"] = "Management"                      # "Chief Director: Research, Training and Capacity Building"
        return
    if cat != "Admin" and re.match(r"(?:Secretary|Personal Assistant|Receptionist|Typist|Call Centre (?:Operator|Agent))\b", title):
        j["category"] = "Admin"                           # "Secretary: Chief Financial Officer (CFO)"
        return
    if cat == "Admin" and re.match(r"(?:Deputy |Chief )?Director(?:[ -]General)?\b|Head of\b", title):
        j["category"] = "Management"                      # "Director General: Limpopo Provincial Administration"
        return
    if re.match(r"(?:HR|Human Resources?)\b", title) and cat != "HR":
        j["category"] = "HR"                              # "HR Registry Clerk: Security & Work Environment"
        return
    if cat == "Security" and re.search(r"\binspector\b.*\bmin(?:e|ing)\b|\bmine\b.*\binspector\b|mine survey|\bworks? inspector|building inspector", title, re.I):
        j["category"] = "Engineering"                     # "Inspector: Mine Surveying" works in mining, not security
        return
    if cat in ("Engineering", "Government") and re.search(r"\banaly(?:st|sis)\b.*\b(?:infrastructure|capital projects?|appraisal|investment)|"
                                                       r"\b(?:infrastructure|capital projects?|appraisal|investment)\b.*\banaly(?:st|sis)\b", title, re.I):
        j["category"] = "Finance"                         # "Junior Infrastructure Analysis" appraises projects' economics
        return
    if cat == "Engineering" and re.search(r"acquisition|procurement|supply chain|\bdemand\b|\bbids?\b|asset management|"
                                          r"immovable asset|financial|budget", title, re.I) and \
            not re.search(r"engineer|technician|technologist|artisan|surveyor|architect|project manager", title, re.I):
        j["category"] = "Finance"                         # "Administrative Officer: Acquisition Management: Infrastructure"
        return
    if cat == "Security" and re.match(r"Administrati(?:ve|on) (?:Officer|Clerk)\b", title) and \
            not re.search(r"\bpsira\b|firearm", j.get("requirements") or "", re.I):
        j["category"] = "Admin"                           # "Administrative Officer: Security Support Services and Accommodation"
        return
    if cat in ("Government", "Other", "") and re.search(r"\bregistrar\b", title, re.I) and re.search(r"\bhealth\b", j.get("employer") or "", re.I):
        j["category"] = "Medical"                         # "Senior Registrar (Sub-Specialty)" in a health department
        return
    if cat == "Medical" and re.search(r"\bmuseum\b", title, re.I):
        j["category"] = "Government"                      # "Museum Assistant: Cape Medical Museum"
        return
    if cat == "Medical" and re.search(r"\bagricultur", j.get("employer") or "", re.I) and \
            not re.search(r"psycholog|nurse|wellness|medical practitioner|doctor|pharmac", title, re.I):
        j["category"] = "Agriculture"                     # an agriculture laboratory, not a hospital one
        return
    if re.search(r"\bfood security\b|\bfood and nutrition security\b", title, re.I) and cat != "Agriculture":
        j["category"] = "Agriculture"                     # "Deputy Director: Food Security Services"
        return
    if cat == "Security" and re.search(r"\binspector\b", title, re.I) and \
            not re.search(r"security|police|traffic|firearm|correctional|investigat|vetting|protection|law enforcement|provincial inspector", title, re.I):
        from scrape_dpsa import guess_category              # "Property Inspector" inspects houses, not people
        new = guess_category(re.sub(r"\binspector\b", "", title, flags=re.I), j.get("employer", ""))
        if re.search(r"\bQA\b|\bQC\b|quality|welding|electrical|mechanical|plumbing|building", title, re.I):
            new = "Engineering"
        j["category"] = new if new not in ("Security", "Other", "") else "Government"
        return
    if cat in CATEGORY_ALIASES:                             # company sites' own names: one filter list for the whole site
        j["category"] = cat = CATEGORY_ALIASES[cat]
    if cat and not re.search(PUBLIC_EMPLOYER, j.get("employer") or "", re.I):
        for c, pat in (("Internship", dict(COMPANY_RULES)["Internship"]), ("Security", r"protection services|security officer|\bguard\b"),
                       ("IT", r"\bcyber\b")):
            if c != cat and re.search(pat, title, re.I):
                j["category"] = c                           # "Graduate in Training (GIT)" filed as "Administration" by the site
                return
    if not cat or (cat == "Other" and not re.search(PUBLIC_EMPLOYER, j.get("employer") or "", re.I)):
        new = next((c for c, pat in COMPANY_RULES if re.search(pat, title, re.I)), "")
        if not new:                                         # company adverts with no category: place them by title
            from scrape_dpsa import guess_category
            new = guess_category(title, j.get("employer", ""))
            if new == "Government" and not re.search(PUBLIC_EMPLOYER, j.get("employer") or "", re.I):
                new = "Other"
        j["category"] = new
        return
    if cat in ("Government", "Other", ""):                 # a fixed title can now be placed ("Quantity Surveyor")
        from scrape_dpsa import guess_category
        new = guess_category(title, j.get("employer", ""))
        if new == "Medical" and re.search(r"\bmuseum\b", title, re.I) or \
                new == "Security" and re.match(r"Administrati(?:ve|on) (?:Officer|Clerk)\b", title) and \
                not re.search(r"\bpsira\b|firearm", j.get("requirements") or "", re.I):
            return                                          # see "Museum Assistant" above
        if new == "Security" and re.search(r"\binspector\b", title, re.I) and \
                not re.search(r"security|police|traffic|firearm|correctional|investigat|vetting|protection|law enforcement|provincial inspector", title, re.I):
            return                                          # see "Property Inspector" above
        if new not in ("Government", "Other", ""):
            j["category"] = new
        return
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
    t = re.sub(r"(?m)^([A-Z][A-Za-z ]{2,40}?):?\n(such as|including|e\.g\.):?$", r"\1, \2:", t)   # "Technical Competencies:" / "such as:"
    return t.strip()


JOIN_AFTER = re.compile(r"\b(?:of|and|or|the|in|on|for|to|with|public|private|national|provincial|sector|policies)$", re.I)


def _lc(s):
    """Lower-case the first letter of a joined fragment, unless it is a name ("Nursing Act", "SANC")."""
    if s[:2].isupper() or len(re.findall(r"\b[A-Z]", s)) > 1:
        return s
    return s[0].lower() + s[1:]


def join_words(t):
    """DPSA lists split at every comma leave one-word lines ("Develop" / "Families" / "Groups"):
    put them back after the line they belong to."""
    out = []
    for l in t.split("\n"):
        s = l.strip()
        if out and s and len(s.split()) <= 2 and ":" not in s and not s.endswith(".") \
                and not out[-1].rstrip().endswith((".", ":")) and len(out[-1].split()) >= 1:
            out[-1] = out[-1].rstrip() + ", " + _lc(s)
            continue
        out.append(l)
    return "\n".join(out)


def join_fragments(t):
    t = re.sub(r"Knowledge and\.\s*\n\s*Requirements\s*\n", "Knowledge and requirements:\n", t)
    t = re.sub(r"\b(Bibl|Hons|Dipl|Adv)\.\s*\n\s*(?=[A-Z])", r"\1. ", t)         # "or Bibl." / "Degree/B Tech"
    t = re.sub(r"\b(?:STD|Std|Standard)\.?\s*\n\s*(?=\d)", "Std ", t)             # "STD." / "8 or ABET level 4"
    t = re.sub(r"(\bAct)\s*\n\s*((?:No\.?\s*)?\d+\s+of\s+\d{4})\s*$", r"\1 \2", t, flags=re.M)   # "Skills Development Act" / "No 97 of 1998"
    t = re.sub(r"(?<=\.)\s+((?:Generic|Core|Technical|Process) Competencies)\s*:?\s+", r"\n\1:\n", t)       # heading run into a line
    _h = r"(?:Knowledge|Competencies|Skills?|Abilities)"
    t = re.sub(r"(?<=[A-Za-z.)])\s+(" + _h + r"(?:(?:,\s*|\s+(?:[Aa]nd|&)\s+|,\s*(?:[Aa]nd|&)\s+)" + _h + r"){1,3})"
               r"\s*:?\s+(?=[A-Z])", r"\n\1:\n", t)
    t = re.sub(r"(?<=[a-z]) And (Skills|Knowledge|Competencies):", r" and \1:", t)
    t = re.sub(r"(?<=[a-z.\]])\s+(Personal Attributes)\s*:?\s+(?=[A-Z])", r"\n\1:\n", t)
    t = re.sub(r"(?m)^(Knowledge|Skills|Competencies)\s+(?=(?:Understanding|Sound|Ability|Good|Extensive|Thorough|Working|Basic|Advanced|In-depth)\b)",
               r"\1:\n", t)                                                       # "Knowledge Understanding and application of ..."
    t = re.sub(r"(?<=[A-Z]\))(?=[A-Z][a-z])", " ", t)                                  # "(CET)Computer literacy"
    t = re.sub(r"(?<=\. )‘(?=[A-Z][^‘]*?[a-z]’[a-z])", "", t)                         # stray opening quote before a sentence
    t = re.sub(r"(?<=[a-z]\.)[ \t]+(?=(?:A |Must have a )?[Vv]alid (?:\w+ )?[Dd]river)", "\n", t)           # licence: its own line
    """Rejoin list items that a comma split broke apart ("Knowledge of public" / "Scholar" / "Rural transport")
    and abbreviations split at their full stop ("Financial Management/B." / "Com in Accounting")."""
    out, joined = [], False
    for l in t.split("\n"):
        s = l.strip()
        if out and s:
            prev = out[-1].rstrip()
            adjective_start = len(s.split()) <= 4 and re.search(r"(?:al|ic|ive|ary)$", s)
            if joined and len(s.split()) <= 4 and not prev.endswith((".", ":")) and not s.endswith(":") and not adjective_start:
                out[-1] = prev + ", " + _lc(s)
                continue
            joined = False
            if re.search(r"(?:^|[\s/])[A-Z]\.$", prev) and re.match(r"(?:Com|Tech|Sc|Admin|Ed|Cur|Soc|Proc|Juris|A\b)", s):
                out[-1] = prev + s
                continue
            if JOIN_AFTER.search(prev) and not prev.endswith((".", ":")) and len(s.split()) <= 4:
                out[-1] = prev + ", " + _lc(s)
                joined = True
                continue
            if re.match(r"(?:Including|Particularly|Especially|Such as|E\.g\.)\b", s) and not prev.endswith((".", ":")):
                out[-1] = prev + ", " + _lc(s)          # "... tools" / "Including the Dashboard"
                continue
            last = prev.split(":")[-1].strip()
            if len(last.split()) <= 4 and re.search(r"(?:al|ic|ive|ary)$", last) and not prev.endswith((".", ":")):
                out[-1] = prev + ", " + _lc(s)
                joined = True                                          # "Regional and local political" / "Economic and social affairs"
                continue
            if re.match(r"(?:19|20)\d{2}\b(?!\s*[-/]\d)", s) and not prev.endswith((".", ":")):
                out[-1] = prev + ", " + s                              # "National Road Traffic Act" / "1996 (Act 93 of 1996)"
                continue
            if re.match(r"\d{4}\s*:", s) and not prev.endswith((".", ":")):
                out[-1] = prev + " " + s
                continue
        out.append(l)
    return "\n".join(out)


def fix_place(j):
    """No names in titles or places; tidy punctuation left in a location ("Services,; Goodwood", "Pretoria.")."""
    for k in ("job_title", "location"):
        if isinstance(j.get(k), str):
            j[k] = re.sub(r"\s+", " ", PERSON.sub("", j[k])).strip()
    loc = j.get("location")
    if not isinstance(loc, str):
        return
    m = re.search(r";\s*(?:I?R)?EQUI(?:RE|RM)\w*\b\s*:?\s*(.*)$", loc)   # "Groote Schuur Hospital; REQUIREMETNS Minimum ...", "EQUIREMENTS"
    if m and len(loc[:m.start()].strip()) > 2:
        if not (j.get("requirements") or "").strip():
            part = re.sub(r"\s*/\s*;\s*", " / ", re.sub(r"\s+and other places listed in the official advert$", "", m.group(1))).rstrip("…. /").strip()
            part = re.sub(r"^(?:Qualifications?|Minimum requirements)(?: and [Ee]xperience)?\s*:?\s*", "", part)
            part = re.sub(r"\s*;\s*(?=(?:plus|and|or)\b)", " ", part)
            part = re.sub(r"\s*;\s*", "\n", part)
            if re.search(r"\s(?:plus|and|or)$", part):         # cut off mid-sentence: "Matric plus…"
                part += " further requirements listed in the official advert."
            elif loc.endswith("…") or "and other places listed" in loc or not part.endswith("."):
                part += "\nThe full requirements are in the official advert."
            j["requirements"] = part
        loc2 = loc[:m.start()].strip(" ;,")
        j["about_role"] = (j.get("about_role") or "").replace(loc, loc2, 1)
        j["location"] = loc = loc2
    if re.fullmatch(r"\(([^()]+)\)", loc.strip()):
        loc2 = loc.strip()[1:-1].strip()
        j["about_role"] = (j.get("about_role") or "").replace(loc, loc2, 1)
        j["location"] = loc = loc2
    new = re.sub(r"\s*[,\-]\s*;\s*|\s*;\s*(?=[,)])", ", ", loc).replace(", )", ")")
    new = re.sub(r"[\s.,;]+$", "", new).strip()
    def _nested(m):                                                    # "(Mopani; District; (Vhembe Library); (X Library))"
        outside = set(re.findall(r"[a-z]{3,}", (m.string[:m.start()] + m.string[m.end():]).lower()))
        parts = []
        for p in (x.strip() for x in m.group(1).split(";")):
            if "(" in p or ")" in p:                                   # a centre in brackets: keep it unless named already
                p = p.strip("() ")
                w = set(re.findall(r"[a-z]{3,}", p.lower()))
                if not w or len(w & outside) / len(w) >= 0.6:
                    continue
            if p:
                parts.append(p)
        out = []
        for p in parts:
            if out and re.fullmatch(r"District|Municipality|Region|Office", p):
                out[-1] += " " + p
            else:
                out.append(p)
        return " (" + "; ".join(out) + ")" if out else ""
    new = re.sub(r"\s*\(((?:[^()]*\([^()]*\))+[^()]*)\)", _nested, new)
    for ac in re.findall(r"\(([A-Z]{2,5})\)", new):                     # "(CET) Colleges: KZN Cet College"
        new = re.sub(rf"\b{ac[0]}{ac[1:].lower()}\b", ac, new)
    new = re.sub(r"^These posts are based (?:on|at|in)\s+", "", new)          # "These posts are based on Technical and ..."
    new = re.sub(r"^Technical and Vocational Education and Training;\s*", "", new)
    new = re.sub(r"^\(([A-Z]{2,5})\)\s+", r"\1 ", new)
    new = re.sub(r"^(?:regional|district|head) offices?\s*:\s*", "", new)          # "regional offices: Limpopo Regional Office; ..."
    if ";" in new:                                                     # "...Museum (Vhembe District); (Mopani District Office)"
        segs = [x.strip() for x in new.split(";") if not re.fullmatch(r"[A-Z0-9]*\d[A-Z0-9]*(?:/[A-Z0-9]+){2,}", x.strip())]   # "2026/ACSR71/NW"
        keep = []
        for i, x in enumerate(segs):
            m = re.fullmatch(r"\(([^()]+)\)(.*)", x)
            if m and i:
                w = set(re.findall(r"[a-z]{3,}", m.group(1).lower()))
                rest = set(re.findall(r"[a-z]{3,}", " ".join(segs[:i]).lower()))
                if w and len(w & rest) / len(w) >= 0.6:
                    if m.group(2).strip():
                        keep[-1] += " " + m.group(2).strip()
                    continue
                x = (m.group(1) + " " + m.group(2)).strip()
            keep.append(x)
        new = "; ".join(keep)
    if new.startswith("(") and re.fullmatch(r"[();A-Za-z \-]+", new):          # "(Mopani District); (Waterberg District; ...)"
        new = re.sub(r"\s*;\s*", "; ", new.replace("(", "").replace(")", "")).strip("; ")
    new = re.sub(r"\s*\(\s*[Xx]\s*\d+\s*;?\s*Posts?\s*\)", "", new)            # "Kimberley (X1; Post); Seshego": before the ';' split
    new = re.sub(r"\s*\(\s*[Xx]\s*\d+\s*;?\s*Posts?\s*;\s*([^()]*)\)?\s*$", r"; \1", new)   # "Kimberley (X1; Post; Seshego)"
    new = re.sub(r"\s*\(\s*[Xx]\s*\d+\s*;?\s*Posts?\s+(and other places[^()]*)\)?\s*$", r" \1", new)
    new = re.sub(r"\s*\(\s*\)", "", new)                                 # "Joe Gqabi (); OR Tambo ()"
    if re.search(r"\(\s*;", new):                                          # "South Central (; Towoomba ...; Vhembe West)"
        new = re.sub(r"\s*\(\s*;", ";", new)
        new = re.sub(r"\)\s*$", "", new) if new.count(")") > new.count("(") else new
    new = re.sub(r"\s+-\s+\(", " (", new)                                 # "EL Museum - (KU-Gompo City)"
    new = re.sub(r"(?<=[a-z]) -(?=[A-Z])", " - ", new)                       # "Sekhukhune district -Lebowakgomo"
    new = re.sub(r"(?<=[a-z]) : (?=[A-Z])", ": ", new)                      # "Waterberg district : Roedtan"
    new = re.sub(r":\s*\(([^()]+)\)(?=;|$)", r": \1", new)                  # "Capricorn district: (Electrical)"
    new = re.sub(r"-\s*(?=,|;|$)", "", new)                                  # "Pinetown District-"
    new = "; ".join(re.sub(r"\s*\)$", "", x.strip()) if x.count(")") > x.count("(") else x.strip()
                    for x in new.split(";")) if ";" in new else new          # "Waterberg East );"
    new = re.sub(r"\s*\(\s*[Xx]\s*\d+\s*;?\s*Posts?\s*\)", "", new)            # "Thaba Nchu (X2; Posts)"
    new = re.sub(r"(?:FS\s+)?CSRT\s+\d+/\d+/\d{4}\s*", "", new)                     # refs inside the place list
    new = re.sub(r"\(([^()]*?)\s+X\s*\d+\s+Posts?\)", r"\1", new)                 # "(Botshabelo X1 Post)"
    new = re.sub(r"\bRef\.?\s*No\.?\s*", "", new)
    for _ in range(2):
        new = re.sub(r":\s*;\s*", ": ", new)                                     # "Motheo District:; Botshabelo"
        new = re.sub(r";\s*:\s*", "; ", new)                                     # "; : Petrusburg"
        new = re.sub(r";\s*;", ";", new)
    if ";" in new and all(re.fullmatch(r"\([^()]+\)", x.strip()) for x in new.split(";")):
        new = "; ".join(x.strip()[1:-1] for x in new.split(";"))           # "(Bloemfontein); (Thabo-Mofutsanyana)"
    new = re.sub(r"\bJOE Gqabi\b", "Joe Gqabi", new)
    new = re.sub(r"\bEms\b", "EMS", new)
    new = re.sub(r"\bWF\. ", "WF ", new)
    new = re.sub(r"\.\s*;", ";", new)                                          # "Matlala Hospital.; Evuxakeni"
    new = re.sub(r"\s*\[(\d+)\]", r" (\1 posts)", new)                     # "Pietersburg Hospital [2]"
    if new.count("[") != new.count("]"):                                 # "Ba-Phalaborwa (M) Ems [; Tzaneen"
        new = re.sub(r"\s*[\[\]]\s*(?=;|$)", "", new).replace(" [;", ";")
    new = re.sub(r":\s*;\s*", ": ", new)                                   # "Amathole DSC:; Amahlathi ..."
    if new.endswith("…") and new.count(";") >= 2:                       # a long list cut off by the source
        new = re.sub(r";?\s*[^;]*…$", "", new).rstrip(" ;,") + " and other places listed in the official advert"
    if new.count(")") > new.count("(") and new.endswith(")"):     # "Pretoria Head Office)"
        new = new[:-1].rstrip()
    elif new.count("(") > new.count(")"):                          # "Head Office (Pretoria"
        new = new + ")"
    if new != loc:
        j["location"] = new
        about = (j.get("about_role") or "").replace(loc, new, 1).replace(new + "..", new + ".")
        j["about_role"] = re.sub(r"(based in [^.\n]+?)\s+(This is|The stipend)", r"\1. \2", about, count=1)


DUTY_VERB = (r"provide|carry out|analyse|analyze|prepare|review|evaluate|research|ensure|quality assure|correct|proofread|"
             r"keep|study|compile|manage|maintain|monitor|conduct|develop|coordinate|co-ordinate|facilitate|liaise|"
             r"implement|draft|assist|support|attend|administer|render|oversee|identify|perform|capture|process|update|"
             r"verify|check|receive|record|file|arrange|plan|organise|organize|advise|investigate|report|submit|handle")


REQ_HEAD = (r"Knowledge|Training|Ability|Experience|Understanding|Familiarity|Proficiency|Strong|Good|Excellent|"
            r"Advanced|Basic|Sound|Analytical|Planning|Conceptualising|Innovative|Consistent|Committed|Customer|Detailed|"
            r"Intensive|Extensive|Systems|Technical|Hardworking|Reliable|Self-motivated|Must|Should|A valid|Valid|"
            r"Computer|Communication|Report|Problem|Project|Time|Interpersonal|\d+(?:\s*-\s*\d+)?\s+years")


def split_requirements(text):
    """'A Bachelor's degree in X, Training in MS Office, 5 years of experience ..., Knowledge of ...' on one line:
    one requirement per line."""
    out = []
    for line in (text or "").split("\n"):
        pieces = re.split(rf",\s+(?=(?:{REQ_HEAD})\b)", line)
        if len(pieces) < 4 and len(line) > 500:              # "...leadership Significant ... Extensive knowledge ..."
            pieces = re.split(rf"(?<=[a-z])(?<!\band)(?<!\bor)(?<!\bof)(?<!\bin)\s+(?=(?:{REQ_HEAD}|Significant|Ability|Experience|Sound|Facilitation|Good)\s)", line)
        if len(line) > 300 and len(pieces) >= 4 and all(len(p) >= 12 for p in pieces):
            out += [p.rstrip(" ,.") + "." for p in pieces]
        else:
            out.append(line)
    return "\n".join(out)


CAP_VERB = (DUTY_VERB.title() + r"|Drive|Champion|Conceptualise|Lead|Promote|Establish|Design|Create|Deliver|Execute|"
            r"Define|Direct|Participate|Undertake|Investigate|Collaborate|Deploy|Complete|Perform|Receive|Render")


FUNC_WORDS = {"to", "and", "or", "the", "of", "a", "an", "will", "shall", "must", "should", "can", "may", "be", "&", "/",
              "on", "for", "in", "with", "by", "at", "from", "into", "under", "efficient", "effective", "in."}
AMBIG_VERBS = {"Plan", "Support", "Research", "Management", "Control", "Process", "Report", "Record", "Service", "Supply"}


def split_duties(text):
    """A whole duties list written as one comma-separated paragraph ('provide support ..., carry out research ...,
    prepare and compile legal opinions, ...' or '..., Develop and review frameworks, Manage staff'): one duty per line."""
    out = []
    for line in (text or "").split("\n"):
        if ";" in line or re.search(r"(?:^|\s)\d{1,2}\.\s", line):
            out.append(line)
            continue
        line = re.sub(rf"(?<=[a-z]{{2}}\.) ({DUTY_VERB}) (?=[a-z])", lambda m: " " + m.group(1)[:1].upper() + m.group(1)[1:] + " ", line)
        sent = re.split(rf"(?<=[a-z]{{2}}\.|[A-Z]{{2}}\.)\s+(?=(?:{CAP_VERB}|Supervision)\s+[a-z(A-Z])", line)  # "... in the CF. Monitor the ..."
        if len(sent) >= 2 and all(len(p) >= 20 for p in sent) and not re.search(r"\b(?:e\.g|i\.e|etc)\.$", sent[0]):
            out += [split_duties(p) for p in sent]
            continue
        heads = re.split(r",\s+(?=[A-Z][a-z]+(?: [A-Za-z]+)?:\s+[A-Z])", line)     # "Planning: ..., Budgeting: ..., Reporting: ..."
        if len(heads) >= 3 and all(len(p) >= 30 for p in heads):
            out += [split_duties(p[:1].upper() + p[1:].rstrip(" ,.") + ".") for p in heads]
            continue
        caps = re.split(rf",\s+(?=(?:{CAP_VERB})\s+(?!and\b|or\b)[A-Za-z(])", line)
        two = len(caps) == 2 and all(len(p) >= 40 for p in caps)   # "..., at the beginning of each shift, Provide accurate ..."
        ok = False
        if len(caps) < 3 and not two and len(line) > 50:     # items run together with no commas at all
            nc, last = [], 0                                 # split only after a lowercase word ("transport Coordinate"),
            for m in re.finditer(rf"(?<=[a-z0-9)])\s+(?=(?:{CAP_VERB}|Improve|Formulate|Responsible|The management|The overall|Supervision(?= of))\s+[a-z(])", line):
                prev = re.search(r"(\S+)$", line[:m.start()]).group(1)
                nxt = line[m.end():].split(" ", 1)[0]
                if prev[:1].isupper() or prev.lower() in FUNC_WORDS or prev.lower().rsplit("/", 1)[-1] in FUNC_WORDS \
                        or nxt in AMBIG_VERBS:
                    continue                                 # not inside a name ("(a) Animal Research"), not "to Monitor"
                nc.append(line[last:m.start()]); last = m.end()
            nc.append(line[last:])
            if len(line) > 500 or len(nc) >= 4 or (len(nc) >= 2 and all(len(p) >= 20 for p in nc)):
                caps, ok = nc, len(nc) >= 2
        if not ok and not two and not (len(caps) >= 3 and all(len(p) >= 15 for p in caps)):
            caps = [line]
        for piece in caps:
            parts = re.split(rf"[,.]\s+(?=(?:{DUTY_VERB})\s+(?!and\b|or\b)[a-z(])", piece, flags=re.I)
            if not (len(piece) > 400 and len(parts) >= 5 and all(len(p) >= 20 for p in parts)):
                parts = [piece]
            if len(caps) == 1 and len(parts) == 1:
                out.append(line)
            else:
                out += [p[:1].upper() + (p[1:].rstrip(" ,") if p.rstrip().endswith(":") else p[1:].rstrip(" ,.") + ".")
                        for p in parts if p.strip()]
    return "\n".join(out)


def unglue(text):
    """'Computercomputer literacy': a word pasted twice. Also 'Abet Level 4' -> 'ABET Level 4', and
    'Driver’s license.3 years’ experience' (two items glued at the full stop)."""
    text = re.sub(r"\bAbet\b", "ABET", text or "")
    text = re.sub(r"(?:(?<=SAQA)|(?<=[A-Za-z0-9]\)))\.([A-Za-z])(?=[a-z]*[ :])", lambda m: ".\n" + m.group(1).upper(), text)   # "SAQA.at least", "1999).Skills"
    text = re.sub(r"(?<=[A-Z])\.(?=(?:At least|A minimum|Minimum of|Experience)\b)", ".\n", text)        # "Grade A/B.At least 03 years"
    text = re.sub(r"\bSAQA (?=A qualification|Qualification as|An? (?:[Dd]iploma|[Dd]egree|relevant)|Valid driver)", "SAQA.\n", text)
    text = re.sub(r"(?<=\w) ,(?=[A-Za-z])", ", ", text)
    text = re.sub(r"\bGrade(\d)\b", r"Grade \1", text)
    text = re.sub(r"\b(Skills|Knowledge|Qualifications?) [Aa]nd\.?\s*\n\s*(Competencies|Skills|Knowledge|Experience):?", r"\1 and \2:", text)
    text = re.sub(r"\bLegislative[.,]?\s*\n?\s*Requirements\s*:?\s*", "Legislative requirements: ", text)
    text = re.sub(r"\bCore\s*(?:&|and)\s*Process(?:es)?\.?\s*\n?\s*Competencies\s*:?", "Core and Process Competencies:", text)
    text = re.sub(r"(?<=\))\.(?=\d)", ".\n", text)                                       # "(AEA).3 Years’ experience"
    text = re.sub(r"(?<=level \d)\.(?=[A-Z])", ".\n", text, flags=re.I)                 # "NQF level 4.NQF level 6"
    text = re.sub(r"(?m)^(Grade [1-3A-C]):?\s*\n(?=\d)", r"\1: ", text)                 # "Grade C:" / "33 years and above ..."
    text = re.sub(r"(?m)^\[(?=[^\]\n]*$)", "", text)                                   # "[Reconcile patients’ statistics."
    text = re.sub(r"(?<=[ .])\[(?=[A-Z][^\]\n]*$)", "", text, flags=re.M)
    text = re.sub(r"\bDe[lL](?= and Compensation Fund)", "DEL", text)
    text = re.sub(r"\bTradesmen AIDS\b", "Tradesmen", text)
    text = re.sub(r"\bSupply Cain\b", "Supply Chain", text)
    text = re.sub(r"\b([Ww]alk) - (ins?)\b", r"\1-\2", text)
    text = re.sub(r"\b(Labour|Time|Cost) - [Ss]aving\b", r"\1-Saving", text)
    text = re.sub(r"(?<=level \d\.) (an?|the) ", lambda m: "\n" + m.group(1).title() + " ", text)   # "NQF level 4. an undergraduate"
    text = re.sub(r"(?<=added advantage) (?=[A-Z][a-z]+ )", ".\n", text)                # "... added advantage Computer literacy ..."
    text = re.sub(r"(MS Outlook, [Ww]ord)\s*\n\s*(Excel and PowerPoint)", r"\1, \2", text)
    text = re.sub(r"[ .]+(?=Shortlisted candidates)", ".\n", text)  # "Skills and.\nCompetencies:"
    text = re.sub(r"(?<=\.)\s+(knowledge and skills|skills and competencies|knowledge, skills and competencies)\s*:\s*",
                  lambda m: "\n" + m.group(1).title().replace(" And ", " and ") + ":\n", text, flags=re.I)
    text = re.sub(r"(?<=\d{4})\.(?=[A-Z][a-z]{3,})", ".\n", text)                     # "Act 15 of 1973.Good interpersonal"
    text = re.sub(r"\betc\. (?=[A-Z][a-z])", "etc.\n", text)                            # "Grievance procedure etc. Good communication"
    text = re.sub(r"(experience)\n((?:Knowledge and Skills|Knowledge|Skills):?)\n(as an? [^\n]+)",
                  lambda m: m.group(1) + " " + m.group(3)[:1].lower() + m.group(3)[1:] + "\n" + m.group(2), text, flags=re.I)                                                    # heading put between "experience" and "As an Artisan"
    text = re.sub(r"(?<=[a-z]{2}\.) (sound|good|ability|knowledge|basic|able|computer|excellent|strong) ",
                  lambda m: "\n" + m.group(1).title() + " ", text)                    # "independently. sound understanding"
    text = re.sub(r"(?<=[a-z]):\.$", ".", text, flags=re.M)                              # "at facility level:."
    text = re.sub(r"(?:(?<=[a-z]{2})|(?<=/s))\.(?=(?:PhD|[A-Z][a-z]{3,}|[A-Z]{2,}(?=[(/]))\b)", ".\n", text)   # "publication/s.PhD", "management.CA(SA)"                                 # "face value documents ,Perform"
    text = re.sub(r"(?<=\w) \.(?=[A-Z][a-z])", ".\n", text)                            # "or equivalent .Exposure in ..."
    text = re.sub(r"(?<=experience) (?=Driving test)", ".\n", text)
    text = re.sub(r"(?m)^(Skills|Knowledge|Competencies)\.$(?=\n\S)", r"\1:", text)
    text = re.sub(r"(?<=[a-z])’(?:s-)?ordinate\b", ".\nCo-ordinate", text)                # PDF lost ". Co" ("schools’ordinate")
    text = re.sub(r"(?<=\d)\.(?=(?:Implementation|Implement|Manage|Management|Provide|Provision|Ensure|Develop|Coordinate|Monitor|Prepare)\b)", ".\n", text)
    text = re.sub(r"(?<=[A-Za-z’'])\s?\.(?=\d+(?:\s*-\s*\d+)?\s*(?:years?|months?)\b)", ".\n", text)
    text = re.sub(r"\b([A-Za-z]{4,})(\1)\b", r"\1", text or "", flags=re.I)
    def one(m):                                         # "At least at least" (not "from time to time to", "one on one")
        p = m.group(1)
        if re.match(r"(?i)(?:to|on|by|from|for|in)\b", p) or \
                re.search(r"(?i)\b(?:time|day|one|step|side|back|face|hand|end|door|year|month|week|case|point|place|"
                          r"page|row|line|dollar|rand|bit)\s+(?:to|on|by|after|for|in)$", p):
            return m.group(0)
        return p
    return re.sub(r"\b((?:\w+ ){1,2}\w+) \1\b", one, text, flags=re.I)


def join_slash(text):
    """'... Business Management /' / 'Investment / Finance / Economics /': a list cut at its slashes."""
    text = re.sub(r"/\s*;\s*", "/ ", text or "")
    return re.sub(r"\s*/\s*\n\s*(?=\S)", " / ", text)


def drop_repeats(text, short=False):
    """The same duty listed twice ('Design, implement and oversee ...' under two headings): keep it once.
    A heading in front of the repeat ('Customer Care & Experience Management: Design ...') stays as a heading."""
    norm = lambda x: re.sub(r"[^a-z0-9 ]", "", x.lower())
    out, seen = [], []
    for line in (text or "").split("\n"):
        m = re.match(r"([A-Z][^:]{3,80}):\s+(.+)$", line)
        body = m.group(2) if m else line
        w = set(norm(body).split())
        nums = tuple(re.findall(r"\d+", body))
        dup = len(w) >= 6 and any(n == nums and len(w & x) / len(w | x) >= 0.85 for x, n in seen)
        wl = set(norm(line).split())
        if short and 2 <= len(wl) < 6 and not line.endswith(":") and not re.fullmatch(
                r"\W*(?:(?:more|less) than |at least |minimum (?:of )?)?\d+\+?\s*(?:-\s*\d+\s*)?years?\W*", line, re.I):
            if any(n == nums and wl == x for x, n in seen):  # a company advert that repeats its lists
                continue
            seen.append((wl, nums))
        if dup:
            if m:
                out.append(m.group(1))
            continue
        if len(w) >= 6:
            seen.append((w, nums))
        out.append(line)
    if short:                                           # a heading repeated with nothing new under it
        heads, keep = set(), []
        for i, line in enumerate(out):
            nxt = out[i + 1] if i + 1 < len(out) else ""
            if line.endswith(":") and len(line) < 60 and (not nxt or nxt.endswith(":") and len(nxt) < 60) and line in heads:
                continue
            if line.endswith(":"):
                heads.add(line)
            keep.append(line)
        out = keep
    return "\n".join(out)


def join_tech(text):
    """'...Microsoft development framework.' / 'NET, ASP.' / 'Java, ...': the scraper split '.NET' and 'ASP.'"""
    text = re.sub(r"\.\n(NET\b)", r" .\1", text or "")
    return re.sub(r"\b(ASP|VB)\.\n(?=[A-Z])", r"\1.NET, ", text)


def split_sentences(text):
    """'Grade 10 or ABET. Good verbal and written communication. Customer service orientation.' is a list
    written on one line: one item per line, like every other advert."""
    out = []
    for line in (text or "").split("\n"):
        parts = [x for x in re.split(r"(?<=[a-z)])\.\s+(?=[A-Z])", line.strip()) if x]
        if len(parts) >= 3 and all(len(x) <= 90 for x in parts) and ":" not in line and not re.search(r"\b(?:e\.g|i\.e|etc|No|St)\.\s", line):
            out += [x.rstrip(".") + "." for x in parts]
        else:
            out.append(line)
    return "\n".join(out)


def _same(a, b):
    """Equal apart from spaces and blank lines (line breaks still count: they split items on the page)."""
    n = lambda x: "\n".join(l.strip() for l in re.sub(r"[ \t]+", " ", x).split("\n") if l.strip())
    return n(a) == n(b)


def clean_job(j):
    """Clean until nothing changes: some fixes only see their input after another fix has run, and the
    nightly build cleans once, so a single pass left known problems on the live pages."""
    import copy, json as _json
    for _ in range(4):
        before = _json.dumps(j, sort_keys=True, ensure_ascii=False)
        j = _clean_once(j)
        if _json.dumps(j, sort_keys=True, ensure_ascii=False) == before:
            break
    return j


def _clean_once(j):
    fix_title(j)
    scanned = "kznhealth" in (j.get("source_url") or "")      # PDFs read with OCR
    if scanned:
        unscramble_apply(j)
    fix_reference(j)
    fix_ref_without_number(j)
    fix_ref_repeat(j)
    fix_duties_in_requirements(j)
    for k in TEXT:
        v = j.get(k)
        if isinstance(v, str) and v:
            new = strip_people(v)
            new = GLYPHS.sub("\n", new)
            if k != "about_role":
                new = re.sub(r"(?<=[a-z.])\s+[·•]\s+(?=[A-Z])", "\n", new)          # "the received quotation. · Issue purchase order"
            if scanned:
                new = strip_ocr(new)
            if k == "about_role":
                new = fix_apply(new, scanned)
            else:
                new = re.sub(r"^\s*\(key result areas?/outputs?\)\s*:\s*", "", new, flags=re.I | re.M)
                new = re.sub(r"\A\s*(?:Key\s+)?(?:Responsibilities|Duties|Requirements)\s*:?\s+(?=[A-Z])(?!Analysis|Gathering|Engineering|Management|Elicitation)", "", new)   # own heading
                new = re.sub(r"^(?:Required|Essential|Ability|Advantageous|PLUS|Plus|Job)\.?\s*$\n?", "", new, flags=re.M)   # stray word
                new = re.sub(r"\s+PLUS\.?\s*$", ".", new, flags=re.M)                       # "Grade 12 (Senior Certificate) PLUS."
                new = re.sub(r"^PLUS\s+(?=[A-Za-z])", "", new, flags=re.M)                      # "PLUS A Pre-entry SMS certificate"
                new = re.sub(r"^(?:Knowledge|Core [Aa]nd Process)\.\s*$\n?", "", new, flags=re.M)     # a heading cut off its list
                new = re.sub(r"(?<=[a-z)])\.,\s*", ", ", new)                                       # "equipment., Facilitate"
                new = re.sub(r"\.\.$", ".", new, flags=re.M)
                new = drop_repeats(split_sentences(join_fragments(join_tech(join_slash(unglue(new))))),
                                   short=not re.match(r"PSV-|KZN", str(j.get("id", ""))))
                if k == "responsibilities":
                    new = split_duties(new)
                if k == "requirements":
                    new = split_requirements(new)
                if k == "requirements" and str(j.get("id", "")).startswith("PSV-"):
                    new = join_words(new)
            new = tidy(new)
            if not _same(new, v):          # only real changes: whitespace alone would void the written post
                j[k] = new
    HEAD = (r"(?:Personal Attributes|Knowledge and Skills|Skills and Competencies|Knowledge, Competencies and Skills|"
            r"Competencies|Skills|Knowledge|Core competencies|Inherent requirements(?: of the job)?|"
            r"Qualifications? and Experience)\s*[:.]?")
    if j.get("responsibilities"):                           # "Strategic Planning" / "Provide inputs to ...": a heading on its own line
        L = j["responsibilities"].split("\n")         # joined only when the heading has a single item under it
        head = lambda x: re.fullmatch(rf"(?!(?:{CAP_VERB})\b)[A-Z][a-z]+(?: [A-Z][a-z]+){{0,2}}:?", x.strip()) is not None
        item = lambda x: re.match(rf"(?:{CAP_VERB}|Transport|Carry|Take|Clean|Perform|Load)\b(?! reports)", x.strip()) is not None
        out, i = [], 0
        while i < len(L):
            if head(L[i]) and i + 1 < len(L) and item(L[i + 1]) and (i + 2 >= len(L) or head(L[i + 2])
                                                                        or re.match(r"[A-Z][a-z]+(?: [A-Z][a-z]+){0,2}: \S", L[i + 2].strip())):
                out.append(L[i].strip().rstrip(":") + ": " + L[i + 1].strip()); i += 2
            else:
                out.append(L[i]); i += 1
        j["responsibilities"] = "\n".join(out)
    resp = j.get("responsibilities") or ""
    if re.match(r"(?:(?:Competencies and )?Behaviou?rs?\b[^\n]*|Speciali[sz]ed Requirements):\n", resp, re.I):    # TFG: behaviours are not duties
        j["requirements"] = ((j.get("requirements") or "").rstrip() + "\n" + resp).strip()
        j["responsibilities"] = ""
    for k in ("requirements", "responsibilities", "about_role"):
        if j.get(k):                                        # "Qualifications & Exprience" (TFG heading typo)
            j[k] = re.sub(r"\bExprience\b", "Experience", j[k])
    if j.get("about_role"):
        j["about_role"] = re.sub(r"\s+\|\s+((?:Fixed[- ]term |Temporary )?Contract|Temporary|Part[- ]time)(?=, based|\.)", r" (\1)", j["about_role"], count=1, flags=re.I)
    if j.get("about_role") and not re.match(r"PSV-|KZN", str(j.get("id", ""))):
        lines = j["about_role"].split("\n")                 # "Safety:" / "Performance and Delivery:" left over from the duties' headings
        while len(lines) > 1 and re.fullmatch(r"[A-Z][\w&,/ ]{2,40}:", lines[-1].strip()):
            lines.pop()
        j["about_role"] = "\n".join(lines)
    about = (j.get("about_role") or "").split("\n")
    k = next((i for i, l in enumerate(about) if re.fullmatch(r"Performance and Delivery:?", l.strip())), None)
    if k:                                                   # Valterra: the duties under "Safety" / "Performance and Delivery"
        if re.match(r"Safety:", about[k - 1]) and k > 1:
            k -= 1
        elif k > 2 and about[k - 2].strip() == "Safety:":
            k -= 2
        tail = [l for l in about[k:] if not re.match(r"This role is (?:at|in)\b", l)]
        stay = [l for l in about[k:] if re.match(r"This role is (?:at|in)\b", l)]
        j["about_role"] = "\n".join(about[:k] + stay)
        j["responsibilities"] = "\n".join(tail + ([j["responsibilities"]] if j.get("responsibilities") else []))
    if str(j.get("id", "")).startswith("eskom_") and j.get("responsibilities"):
        # Eskom files its "Skills and Competencies Required" lists under the duties, before or after "Key Responsibilities"
        sep = "; " if "; " in (j.get("requirements") or "") else "\n"
        j["responsibilities"] = re.sub(r"(?<=\w) o (?=[A-Z])", "\n", j["responsibilities"])     # "Behavioural o Integrity o Honesty"
        if j.get("requirements"):
            j["requirements"] = re.sub(r"(?<=\w) o (?=[A-Z])", "\n", j["requirements"])
        j["responsibilities"] = re.sub(r"(?<=\))\n(?=[a-z])", " ", j["responsibilities"])        # "...(SHEQS)\nrequirements"
        parts = re.split(r"(?:;\s*|\n|^)(?=(?:Key Responsibilities|Key Perf?ormance Areas|Key Requirements|"
                         r"(?:Skills and )?Competencies(?: Required)?):?(?:;|\n|$))", j["responsibilities"])
        duties, skills = [], []
        for i, part in enumerate(parts):
            part = part.strip("; \n")
            if not part:
                continue
            if re.match(r"Key (?:Responsibilities|Requirements|Perf?ormance Areas):?(?:;|\n|$)", part):
                duties.append(re.sub(r"^Key (?:Responsibilities|Requirements|Perf?ormance Areas):?[;\n]\s*", "", part))
            elif re.match(r"(?:Skills and )?Competencies|(?:\d\.\s*)?(?:Behaviou?ral|Leadership):?(?:;|\n)", part) and len(parts) > 1:
                skills.append(part)
            else:
                duties.append(part)
        if skills and duties:
            j["requirements"] = ((j.get("requirements") or "") + sep + sep.join(skills)).strip("; \n")
            j["responsibilities"] = sep.join(duties)
        if j.get("requirements"):
            j["requirements"] = re.sub(r"(?:(?<=;)|(?<=\n)|^)\s*Disclaimer:?\s*(?:;\s*|\n|$)", "", j["requirements"]).strip("; \n")
        for k in ("requirements", "responsibilities"):     # Eskom's sub-headings ("Behavioural", "Knowledge", "Skill") shown as headings
            if j.get(k):
                j[k] = re.sub(r"(?:(?<=; )|(?<=\n)|^)(?:\d\.\s*)?(Behaviou?ral|Leadership|Knowledge|Skills?|Skills and Competencies(?: Required)?|"
                              r"Competencies(?: Required)?|Qualifications?(?:\(s\))?|(?:Related |Minimum )*(?:Minimum )?(?:Related )?Experience|"
                              r"Professional Registration(?: Body)?|Minimum Requirements|Related Minimum Requirements|Additional requirements)"
                              r"(?=\s*(?:;|\n|$))", r"\1:", j[k])
                j[k] = re.sub(r"::", ":", j[k])
        for k in ("requirements", "responsibilities"):     # a sentence broken over two items: "...to ensue effective; implementation of ..."
            if j.get(k):
                j[k] = re.sub(r"(?<=[a-z,]);\s*(?=[a-z])", " ", j[k])
                j[k] = re.sub(r"\b(NQF\s?\d)with\b", r"\1 with", j[k])
    if str(j.get("id", "")).startswith("eskom_") and ((j.get("location") or "") in ("International", "South Africa", "") or
                                                     (j.get("location") or "") in PROVINCES):
        m = re.search(r"Location: ([^\n]+)", j.get("about_role") or "")
        place = next((x.strip() for x in re.split(r"[,/]|\s-\s", m.group(1)) if province_of(x.strip()) in PROVINCES and
                      not re.search("|".join(PROVINCES) + r"|Province", x, re.I)), "") if m else ""
        if "Megawatt Park" in place:
            place = "Sunninghill"
        if place:                                           # "International" for a post at Megawatt Park, Sunninghill
            j["location"], j["province"] = place, province_of(place)
        elif j.get("location") in ("International", "South Africa") and j.get("province") in PROVINCES:
            j["location"] = j["province"]
    if str(j.get("id", "")).startswith("eskom_") and re.search(r"(?:Task Grade|Area of specialization|Business Unit):", j.get("about_role") or ""):
        a = re.sub(r"\s+(?=(?:Position/Task Grade|Task Grade|Area of specialization|Department|Business Unit|Location|"
                   r"Reference [Nn]umber|Closing Date|Division):\s?)", "\n", j["about_role"])    # one Eskom label per line
        a = re.sub(r"(?m)^(Task Grade|Position/Task Grade):(?=\S)", r"\1: ", a)
        a = re.sub(r",?\s+(?=Division:\s)", "\n", a)
        a = re.sub(r"(?m)^((?:Position/Task Grade|Task Grade|Area of specialization|Department|Division|Business Unit|Location|Reference [Nn]umber):[^\n]*?)\s*[,;.]\s*$", r"\1", a)
        a = re.sub(r"(?m)^Closing Date: [^\n]*\n?", "", a)       # the closing date is shown above, from the portal
        j["about_role"] = re.sub(r"(?m)^Position: [^\n]*\n", "", a)       # the title again
    for k in ("requirements", "responsibilities"):
        if j.get(k):                                        # Eskom "o Qualification(s)" / "• B Sc ...", lines kept apart by "; "
            r = re.sub(r"(?m)(?:^|(?<=; ))[o•]\s+(?=[A-Z(])", "", j[k])
            r = re.sub(r"\n(?:Our GBV Stand|\S+ Platinum takes a stand against gender-based violence)[^\n]*", "", r)
            r = re.sub(r"(?:\n|;\s*)Disclaimer:?\s*$", "", r)
            r = re.sub(r"\b([Ee])xperiance\b", r"\1xperience", r)
            r = re.sub(r"(?<=with)(?:\n|;\s*)(?=\d+ credits)", " ", r)                  # "at NQF6 with\n240 credits"
            j[k] = re.sub(r"\n(?=\([A-Z]{3,}\) as\b)", " ", r)          # "...Professionals\n(SACPCMP) as a Professional ..."
    if j.get("requirements"):
        j["requirements"] = re.sub(r"\bSap erp\b", "SAP ERP", j["requirements"])
        j["requirements"] = re.sub(r"(?<=[a-z]) (?=Able to [a-z])", "\n", j["requirements"])   # "...Clothing Industry Able to operate"
    for k in TEXT:
        if isinstance(j.get(k), str):
            j[k] = re.sub(r"\bPrefrence\b", "Preference", j[k])
    if j.get("about_role"):
        j["about_role"] = re.sub(r"\((\d)ohrs?\)", r"(\g<1>0hr)", re.sub(r"\bC ape\b", "Cape", j["about_role"]))
    role = re.split(r" - ", j.get("job_title") or "")[0].strip()
    about = j.get("about_role") or ""
    about = about.replace("is hiring a Talent Pooling: ", "is hiring a ").replace("is hiring a Talent Pool: ", "is hiring a ")
    m = re.fullmatch(r"(.+?) Talent Pipeline", role)
    if m and f"is hiring a {role}" in about:                # "TFG is hiring a Planning Talent Pipeline"
        about = about.replace(f"is hiring a {role}", f"is building a talent pool for {m.group(1).lower()} posts", 1)
    j["about_role"] = about
    segs = [x.strip() for x in (j.get("job_title") or "").split(" - ")]
    TFG_BRANDS = r"Jet|Foschini|@[Hh]ome|Exact|Markham|Sportscene|Totalsports|Sterns|American Swiss.*|Volpes|Relay Jeans|The Fix|" \
                 r"Sneaker Factory|JD Sports|Fabiani|Coricraft|Dial a Bed|Prestige Clothing|Cotton Traders|G-Star RAW|1896 Jewellery|hi|Hi|TFG"
    if j.get("employer") == "TFG" and len(segs) == 3 and not re.fullmatch(TFG_BRANDS, segs[1]) and segs[2] in PROVINCES and (j.get("location") or "") == segs[2] \
            and f"TFG ({segs[1]}) is hiring" in about:        # "Store Manager - Vangate - Western Cape": Vangate is the mall
        about = about.replace(f"TFG ({segs[1]}) is hiring", "TFG is hiring", 1).replace(f"based in {segs[2]}", f"based in {segs[1]}", 1)
        j["about_role"], j["location"] = about, segs[1]
    m = re.search(r"\bis hiring an? (.+?)(?=, based| in |\.|$)", about.split("\n")[0])
    if role and m and m.group(1) != role and m.group(1).lower() == role.lower():   # "a Head Of Mechanic" for "Head of Mechanic"
        j["about_role"] = about.replace(m.group(0), m.group(0).replace(m.group(1), role), 1)
    j["about_role"] = re.sub(r"^TFG \(TFG\) is hiring", "TFG is hiring", j.get("about_role") or "")
    if "(Talent Pipeline)" in (j.get("location") or ""):  # "Canal Walk, Western Cape (Talent Pipeline)": the note says it
        j["about_role"] = j["about_role"].replace(j["location"], j["location"].replace(" (Talent Pipeline)", ""), 1)
        j["location"] = j["location"].replace(" (Talent Pipeline)", "")
    about = j["about_role"]
    m = re.match(r"(?:TFG|.+?) \((.+?)\) is hiring", about)
    if m and re.search(r"\s-\s*[A-Z]", m.group(1)):            # "TFG (Sneaker Factory -Philippi)": the brand, not the store
        brand = re.split(r"\s-\s*", m.group(1))[0].strip()
        j["about_role"] = (j.get("about_role") or "").replace("(" + m.group(1) + ")", "(" + brand + ")", 1)
    for k in ("requirements", "responsibilities"):          # "...and will" / "require weekends": a line broken mid-sentence
        if j.get(k):
            j[k] = re.sub(r"(?<=[a-z,])\n(?=[a-z])", " ", j[k])
    body = " ".join(str(j.get(k) or "") for k in TEXT)
    if re.search(r"not an active vacancy|join our talent pool|talent pool for future", body, re.I) or \
            re.search(r"^Talent Pool|\bTalent Pool\)|\(Talent Pipeline\)|Talent Pipeline\b(?! Manag)", j.get("job_title") or "", re.I):
        note = "This is a talent pool for future roles, not an open vacancy."
        about = j.get("about_role") or ""
        if note not in about and "talent pool" not in about.split("\n")[0].lower():   # TFG "Please note: This is not an active vacancy ..."
            first, _, rest = about.partition("\n")
            j["about_role"] = first + "\n" + note + ("\n" + rest if rest else "")
    for k in ("requirements", "responsibilities"):          # "Planning and Implementation of." / "Skills Development Interventions"
        if j.get(k):
            j[k] = re.sub(rf"\b(of|the|with)\.\n(?!(?:{CAP_VERB})\b)(?=[A-Z][a-z])", r"\1 ", j[k])
            j[k] = re.sub(rf"(?<=[a-z]) (and|of|the|with|for)\n(?!(?:{CAP_VERB})\b)(?=[A-Z][a-z])", r" \1 ", j[k])   # "Capacity Building and" / "Skills ..."
    if j.get("requirements"):                               # "Knowledge of relevant Public Service Acts" / "Regulations and frameworks"
        j["requirements"] = re.sub(r"\bActs\s*\n\s*Regulations and frameworks\b", "Acts, regulations and frameworks", j["requirements"])
        j["requirements"] = re.sub(r"(?m)^-\s*(?=[A-Z])", "", j["requirements"])          # "-Assets Management procedures"
        j["requirements"] = re.sub(r"\bGrade(\d{1,2})\b", r"Grade \1", j["requirements"])      # "Grade10/ABET"
        j["requirements"] = re.sub(r"\bKnowledge,\s+(?=Knowledge of)", "", j["requirements"])
        j["requirements"] = re.sub(r"(?<=[a-z])\s+\|\s+(?=[A-Z])", "\n", j["requirements"])         # "community structures | Good communication"
        j["requirements"] = re.sub(r"(?<!\d)\s*\.(?=\d{1,2}\s*(?:-\s*\d+\s*)?years)", ".\n", j["requirements"])   # "(NQF level and credits) .3 years' experience"
        j["requirements"] = re.sub(r"(?<=[a-z])(?<!\band)(?<!\bor)(?<!\bwith)(?<!\bplus)(?<!\bas) (?=A valid driver|Valid (?:unendorsed )?(?:[Cc]ode|driver))", ".\n", j["requirements"])   # "...should be supervisory A valid driver's licence"
        j["requirements"] = re.sub(r"(?<=[a-z]{3})\.\s+(?=\d{1,2}\s*(?:-\s*\d+\s*)?years)", ".\n", j["requirements"])   # "majoring in Finance. 5 years' experience"
        j["requirements"] = re.sub(r"(?<=[a-z]) (?=(?:Basic|Sound|Good|Excellent|Strong) (?:knowledge|understanding|communication)\b)", ".\n", j["requirements"])   # "...require it Basic knowledge of"
        j["requirements"] = re.sub(r"\b(Post[- ]?Graduate|Advanced|National|Higher)\s*\n\s*(Diploma|Degree|Certificate)\b", r"\1 \2", j["requirements"])
        j["requirements"] = re.sub(r"(?<=[a-z]{3})\.\s+(must|should|candidates|applicants)\b", lambda m: ".\n" + m.group(1).capitalize(), j["requirements"])   # "Animal Health. must be registered"
        j["requirements"] = re.sub(r"(?m)^(Knowledge|Skills|Competencies)\s*:\s*(?=\1\b)", "", j["requirements"])   # "Knowledge: Knowledge and ..."
    if j.get("requirements"):                               # "LLB/B." / "Iuris/B.Proc": a degree name cut at its full stop
        j["requirements"] = re.sub(r"(?<=/)([A-Z])\.\n(?=[A-Z][a-z]+)(?!At least|Minimum|Experience)", r"\1.", j["requirements"])
    if j.get("requirements"):                               # "MS Outlook, word" / "Excel and PowerPoint" / "Literacy in virtual ..."
        j["requirements"] = re.sub(r"(MS Outlook, [Ww]ord)\s*\n\s*(Excel and PowerPoint)\s*\n\s*(Literacy in virtual meeting platforms)?",
                                   lambda m: m.group(1) + ", " + m.group(2) + (", " + m.group(3)[0].lower() + m.group(3)[1:] if m.group(3) else ""),
                                   j["requirements"])
    for k in ("requirements", "responsibilities"):          # a heading left with nothing under it ("Personal Attributes")
        lines = (j.get(k) or "").rstrip().split("\n")
        while len(lines) > 1 and re.fullmatch(HEAD, lines[-1].strip(), flags=re.I):
            lines.pop()
        lines = [l for i, l in enumerate(lines)             # a heading straight after another heading
                 if not (i + 1 < len(lines) and re.fullmatch(HEAD, l.strip(), flags=re.I)
                         and re.fullmatch(HEAD, lines[i + 1].strip(), flags=re.I))]
        if "\n".join(lines) != (j.get(k) or "").rstrip():
            j[k] = "\n".join(lines)
    fix_salary(j)
    fix_salary_line(j)
    fix_closing(j)
    fix_place(j)
    fix_location(j)
    if ";" in (j.get("location") or ""):                    # "Mopani West; Head Office; Mopani West": each place once
        seen, segs = set(), []
        for seg in j["location"].split(";"):
            if seg.strip().lower() not in seen:
                seen.add(seg.strip().lower()); segs.append(seg.strip())
        if "; ".join(segs) != j["location"]:
            j["about_role"] = (j.get("about_role") or "").replace(j["location"], "; ".join(segs))
            j["location"] = "; ".join(segs)
    fix_ref_in_location(j)
    if re.fullmatch(r"R\s?\d{1,2}(?:,\d{3})?", (j.get("salary") or "").strip()):      # "R1,395": the figure was cut off in the PDF
        j["about_role"] = re.sub(r",? paying " + re.escape(j["salary"]) + r"(?=\.)", "", j.get("about_role") or "")
        j["salary"] = ""
    if j.get("employer") == "TFG" and j.get("location"):
        from sa_places import province_of as _prov
        town = _prov(j["location"].split(",")[0])
        if town and town != j.get("province") and town not in j["location"]:
            j["location"] = j["location"].replace(j.get("province") or "\0", town) if j.get("province") else j["location"]
            j["province"] = town                                              # "Groblersdal Mall, Gauteng": the feed's region was wrong
    if j.get("location"):
        j["location"] = re.sub(r"\s*;\s*;+", ";", j["location"]).strip(" ;,")   # "; Limpopo Regional Office" (an empty first place)
    fix_ref_closing_glued(j)
    fix_ref_items(j)
    fix_readvert_in_location(j)
    if re.search(r"\s*[,;]\s*$", j.get("location") or ""):     # "Sekhukhune District; Waterberg District ,"
        new = re.sub(r"[\s,;]+$", "", j["location"])
        j["about_role"] = re.sub(re.escape(j["location"]) + r"(?=[.,])", new, j.get("about_role") or "")
        j["about_role"] = (j["about_role"] or "").replace(new + ",.", new + ".")
        j["location"] = new
    fix_truncated_centres(j)
    fix_ref_from_mailbox(j)
    fix_location_label(j)
    fix_employer(j)
    fix_ref_missing_multi(j)
    fix_stipend_leak(j)
    fix_intern_table(j)
    fix_province(j)
    fix_internship(j)
    fix_contract(j)
    fix_summary(j)
    fix_posts_from_refs(j)
    fix_plural_posts(j)
    fix_category(j)
    fix_caps(j)
    return j


CAPS_WORD = (r"HOSPITAL|CLINIC|CAMPUS|CENTRE|CENTER|DISTRICT|REGIONAL|MEMORIAL|TERTIARY|NURSE|NURSING|PROFESSIONAL|MEDICAL|"
             r"SPECIALIST|SPECIALITY|GRADE|ASSISTANT|MANAGER|ADMINISTRATIVE|CLERK|OFFICE|WARDS?|VARIOUS|COMMUNITY|HEALTH|KING")
SMALL = {"THE": "the", "AND": "and", "OF": "of", "FOR": "for", "OR": "or", "IN": "in"}


def _uncaps(text):
    """'MAHATMA GANDHI MEMORIAL HOSPITAL' -> 'Mahatma Gandhi Memorial Hospital'; 'GJ', 'MCWH', 'CEO' stay."""
    def run(m):
        words = m.group(0).split(" ")
        if not any(re.fullmatch(CAPS_WORD, w.strip("()-,")) for w in words):
            return m.group(0)
        out = []
        for i, w in enumerate(words):
            core = w.strip("()-,'’")
            if core in SMALL and i:
                out.append(w.replace(core, SMALL[core]))
            elif len(core) <= 3 or not re.search(r"[AEIOUY]", core):
                out.append(w)                               # an acronym: GJ, R.K, MCWH, CEO
            else:
                out.append(w.replace(core, core.capitalize()))
        return " ".join(out)
    return re.sub(r"(?<![\w'’])[A-Z][A-Z.'’()-]*(?: [A-Z(][A-Z.'’()&-]*)+(?![\w'’])", run, text or "")


def fix_caps(j):
    """Shouting names from scanned adverts: 'GJ CROOKES HOSPITAL', 'PROFESSIONAL NURSE (SPECIALITY) GRADE 1 or 2'."""
    t = j.get("job_title") or ""
    new = _uncaps(t)
    new = re.sub(r"\bNhi\b", "NHI", new)
    new = re.sub(r"\bGrade(\d)", r"Grade \1", new)
    new = re.sub(r"\bA&b\b", "A&B", new)
    new = re.sub(r"\bRadographer", "Radiographer", new)
    new = re.sub(r"\(\s+", "(", new)
    new = re.sub(r"(\w)- \(", r"\1 (", new)                    # "HOSPITAL- (VARIOUS WARDS)"
    if new != t:
        j["job_title"] = new
        j["about_role"] = (j.get("about_role") or "").replace(t, new)
    loc = j.get("location") or ""
    if re.match(r"\s*[\uf0b7•]|\s*(?:Use|Ensure|Provide|Manage) of\b|.*\bas per\b", loc):
        m = re.search(r"\b(?:for|at) ((?:[A-Z][\w'’-]+ )+(?:Clinic|Hospital|CHC|Gateway Clinic|Centre))\b", t)
        new_loc = m.group(1) if m else ""                   # a duty line read as the place: "\uf0b7 Use of clinical algorithms ..."
        j["about_role"] = (j.get("about_role") or "").replace(loc, new_loc or (j.get("province") or ""), 1)
        j["location"], loc = new_loc, new_loc
    new = _uncaps(loc)
    new = re.sub(r"(\w)- \(", r"\1 (", new).replace("Communty", "Community").replace("Crookers", "Crookes")
    if new != loc:
        j["location"] = new
        j["about_role"] = (j.get("about_role") or "").replace(loc, new)


def fix_posts_from_refs(j):
    """'is hiring an Administrative Clerk' with four reference numbers (one per centre): at least four posts."""
    about = j.get("about_role") or ""
    m = re.search(r"^Reference numbers to quote: (.+)$", about, re.M)
    if not m:
        return
    refs = {r.strip() for r in m.group(1).split(",") if re.search(r"\d", r)}
    if len(refs) < 2:
        return
    t = re.escape(j.get("job_title") or "")
    j["about_role"] = re.sub(r"\bhiring an? (" + t + r")(?=[ ,.])", lambda x: f"hiring {len(refs)} {x.group(1)} posts",
                             about, count=1)


def fix_plural_posts(j):
    """'is hiring 4 Clerk posts ... This is a permanent post, paying ...' -> 'These are permanent posts, paying ...'."""
    about = j.get("about_role") or ""
    first = about.split("\n", 1)[0]
    if re.search(r"\bhiring (?:\d+|two|three|four|five|six|seven|eight|nine|ten) .+? posts\b", first):
        new = re.sub(r"\bThis is an? ([\w -]+?) post\b", r"These are \1 posts", first, count=1)
        new = re.sub(r"\bThese are an? ", "These are ", new)
        if new != first:
            j["about_role"] = new + about[len(first):]


HEADER_TITLE = re.compile(r"(?:(?:post|posts|centre|center|reference|ref|number|no|of|salary|facility|institution)\b[\s:./]*)+", re.I)


if __name__ == "__main__":
    for p in sys.argv[1:] or ["jobs.json"]:
        data = json.load(open(p, encoding="utf-8"))
        data = [clean_job(j) for j in data]
        data = [j for j in data if not HEADER_TITLE.fullmatch(j.get("job_title") or "")]   # a table header read as the title
        json.dump(data, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(f"{p}: cleaned {len(data)} jobs", file=sys.stderr)
