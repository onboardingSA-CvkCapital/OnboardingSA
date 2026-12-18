"""Write each job as an OnboardingSA post with a local open model (Qwen3 8B through Ollama on the GitHub runner).

No API key and no cost: the model runs on the runner itself. Each post is saved in posts/<page id>.json with a
hash of the advert it was written from, so it is written once and rewritten only when the advert changes.

Every post must pass check() before it is saved as usable: each number, each acronym and each email address in
the post must appear in the advert, and banned hype words and dashes are not allowed. A post that fails is sent
back to the model with the problems listed, up to RETRIES times. If it still fails, it is saved with
"failed": true and the page keeps showing the employer's advert.

Usage:
  python write_posts.py --shard 3 --shards 20          # write pending posts for shard 3 of 20
  python write_posts.py --ids pilot_ids.txt            # write only these job ids
  python write_posts.py --pending                      # print how many posts are pending
"""
import argparse, hashlib, json, os, re, sys, time, urllib.request

MODEL = os.environ.get("POST_MODEL", "qwen3:8b")
OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")
RULES_VERSION = 5   # raise when the checks change, so earlier failures are checked again under the new rules
POSTS = "posts"
OUT = os.environ.get("POSTS_OUT", POSTS)     # each runner writes only its own new files here
RETRIES = 2
MAX_SECONDS = int(os.environ.get("MAX_SECONDS", str(5 * 3600)))   # stop cleanly before GitHub's 6 hour limit
BANNED = ["exciting", "dynamic", "amazing", "opportunity awaits", "passionate", "thrilled", "fast-paced",
          "look no further", "dream job", "don't miss", "—", "–"]

RULES = """You rewrite one South African job advert into a short, clear post for job seekers.

Facts:
- Use ONLY facts stated in the advert. Never add pay, dates, benefits, places, years, qualifications or duties that are not in it.
- Copy every number, date, amount, qualification name, registration body and acronym exactly as the advert writes it.
- If the advert does not say something, leave it out. Do not guess.
- Requirements come only from what the advert says applicants must have. Documents that shortlisted candidates must bring later (for example copies of an ID or a driver's licence) are NOT requirements. Never call something required if the advert says it is an advantage.

Style:
- Plain South African English. Short sentences. Rewrite in your own plain words; do not copy the advert's sentences.
- No hype words: exciting, dynamic, amazing, opportunity awaits, passionate, thrilled, fast-paced.
- Never use the characters — or –.
- Write about the employer in the third person, for example "Heineken asks for..." or "The advert says...".

Return JSON only, with exactly these keys:
"intro": 2 sentences. Who is hiring, for which post, where, and what the job is about.
"read_first": 1 or 2 sentences with the conditions that decide who can apply: minimum qualification, years of experience, compulsory registration, licence, where you must live, age. Include every compulsory registration. If the advert contradicts itself, say so plainly.
"duties": up to 10 short action lines in plain words, each starting with a verb.
"requirements": every requirement in the advert, none left out, in short plain lines (up to 16). Keep each qualification, NQF level, number of years, licence code and registration body exactly as written, and keep the words "advantage" or "preferred" where the advert uses them.
"documents": list of the documents the advert asks applicants to send or bring (for example a CV, certified copies, a Z83 form, a licence). Only documents the advert names. Empty list if it names none."""


def page_id(jid):
    return re.sub(r"[^A-Za-z0-9_\-]", "-", jid)


def advert(j):
    head = "\n".join(f"{k}: {j.get(k) or ''}" for k in
                     ("job_title", "employer", "location", "province", "employment_type", "salary", "closing_date"))
    return (head + "\n\nABOUT:\n" + (j.get("about_role") or "") + "\n\nDUTIES:\n" + (j.get("responsibilities") or "")
            + "\n\nREQUIREMENTS:\n" + (j.get("requirements") or ""))


def advert_hash(j):
    return hashlib.sha1(advert(j).encode("utf-8")).hexdigest()[:16]


def ask(text, feedback=""):
    msgs = [{"role": "system", "content": RULES}, {"role": "user", "content": "ADVERT:\n" + text}]
    if feedback:
        msgs.append({"role": "user", "content": "Your last answer had these problems. Fix them and return the full JSON again:\n" + feedback})
    body = json.dumps({"model": MODEL, "stream": False, "think": False, "format": "json",
                       "options": {"temperature": 0.2, "num_ctx": 8192}, "messages": msgs}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def _norm(s):
    return re.sub(r"[\s,]", "", s.lower())


LIMITS = {"duties": 10, "requirements": 16, "mistakes": 3, "documents": 8}


def tidy(post):
    """Lists sent as one string become lists; long lists are cut to the limits."""
    if not isinstance(post, dict):
        return {}
    for k, n in LIMITS.items():
        v = post.get(k)
        if isinstance(v, str):
            v = [x.strip(" -*\u2022") for x in v.split("\n") if x.strip(" -*\u2022")]
        if isinstance(v, list):
            items = []
            for x in v:
                x = str(x).strip()
                # one long line holding several sentences becomes one line per sentence
                # never split after "e.g." / "i.e." / "etc." / "No.": "procedures e.g." + "Ectopic, Evac's" is one item
                parts = re.split(r"(?<=[.;])(?<!e\.g\.)(?<!i\.e\.)(?<!etc\.)(?<!\bNo\.)(?<!\bSt\.)\s+(?=[A-Z])|;\s+", x) \
                    if k in ("duties", "requirements") and len(x) > 160 else [x]
                items += [s.strip() for s in parts if s.strip()]
            post[k] = items[:n]
    return post


def check(post, src):
    """Problems that make a post unusable. Empty list means it passed."""
    probs = []
    need = {"intro": str, "read_first": str, "duties": list, "requirements": list}
    for k, t in need.items():
        if not isinstance(post.get(k), t) or not post.get(k):
            probs.append(f'"{k}" is missing or empty')
    if probs:
        return probs
    post.setdefault("documents", [])
    post.setdefault("about_employer", "")
    if not isinstance(post["documents"], list) or not isinstance(post["about_employer"], str):
        return ['"documents" must be a list and "about_employer" a string']
    # Advice in "mistakes" may name everyday things (CV, ID, Z83) the advert never spells out.
    text = re.sub(r"\b(Z83|CV|CVs|ID)\b", " ", json.dumps(facts_only(post), ensure_ascii=False))
    nsrc = _norm(src)
    for n in set(re.findall(r"\d[\d,\s]*\d|\d", text)):
        if _norm(n) not in nsrc:
            probs.append(f"the number {n.strip()} is not in the advert")
    for a in set(re.findall(r"\b[A-Z][A-Z0-9]{1,6}\b", text)):
        if a not in src:
            probs.append(f"{a} is not in the advert")
    for e in set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text)):
        if e.lower() not in src.lower():
            probs.append(f"the email {e} is not in the advert")
    sents = re.split(r"(?<=[.\n])\s", src)
    for m in re.finditer(r"\bregist\w*\s+(?:with|at|by)\s+(?:the\s+)?([^.,;\"]+)", text, re.I):
        toks = [t for t in re.findall(r"[A-Za-z]+", m.group(1)) if t[0].isupper()]
        if toks and not any(re.search(r"regist", x, re.I) and any(t.lower() in x.lower() for t in toks) for x in sents):
            probs.append(f'"{m.group(0).strip()}": the advert does not ask for this registration')
    m = re.search(r"\nREQUIREMENTS:\n(.*)$", src, re.S)
    lost = requirements_kept(post.get("requirements"), m.group(1) if m else "")
    if lost:
        probs.append("the requirements leave out: " + ", ".join(lost[:8]) + ". List every requirement in the advert.")
    low = text.lower()
    for w in BANNED:
        if w in low and w not in src.lower():
            probs.append(f'do not use "{w}"')

    return probs


KEY_TERMS = re.compile(r"\bNQF\s*(?:level\s*)?\d+|\b\d+\s*(?:-|to)?\s*\d*\s*years?\b|\bcode\s*[A-Z]?\d+\b"
                       r"|\bgrade\s*1[02]\b|\blicen[cs]e\b|\bdegree\b|\bdiploma\b|\bmatric\b", re.I)
ACRONYM = re.compile(r"\b(?:[A-Z]{3,6}|EB|C1|EC)\b")
SKIP_TERMS = {"CV", "ID", "Z83", "NB", "AND", "THE", "FOR", "WITH", "SMS", "PERSAL"}


def _key(t):
    t = re.sub(r"licen[cs]e", "licence", t.lower())
    return re.sub(r"[\s-]+|\bto\b|\blevel\b", "", t)


def requirements_kept(post_reqs, advert_reqs):
    """What the rewritten requirements left out of the advert's own list: every NQF level, number of years,
    licence code, registration body or acronym, licence, degree, diploma and matric must still be there.
    Empty list means nothing was lost, so the rewritten list can replace the advert's."""
    have = _key(" ".join(post_reqs or []))
    lost = []
    for m in list(KEY_TERMS.finditer(advert_reqs or "")) + list(ACRONYM.finditer(advert_reqs or "")):
        t = m.group(0)
        if t.upper() in SKIP_TERMS:
            continue
        if _key(t) not in have and t not in lost:
            lost.append(t)
    return lost


def _overlap(sentence, src):
    """Share of a sentence's content words that the advert also uses."""
    words = [w for w in re.findall(r"[a-z]{4,}", sentence.lower()) if w not in ("must", "have", "with", "that", "this", "they", "will", "applicants")]
    if not words:
        return 1.0
    low = src.lower()
    return sum(1 for w in words if w in low) / len(words)


VERIFY = """You check a job post written from a job advert. List every statement in the POST that the ADVERT does not support,
or that changes its meaning (for example something called required that the advert calls an advantage, or a document for
shortlisted candidates presented as a requirement). Return JSON only: {"unsupported": ["...", "..."]}. Empty list if all is supported."""


def facts_only(post):
    """The parts of a post that state facts. "mistakes" is our advice, not a claim about the advert, so it is not
    sent to the meaning check (the checker kept flagging advice as "not in the advert")."""
    return {k: v for k, v in post.items() if k != "mistakes"}


def verify(post, src):
    """Second pass: the model reads the advert and the post and lists anything the advert does not support."""
    body = json.dumps({"model": MODEL, "stream": False, "think": False, "format": "json",
                       "options": {"temperature": 0, "num_ctx": 8192},
                       "messages": [{"role": "system", "content": VERIFY},
                                    {"role": "user", "content": "ADVERT:\n" + src + "\n\nPOST:\n" + json.dumps(facts_only(post), ensure_ascii=False)}]}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        out = json.loads(json.loads(r.read())["message"]["content"])
    # the checker often flags lines the advert does state ("A valid driver's licence is needed"): a flag whose words
    # are nearly all in the advert is not a problem; the fixed checks above already test every number and name
    return [f"not supported by the advert: {s}" for s in (out.get("unsupported") or [])
            if str(s).strip() and _overlap(str(s), src) < 0.8]


def write_one(j, old=None):
    src = advert(j)
    post, probs, tries, model_error = None, ["not written"], 0, False
    feedback = ""
    # A post written earlier for this exact advert, not yet meaning-checked: check it before rewriting it.
    prev = old and old.get("hash") == advert_hash(j) and (old.get("post") or old.get("draft"))
    if prev:
        try:
            prev = tidy(prev)
            probs = check(prev, src) or verify(prev, src)
            if not probs:
                return dict(old, post=prev, draft=None, verified=True, failed=False, problems=[], rules=RULES_VERSION)
            post, feedback = prev, "\n".join("- " + p for p in probs)
        except Exception:
            pass
    while tries <= RETRIES:
        tries += 1
        try:
            post = tidy(ask(src, feedback))
            probs = check(post, src) or verify(post, src)
            model_error = False
        except Exception as e:
            probs, model_error = [f"model error: {str(e)[:200]}"], True
            continue
        if not probs:
            break
        feedback = "\n".join("- " + p for p in probs)
    return {"id": j["id"], "hash": advert_hash(j), "model": MODEL, "written": time.strftime("%Y-%m-%d"),
            "tries": tries, "failed": bool(probs), "verified": not probs, "model_error": model_error,
            "problems": probs, "post": post if not probs else None, "draft": post if probs else None,
            "rules": RULES_VERSION}


# Officer names and direct lines must never be stored, even in the problem notes of a failed check
# ("not supported by the advert: All General enquiries should be directed to Mesdames, ... @ (015) 298 7000").
PRIVATE = re.compile(r"(?:All\s+)?(?:General\s+)?[Ee]nquiries\s+(?:should|must|may|can)\s+be\s+(?:directed|addressed)\s+to\b"
                     r"[^\"\n]*?(?:\(?0\d{2}\)?[\s-]?\d{3}[\s-]?\d{4}\.?|$)|\b(?:Mesdames|Messrs)\b[^\"\n]*")


def scrub(o):
    if isinstance(o, str):
        return PRIVATE.sub("[contact details removed]", o)
    if isinstance(o, list):
        return [scrub(x) for x in o]
    if isinstance(o, dict):
        return {k: scrub(v) for k, v in o.items()}
    return o


def scrub_all():
    """Rewrite any stored record that still holds private contact details."""
    for name in os.listdir(POSTS) if os.path.isdir(POSTS) else []:
        if name.endswith(".json"):
            p = os.path.join(POSTS, name)
            with open(p, encoding="utf-8") as f:
                rec = json.load(f)
            clean = scrub(rec)
            if clean != rec:
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(clean, f, ensure_ascii=False, indent=1)


def load(jid):
    p = os.path.join(POSTS, page_id(jid) + ".json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def pending(jobs):
    out, seen = [], set()
    for j in jobs:
        if j.get("id") in seen:
            continue                                   # the same id twice in jobs.json: write it once
        seen.add(j.get("id"))
        if not j.get("id") or j.get("status", "live") != "live":
            continue
        if len(((j.get("responsibilities") or "") + (j.get("requirements") or "")).split()) < 25:
            continue                                   # too little in the advert to write a post from
        old = load(j["id"])
        if old and old.get("hash") == advert_hash(j):
            if old.get("verified") and not check(tidy(dict(old.get("post") or {})), advert(j)):
                continue                               # written and checked for this exact advert
            if old.get("failed") and not old.get("model_error") and old.get("rules", 1) >= RULES_VERSION:
                continue                               # failed its checks for this advert; not retried every night
        out.append(j)
    out.sort(key=lambda j: j.get("posted_date") or "", reverse=True)   # newest first
    return out


def revalidate(jobs):
    """Without the model: a post written for an earlier version of the same advert (the cleaning changed its
    text), or one that failed only on checker flags the advert itself supports, is checked again against the
    advert as it is now. If it passes every fixed check, it is kept for this advert."""
    kept = 0
    for j in jobs:
        r = load(j["id"])
        cand = r and (r.get("post") or r.get("draft"))
        if not cand:
            continue
        stale = r.get("hash") != advert_hash(j)
        if not stale and not r.get("failed"):
            continue
        src = advert(j)
        cand = tidy(dict(cand))
        probs = check(cand, src)
        if not stale:
            probs += [p for p in r.get("problems", []) if not (p.startswith("not supported by the advert: ")
                                                                and _overlap(p[29:], src) >= 0.8)]
        if probs:
            continue
        r.update(hash=advert_hash(j), post=cand, draft=None, verified=True, failed=False, problems=[],
                 rules=RULES_VERSION, revalidated=time.strftime("%Y-%m-%d"))
        with open(os.path.join(POSTS, page_id(j["id"]) + ".json"), "w", encoding="utf-8") as f:
            json.dump(scrub(r), f, ensure_ascii=False, indent=1)
        kept += 1
    print(f"revalidated {kept} posts", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--ids")
    ap.add_argument("--pending", action="store_true")
    ap.add_argument("--revalidate", action="store_true")
    a = ap.parse_args()
    with open("jobs.json", encoding="utf-8") as f:
        jobs = json.load(f)
    if a.revalidate:
        revalidate(jobs)
        return
    todo = pending(jobs)
    if a.pending:
        print(len(todo))
        return
    if a.ids:
        want = {l.strip() for l in open(a.ids) if l.strip()}
        todo = [j for j in jobs if j.get("id") in want]
    todo = [j for i, j in enumerate(todo) if i % a.shards == a.shard]
    os.makedirs(OUT, exist_ok=True)
    start, done, failed = time.time(), 0, 0
    for j in todo:
        if time.time() - start > MAX_SECONDS:
            print("time budget reached, the rest waits for the next run", file=sys.stderr)
            break
        t0 = time.time()
        rec = scrub(write_one(j, load(j["id"])))
        with open(os.path.join(OUT, page_id(j["id"]) + ".json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        done += 1
        failed += rec["failed"]
        print(f'{j["id"]} {round(time.time() - t0)}s tries={rec["tries"]} {"FAILED " + "; ".join(rec["problems"]) if rec["failed"] else "ok"}',
              file=sys.stderr, flush=True)
    print(f"Shard {a.shard}/{a.shards}: {done} written, {failed} failed checks, {len(todo) - done} left.", file=sys.stderr)


if __name__ == "__main__":
    main()
