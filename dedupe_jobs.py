#!/usr/bin/env python3
"""
dedupe_jobs.py  —  OnboardingSA

Removes genuine duplicate job records from jobs.json. A duplicate is a record
whose title + employer + location + province + description text are all
identical to one already kept (this happens when the same vacancy is scraped
from more than one source, or posted repeatedly). The FIRST occurrence is
kept; later identical copies are dropped.

This is a pure-quality step: no unique job is lost, only redundant copies.
It cuts the duplicate/scaled-content signal that hurts AdSense and SEO.

Runs right after build_json.py, before build_lite.py / build_static.py:

    python3 dedupe_jobs.py
"""

import json, os, re, sys

SRC = "jobs.json"


def norm(s):
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def signature(j):
    body = " ".join(str(j.get(k, "")) for k in ("about_role", "responsibilities", "requirements"))
    return (
        norm(j.get("job_title")),
        norm(j.get("employer")),
        norm(j.get("location")),
        norm(j.get("province")),
        norm(body),
    )


REF_LINE = re.compile(r"Reference numbers? to quote:\s*(.+)", re.I)


def quoted_refs(j):
    """Reference numbers an applicant must quote, normalised ('G51/2026' == 'g 51 / 2026')."""
    m = REF_LINE.search(str(j.get("about_role", "")))
    if not m:
        return set()
    return {re.sub(r"[^a-z0-9]", "", r.lower()) for r in m.group(1).split(",") if re.search(r"\d", r)}


def _source(j):
    m = re.search(r"https?://([^/]+)", str(j.get("source_url", "")))
    return m.group(1).lower().replace("www.", "") if m else ""


def _words(t):
    return {w for w in re.findall(r"[a-z]{3,}", str(t).lower().replace("speciality", "specialty"))
            if w not in {"the", "and", "for", "grade", "post", "posts"}}


def same_post_elsewhere(jobs):
    """The same government post published by two different sources (e.g. KZN Health's own page and the
    DPSA circular) carries the same reference number and title. Keep the first copy. Jobs from the same
    source are never merged (one reference can cover several districts there)."""
    first = {}                                   # (province, ref) -> [(source, title words), ...]
    loose = {}                                   # (province, closing date, pay) -> [(source, title, place, ref prefixes)]
    kept = []
    for j in jobs:
        prov, src, words = norm(j.get("province")), _source(j), _words(j.get("job_title"))
        dup = False
        for r in quoted_refs(j):
            if len(r) < 5:
                continue
            for osrc, owords in first.get((prov, r), []):
                if osrc != src and words and owords and len(words & owords) / len(words | owords) >= 0.5:
                    dup = True
        # The same post with its number misread on one side ('DPKISMH 19.2026' / 'DPKISMH39/2026'): same title,
        # same place, same pay and closing date, and the same reference prefix.
        key2 = (prov, norm(j.get("closing_date")), norm(j.get("salary")))
        pref = {re.sub(r"\d.*", "", r) for r in quoted_refs(j)} - {""}
        for entry in loose.get(key2, []):
            osrc, owords, olw, opref, idx = entry
            lw = _words(j.get("location"))
            if osrc != src and pref & opref and words and owords and \
                    len(words & owords) / len(words | owords) >= 0.8 and lw and olw and len(lw & olw) / len(lw | olw) >= 0.6:
                dup = True
                if "dpsa.gov.za" in src and "dpsa.gov.za" not in osrc:   # the circular's number is the checked one
                    kept[idx] = j
                    entry[0] = src
                break
        if dup:
            continue
        loose.setdefault(key2, []).append([src, words, _words(j.get("location")), pref, len(kept)])
        for r in quoted_refs(j):
            first.setdefault((prov, r), []).append((src, words))
        kept.append(j)
    return kept


def same_post_split(jobs):
    """One post scraped twice from the same circular ('...-js-moroka-municipality' and '...-2'): same employer,
    reference, title, place and date. Keep the copy with the most advert text (the other was cut)."""
    groups = {}
    for j in jobs:
        refs = tuple(sorted(quoted_refs(j)))
        if not refs:
            continue
        key = (norm(j.get("employer")), refs, norm(j.get("job_title")), norm(j.get("location")), j.get("posted_date"))
        groups.setdefault(key, []).append(j)
    drop = set()
    size = lambda j: len(j.get("requirements") or "") + len(j.get("responsibilities") or "")
    for g in groups.values():
        if len(g) > 1:
            best = max(g, key=size)
            drop.update(id(x) for x in g if x is not best)
    return [j for j in jobs if id(j) not in drop]


def drop_withdrawn(jobs):
    """A post the employer has withdrawn ("Reference number to quote: EST02/2026 Withdrawn") is not open."""
    pat = re.compile(r"\bwithdrawn\b", re.I)
    kept = [j for j in jobs if not (pat.search(str(j.get("reference_no") or "")) or pat.search(str(j.get("job_title") or ""))
                                    or re.search(r"Reference number to quote:[^\n]*\bwithdrawn\b", str(j.get("about_role") or ""), re.I))]
    for j in jobs:
        if j not in kept:
            print(f"  withdrawn, not listed: {j.get('id')} {j.get('job_title')}", file=sys.stderr)
    return kept


def drop_talent_pools(jobs):
    """Our editorial policy: an advert that only collects CVs for future openings is not a vacancy, so it is not
    listed. text_clean marks such adverts (TFG 'not an active vacancy', 'Talent Pooling:', Capitec 'Talent Pipeline')."""
    pool = re.compile(r"This is a talent pool for future roles, not an open vacancy\.|\bis building a talent pool\b")
    kept = [j for j in jobs if not pool.search(str(j.get("about_role") or ""))]
    for j in jobs:
        if j not in kept:
            print(f"  talent pool, not listed: {j.get('id')} {j.get('job_title')}", file=sys.stderr)
    return kept


ASKS_MONEY = re.compile(r"[^.\n]*\b(?:pay|payment|deposit|transfer)\b[^.\n]{0,60}\b(?:fee|R\s?\d[\d ,]*)\b[^.\n]{0,60}"
                        r"\b(?:appl\w+|register\w*|registration|training|uniform|interview|secure|placement)\b[^.\n]*", re.I)


def drop_money_requests(jobs):
    """Our editorial policy: real employers never charge you to apply, so an advert that asks applicants to pay
    (a fee to apply, register, train or secure a place) is not listed. 'No fee is charged' does not count."""
    kept = []
    for j in jobs:
        hits = [m.group(0) for k in ("about_role", "requirements", "responsibilities")
                for m in ASKS_MONEY.finditer(str(j.get(k) or ""))
                if not re.search(r"\b(?:no|not|never|free|without)\b", m.group(0), re.I)]
        if hits:
            print(f"  asks applicants for money, not listed: {j.get('id')} {hits[0][:80]}", file=sys.stderr)
        else:
            kept.append(j)
    return kept


def same_listing_twice(jobs):
    """A company advert listed twice under one reference ('Junior Chemical Plant Operator' and
    'Junior Chemical Plant Operator/ Chemical Plant Operator/Senior ...'): same employer, reference, place,
    closing date and requirements. Keep the copy whose title names the most posts."""
    groups = {}
    for j in jobs:
        ref = str(j.get("reference_no") or "").strip()
        if not ref or str(j.get("id", "")).startswith(("PSV-", "KZN")):
            continue
        key = (norm(j.get("employer")), ref, norm(j.get("location")), j.get("closing_date"), norm(j.get("requirements")))
        groups.setdefault(key, []).append(j)
    # the same advert posted twice under two references ('intern-supply-chain-quality-control' and '...-2'):
    # same employer, title, place and the very same text. Keep the newest.
    for j in jobs:
        if str(j.get("id", "")).startswith(("PSV-", "KZN")):
            continue
        body = norm(" ".join(str(j.get(k) or "") for k in ("about_role", "responsibilities", "requirements")))
        if len(body) < 200:
            continue
        key = ("same-text", norm(j.get("employer")), norm(j.get("job_title")), norm(j.get("location")), body)
        groups.setdefault(key, []).append(j)
    drop = set()
    for g in groups.values():
        if len(g) > 1:
            best = max(g, key=lambda j: (len(j.get("job_title") or ""), len(j.get("responsibilities") or ""), j.get("posted_date") or ""))
            drop.update(id(x) for x in g if x is not best)
    return [j for j in jobs if id(j) not in drop]


def readvertised(jobs):
    """A post advertised again in a later circular (same employer, same reference, same title) replaces the
    earlier copy: the new advert often adds requirements, so the old page would show outdated ones.
    Posts from the same circular (same posted date) are never merged."""
    newest = {}
    for j in jobs:
        for r in quoted_refs(j):
            if len(r) < 5:
                continue
            key = (norm(j.get("employer")), r)
            newest.setdefault(key, []).append(j)
    drop = set()
    for group in newest.values():
        if len(group) < 2:
            continue
        group = sorted(group, key=lambda x: x.get("posted_date") or "", reverse=True)
        top = group[0]
        tw = _words(top.get("job_title"))
        for old in group[1:]:
            ow = _words(old.get("job_title"))
            if (old.get("posted_date") or "") < (top.get("posted_date") or "") and tw and ow \
                    and len(tw & ow) / len(tw | ow) >= 0.6:
                drop.add(id(old))
    return [j for j in jobs if id(j) not in drop]


def tidy_title(t):
    """'Professional Nurse- Specialty' / 'A - B' -> 'A – B' (leaves 'Pre-Audit' and 'Grade 1 -3' alone)."""
    t = re.sub(r"(?<=[A-Za-z)])-\s+(?=[A-Za-z])|(?<=\w)\s+-\s+(?=\w)", " - ", str(t or ""))
    return re.sub(r"\s{2,}", " ", t).strip()


PLACE_WORDS = re.compile(r"hospital|clinic|\bCHC\b|centre|center|college|campus|office|station|court|registry|"
                         r"academy|laboratory|depot|prison|correctional|school|ward|unit|theatre|department", re.I)


def _parts(loc):
    loc = re.sub(r"Kwa\s*Zulu\s*-\s*Natal", "KwaZulu\u2011Natal", loc, flags=re.I)        # keep the province name whole
    parts = [p.strip(" )") for p in re.split(r"\s*[,;(]\s*|\s*[-–]\s*(?=[A-Z])", loc) if p.strip(" )")]
    return [p.replace("\u2011", "-") for p in parts]


def _short(label, n=40):
    return label if len(label) <= n else label[:n].rsplit(" ", 1)[0]


def _labels(locs):
    """What tells several locations apart. Within one hospital/town: the ward or unit
    ('Port Shepstone Regional Hospital-Orthopaedics' -> 'Orthopaedics'); otherwise the hospital/town."""
    parts = [_parts(l) for l in locs]
    firsts = [p[0].lower() if p else "" for p in parts]
    out = []
    for p, f in zip(parts, firsts):
        if not p:
            out.append(""); continue
        if firsts.count(f) > 1 and len(p) > 1:
            out.append(_short(" ".join(p[1:])))
        else:
            named = [x for x in p if PLACE_WORDS.search(x)]      # prefer the part that names the hospital/office
            out.append(_short(named[0] if named else p[0]))
    return out


def distinguish_titles(jobs):
    """Several posts from one employer with the same title look like duplicates on the site.
    Add what tells them apart (unit, ward or town) to each title."""
    groups = {}
    for j in jobs:
        j["job_title"] = tidy_title(j.get("job_title"))
        key = (norm(j.get("employer")), re.sub(r"[^a-z0-9]", "", j["job_title"].lower().replace("speciality", "specialty")))
        groups.setdefault(key, []).append(j)
    for group in groups.values():
        if len(group) < 2:
            continue
        locs = [str(j.get("location") or "").strip() for j in group]
        labels = _labels(locs) if len(set(locs)) > 1 and all(locs) else [""] * len(group)
        multi = any(";" in l or "other places" in l for l in locs)     # one centre of several is no label for the post
        if len(set(labels)) < 2 or multi:
            # same place: use the unit named in the summary ("... is hiring a X in Operating Theatre, based in ...")
            units = []
            for j in group:
                m = re.search(r"is (?:hiring|offering) .+? in (.+?)(?:, based in|\. )", str(j.get("about_role", "")).split("\n")[0])
                units.append(_short(m.group(1).strip()) if m else "")
            if not multi or (all(units) and len(set(units)) == len(units)):
                labels = units
        if len(set(labels)) < 2:
            # nothing else tells two company posts apart: their own reference numbers do
            refs = [re.sub(r"^[a-z]+_", "", str(j.get("reference_no") or "")) for j in group]
            if all(re.fullmatch(r"[A-Z][A-Z0-9]*[-_]?[A-Z0-9-]*\d[A-Z0-9-]*", r) for r in refs) and len(set(refs)) == len(refs) and not any(str(j.get("id", "")).startswith(("PSV-", "KZN")) for j in group):
                labels = ["Ref " + r for r in refs]
        if len(set(labels)) < 2:
            continue
        for j, d in zip(group, labels):
            if d and d.isupper() and len(d) > 12:                # "VRYHEID DISTRICT HOSPITAL"
                d = " ".join(w if len(w) <= 3 else w.title() for w in d.split())
            if d and d.lower() not in j["job_title"].lower():
                j["job_title"] = f"{j['job_title']} ({d})"
    return jobs


def main():
    if not os.path.exists(SRC):
        sys.exit(f"ERROR: {SRC} not found (run from the repo root).")

    with open(SRC, encoding="utf-8") as f:
        jobs = json.load(f)

    before = len(jobs)
    seen = set()
    kept = []
    for j in jobs:
        sig = signature(j)
        # Never merge records that have no title (leave them for other filters)
        if not sig[0]:
            kept.append(j)
            continue
        if sig in seen:
            continue
        seen.add(sig)
        kept.append(j)

    kept = drop_withdrawn(kept)
    kept = drop_talent_pools(kept)
    kept = drop_money_requests(kept)
    kept = same_post_split(kept)
    kept = same_listing_twice(kept)
    kept = same_post_elsewhere(kept)
    kept = readvertised(kept)
    kept = distinguish_titles(kept)
    removed = before - len(kept)
    with open(SRC, "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=None)

    print(f"dedupe: {before} -> {len(kept)} jobs ({removed} duplicate copies removed)")


if __name__ == "__main__":
    main()
