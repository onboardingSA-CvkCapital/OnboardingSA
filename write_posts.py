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
RULES_VERSION = 7   # 6: paragraphs only; 7: no gaps paragraph   # raise when the checks change, so earlier failures are checked again under the new rules
POSTS = "posts"
OUT = os.environ.get("POSTS_OUT", POSTS)     # each runner writes only its own new files here
RETRIES = 4
MAX_SECONDS = int(os.environ.get("MAX_SECONDS", str(5 * 3600)))   # stop cleanly before GitHub's 6 hour limit
BANNED = ["exciting", "dynamic", "amazing", "opportunity awaits", "passionate", "thrilled", "fast-paced",
          "look no further", "dream job", "don't miss", "—", "–"]

RULES = """You write one South African job advert as an original OnboardingSA job post for job seekers.

Facts:
- Use ONLY facts stated in the advert. Never add pay, dates, benefits, places, years, qualifications or duties that are not in it.
- Copy every number, date, amount, qualification name, NQF level, licence code, registration body, acronym, reference number, address and email exactly as the advert writes it.
- If the advert does not say something, leave it out. Do not guess. Never write about what the advert does not say,
  never explain what a requirement "means" or "ensures", and never say that skills "may be an advantage".
- "Grade 1", "Grade 2" and "Grade 3" in a nursing or public service advert are salary levels of the post, not school
  qualifications: say what experience each grade needs. Only "Grade 12" is a school qualification.
- Requirements come only from what the advert says applicants must have. Documents that shortlisted candidates bring later are not requirements. Never call something required if the advert says it is an advantage or preferred.

Style:
- Write everything in your own words, as flowing paragraphs. Never copy a sentence or a long phrase from the advert.
- No bullet points, no numbered lists, no tables, no headings, no line that starts with a dash or a star.
- Plain South African English. Short, clear sentences. Write about the employer in the third person.
- No hype words: exciting, dynamic, amazing, opportunity awaits, passionate, thrilled, fast-paced.
- Never use the characters — or –.

Return JSON only, with exactly these keys, each a string:
"intro": one paragraph of 2 or 3 sentences: who is hiring, for which post, where, and what kind of work it is.
"role": one paragraph of 3 to 6 sentences explaining what the person in this post will do day to day.
"requirements": one or two paragraphs that explain EVERY requirement in the advert, none left out: each qualification, NQF level, number of years and kind of experience, licence and code, registration, knowledge and skill. Say plainly which are compulsory and which are only an advantage, and what each one means for someone deciding whether to apply.
"apply": one paragraph on how and where to apply and by when, with the reference number, email, address or portal exactly as the advert gives them. If the advert gives none, say to apply through the official advert.
"documents": a JSON list of the documents the advert asks applicants to send. Empty list if it names none."""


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


PARAS = ("intro", "role", "requirements", "apply")


def tidy(post):
    """A paragraph post (rules 6): paragraph fields stay strings, sent lists are joined into prose.
    An older list post is left as it was written."""
    if not isinstance(post, dict):
        return {}
    if "role" in post:
        for k in PARAS:
            v = post.get(k)
            if isinstance(v, list):
                v = " ".join(str(x).strip() for x in v)
            if isinstance(v, str):
                post[k] = re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", v)).strip()
        if isinstance(post.get("documents"), str):
            post["documents"] = [x.strip(" -*\u2022") for x in post["documents"].split("\n") if x.strip(" -*\u2022")]
        post["documents"] = [str(x) for x in (post.get("documents") or [])][:8]
        return post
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


GLUE = {"the", "a", "an", "to", "be", "is", "are", "was", "must", "will", "should", "can", "may", "have", "has", "you",
        "your", "we", "our", "this", "that", "which", "who", "for", "on", "at", "by", "as", "it", "they", "their",
        "with", "from", "all", "any", "not", "no", "of"}


def copied(post, src, n=10):
    """Runs of n words the post takes word for word from the advert. A run made mostly of names, numbers and
    qualification titles (capitalised words, NQF levels, references) is a fact that must be exact, not copying."""
    words = lambda t: re.findall(r"[A-Za-z0-9'’/&().-]+", t)
    adv = " ".join(w.lower() for w in words(src))
    out = []
    for k in PARAS:
        ws = words(str(post.get(k) or ""))
        for i in range(len(ws) - n + 1):
            run = ws[i:i + n]
            if sum(1 for w in run if w[:1].isupper() or re.search(r"\d|/", w)) >= n * 0.5:
                continue
            if re.search(r"Z83|\bCV\b|certified|\.za\b|\bAct\b|\bsection \d|Degree in|Diploma in|BCom|(?:management\W+\w*\W*){3}|Senior Management|SAQA|NQF|Council|registration with|//|gov\.za|Senior Certificate|identity|Street|Private|Bag|Road|corner|Building|Floor|Office|Avenue|Drive|@|http|www", " ".join(run), re.I):
                continue                               # how to apply: the form, the address and the email must be exact
            if sum(1 for w in run if w.lower() in GLUE) <= 1:
                continue                               # a list of named things (plant, fields, systems) the post must name, not a copied sentence
            if " " + " ".join(w.lower() for w in run) + " " in " " + adv + " ":
                out.append(" ".join(run))
                break
    return out


def grade_mixups(text):
    """Post grades (salary levels) read as qualifications, or one grade given two different experience levels."""
    out = []
    if re.search(r"\bGrade [1-4](?: (?:or|and) Grade [1-4])? qualifications?\b|\bhold Grade [1-4] and Grade [1-4]\b"
                 r"|\bGrade [1-4] is required\b", text):
        out.append("a post grade (Grade 1, 2 or 3) is written as a qualification: the grades are salary levels, say what experience each needs")
    for g in re.findall(r"\bGrade 0?([1-4])\b", text):
        sents = [x for x in re.split(r"(?<=[.!?])\s+", text) if re.search(r"\bGrade 0?" + g + r"\b", x)]
        none = any(re.search(r"\bno (?:specific )?(?:work )?experience\b|requires no experience|no experience is (?:required|needed)", x, re.I) for x in sents)
        some = any(re.search(r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b[^.]{0,25}\byears?\b", x, re.I)
                   and not re.search(r"\bno\b", x, re.I) for x in sents)
        if none and some:
            out.append(f"Grade {g} is said to need no experience and also some years of experience: say it once, correctly")
            break
    return out


def check(post, src):
    """Problems that make a post unusable. Empty list means it passed."""
    probs = []
    if "role" not in post:
        return ["written in the old list format, not as paragraphs"]
    probs += grade_mixups(str(post.get("requirements") or ""))
    for k in PARAS:
        if not isinstance(post.get(k), str) or len(post[k].split()) < (15 if k in ("apply", "intro") else 25):
            probs.append(f'"{k}" is missing or too short')
        elif re.search(r"(?m)^\s*(?:[-*\u2022]|\d+[.)])\s|\|", post[k]):
            probs.append(f'"{k}" has a list or a table: write it as paragraphs')
    if probs:
        return probs
    for run in copied(post, src):
        probs.append(f'"{run}" is copied from the advert: say it in your own words')
    m = re.search(r"\nREQUIREMENTS:\n(.*)$", src, re.S)
    lost = requirements_kept([post[k] for k in ("intro", "role", "requirements") if post.get(k)], m.group(1) if m else "")
    if lost:
        probs.append("the requirements paragraph leaves out: " + ", ".join(lost[:8]) + ". Explain every requirement in the advert.")
    post.setdefault("documents", [])
    text = re.sub(r"\b(Z83|CV|CVs|ID)\b", " ", json.dumps(facts_only(post), ensure_ascii=False))
    sents = re.split(r"(?<=[.\n])\s", src)
    for m in re.finditer(r"\bregist\w*\s+(?:with|at|by)\s+(?:the\s+)?([^.,;\"]+)", text, re.I):
        toks = [t for t in re.findall(r"[A-Za-z]+", m.group(1)) if t[0].isupper()]
        if toks and not any(re.search(r"regist", x, re.I) and any(t.lower() in x.lower() for t in toks) for x in sents):
            probs.append(f'"{m.group(0).strip()}": the advert does not ask for this registration')
    return probs + facts_check(text, src)


def facts_check(text, src):
    probs = []
    nsrc = _norm(src)
    for n in set(re.findall(r"\d[\d,\s]*\d|\d", text)):
        if _norm(n) not in nsrc:
            probs.append(f"the number {n.strip()} is not in the advert")
    for a in set(re.findall(r"\b[A-Z][A-Z0-9]{1,6}\b", text)):
        if a not in src:
            probs.append(f"{a} is not in the advert")
    for e in set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", text)):
        if e.rstrip(".").lower() not in src.lower():
            probs.append(f"the email {e} is not in the advert")
    low = text.lower()
    for w in BANNED:
        if w in low and w not in src.lower():
            probs.append(f'do not use "{w}"')
    return probs


def check_v5(post, src):
    """The list-format checks (rules 5), kept for reference."""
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
        if e.rstrip(".").lower() not in src.lower():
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


NUM_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
             "nine": "9", "ten": "10", "twelve": "12", "fifteen": "15", "twenty": "20"}
CAPS_WORDS = {"KINDLY", "NOTE", "NOTES", "PLEASE", "ONLY", "MUST", "APPLY", "WILL", "NOT", "ALL", "ARE", "BE", "YOUR",
              "MAY", "SHALL", "ANY", "ONE", "TWO", "ALSO", "EACH", "WHO", "HAVE", "HAS", "THIS", "THAT", "FROM", "INTO",
              "DUTIES", "POST", "POSTS", "CLOSING", "DATE", "ENQUIRIES", "REQUIREMENTS", "APPLICATIONS", "CENTRE",
              "SALARY", "PLUS", "AND", "OR", "NURSE", "NURSES", "HOSPITAL", "CLINIC", "DISTRICT", "OFFICE", "OFFICER", "SENIOR", "GENERAL"}


def _key(t):
    t = t.lower()
    t = re.sub(r"\b(" + "|".join(NUM_WORDS) + r")\b", lambda m: NUM_WORDS[m.group(1)], t)   # "five years" is "5 years"
    t = re.sub(r"licen[cs]e", "licence", t)
    return re.sub(r"[\s-]+|\bto\b|\band\b|\bbetween\b|\blevel\b", "", t)


SAME_AS = {"phc": r"primary health ?care", "ott": r"occupational therapy (?:technician|assistant)",
           "epmds": r"performance management", "pmds": r"performance management", "nimart": r"nurse.initiated|antiretroviral",
           "art": r"antiretroviral", "hiv": r"\bhiv\b", "icu": r"intensive care", "sanc": r"nursing council",
           "hpcsa": r"health professions council", "grade12": r"senior certificate|matric|grade 12|grade twelve", "matric": r"senior certificate|matric|grade 12"}


def _said_otherwise(term, post_parts, advert_text=""):
    """The post states the term in other words: "10 of these years" for "10 years", "matric" for "Grade 12"."""
    text = " ".join(post_parts or []).lower()
    text = re.sub(r"\b(" + "|".join(NUM_WORDS) + r")\b", lambda m: NUM_WORDS[m.group(1)], text)
    term = re.sub(r"\b0+(\d)", r"\1", term)                 # "07 years" is "7 years"
    k = _key(term)
    if term.isupper():                                        # an acronym the post spells out: "Primary Health Care" for PHC
        for full in re.findall(r"((?:[A-Z][\w&'-]*\s+(?:of\s+|and\s+|for\s+|in\s+)?){1,7})\(\s*" + re.escape(term) + r"\s*\)", advert_text or ""):
            words = [x for x in re.findall(r"[a-z]{3,}", full.lower()) if x not in ("and", "for", "the")]
            if words and all(x in text for x in words[-len(term):]):
                return True
    if k in SAME_AS:
        return bool(re.search(SAME_AS[k], text))
    m = re.fullmatch(r"(\d+)\s*(?:-|to)?\s*(\d*)\s*-?\s*years?", term.strip().lower())
    if m:
        return all(re.search(r"\b" + n + r"\b(?:\W+\w+){0,5}?\W+years?\b", text) for n in m.groups() if n)
    return False


def requirements_kept(post_reqs, advert_reqs):
    """What the rewritten requirements left out of the advert's own list: every NQF level, number of years,
    licence code, registration body or acronym, licence, degree, diploma and matric must still be there.
    Empty list means nothing was lost, so the rewritten list can replace the advert's."""
    have = _key(" ".join(post_reqs or []))
    lost = []
    for m in list(KEY_TERMS.finditer(advert_reqs or "")) + list(ACRONYM.finditer(advert_reqs or "")):
        t = m.group(0)
        if t.upper() in SKIP_TERMS or t in CAPS_WORDS:
            continue
        if t.isupper() and len(t) > 3 and t.lower() in (advert_reqs or "").lower().replace(t.lower(), "", 1):
            continue                                   # an ordinary word the advert also writes in small letters
        if t.isupper() and re.search(r"\b[A-Z]{2,}\s+" + re.escape(t) + r"\b|\b" + re.escape(t) + r"\s+[A-Z]{2,}\b", advert_reqs or ""):
            continue                                   # part of a heading in capitals, such as KEY PERFORMANCE AREAS
        if t.isupper() and len(t) > 3 and re.search(r"\b" + t.lower() + r"\b", " ".join(post_reqs or []).lower()):
            continue                                   # a word in capitals that the post uses in small letters
        if _key(t) in have or t in lost:
            continue
        if _said_otherwise(t, post_reqs, advert_reqs):
            continue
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


ADD_MISSING = """You add to a job post written from a job advert. Write one or two plain sentences, in your own words, that explain
these requirements from the advert: {terms}. Say what each one means for the applicant and whether the advert makes it
compulsory. Keep every number, code and abbreviation exactly as the advert writes it. Do not copy the advert's sentences.
Do not add anything the advert does not say. No lists, no headings, no dashes. Return JSON only: {{"sentences": "..."}}"""


REPHRASE = """Rewrite this one sentence from a job post so that it says the same thing in clearly different words from the
job advert: change the order and the wording, and do not reuse any run of five or more words from the advert. Keep every
fact, number, name, code and abbreviation exactly. Add nothing. No dashes. Return JSON only: {"sentence": "..."}"""


def rephrase(src, sentence):
    body = json.dumps({"model": MODEL, "stream": False, "think": False, "format": "json",
                       "options": {"temperature": 0.4, "num_ctx": 8192},
                       "messages": [{"role": "system", "content": REPHRASE},
                                    {"role": "user", "content": "ADVERT:\n" + src + "\n\nSENTENCE:\n" + sentence}]}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        out = json.loads(json.loads(r.read())["message"]["content"])
    return str(out.get("sentence") or sentence).strip()


def add_missing(src, terms):
    body = json.dumps({"model": MODEL, "stream": False, "think": False, "format": "json",
                       "options": {"temperature": 0.2, "num_ctx": 8192},
                       "messages": [{"role": "system", "content": ADD_MISSING.format(terms=terms)},
                                    {"role": "user", "content": "ADVERT:\n" + src}]}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        out = json.loads(json.loads(r.read())["message"]["content"])
    return str(out.get("sentences") or "").strip()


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
        copies = [p for p in probs if p.startswith('"') and '" is copied from the advert' in p]
        if copies and len(copies) == len(probs):
            try:                                   # only copied runs: have each sentence that holds one said again in other words
                fixed = dict(post)
                for p in copies:
                    run = p[1:p.index('" is copied')]
                    for k in PARAS:
                        sents = re.split(r"(?<=[.!?])\s+", fixed.get(k) or "")
                        for i, sen in enumerate(sents):
                            if run.split()[0] in sen and run.split()[-1].strip(".") in sen:
                                sents[i] = rephrase(src, sen)
                        fixed[k] = " ".join(sents)
                probs = check(fixed, src) or verify(fixed, src)
                if not probs:
                    post = fixed
                    break
            except Exception:
                pass
        lost = [p for p in probs if p.startswith("the requirements paragraph leaves out: ")]
        if lost and len(lost) == len(probs):
            try:                                   # only items left out: ask for the missing sentences, add them, check again
                terms = lost[0][len("the requirements paragraph leaves out: "):].split(". Explain")[0]
                fixed = dict(post, requirements=post["requirements"].rstrip() + " " + add_missing(src, terms))
                probs = check(fixed, src) or verify(fixed, src)
                if not probs:
                    post = fixed
                    break
            except Exception:
                pass
        trimmed = drop_bad(post, src)
        if trimmed is not post and not verify(trimmed, src):
            post, probs = trimmed, []
            break
        feedback = "\n".join("- " + p for p in probs)
    prev_rec = load(j["id"]) or {}
    runs = (prev_rec.get("runs", 1) + 1) if prev_rec.get("hash") == advert_hash(j) and prev_rec.get("rules") == RULES_VERSION else 1
    return {"id": j["id"], "hash": advert_hash(j), "model": MODEL, "written": time.strftime("%Y-%m-%d"),
            "tries": tries, "runs": runs, "failed": bool(probs), "verified": not probs, "model_error": model_error,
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


def advert_words(j):
    """Words the employer wrote about the job itself: duties, requirements and the About text, without our own
    one-line summary ("X is hiring a Y, based in Z") and without the how-to-apply part."""
    about = re.split(r"\n\s*How to apply\s*:", j.get("about_role") or "", flags=re.I)[0]
    about = re.sub(r"^[^\n.]*\b(?:is hiring|is offering)\b[^\n]*", "", about.strip())     # our summary line
    return len(" ".join([about, j.get("responsibilities") or "", j.get("requirements") or ""]).split())


def writable(j):
    """Enough of an advert to write a full post from without making anything up."""
    return advert_words(j) >= 40 and len((j.get("responsibilities") or "").split()) + len(about_words(j)) >= 8


def about_words(j):
    about = re.split(r"\n\s*How to apply\s*:", j.get("about_role") or "", flags=re.I)[0]
    return re.sub(r"^[^\n.]*\b(?:is hiring|is offering)\b[^\n]*", "", about.strip()).split()


def pending(jobs):
    out, seen = [], set()
    for j in jobs:
        if j.get("id") in seen:
            continue                                   # the same id twice in jobs.json: write it once
        seen.add(j.get("id"))
        if not j.get("id") or j.get("status", "live") != "live":
            continue
        if not writable(j):
            continue                                   # too little in the advert to write a post from
        old = load(j["id"])
        if old and old.get("hash") == advert_hash(j):
            if old.get("verified") and not check(tidy(dict(old.get("post") or {})), advert(j)):
                continue                               # written and checked for this exact advert
        out.append(j)
    out.sort(key=lambda j: j.get("posted_date") or "", reverse=True)   # newest first
    return out


def drop_bad(post, src):
    """Take out the sentences that copy the advert or name something the advert does not have. Taking text out adds
    nothing, so what is left is kept only if it still passes every check (every requirement still there)."""
    p = dict(post)
    for _ in range(4):
        bad = []
        for x in check(p, src):
            m = re.match(r'"(.+?)" is copied', x)
            if m:
                ws = m.group(1).split()
                bad += [ws[:3], ws[-3:]]
            m = re.match(r"(\S+) is not in the advert", x)
            if m:
                bad.append([m.group(1)])
        if not bad:
            break
        for k in PARAS:
            sents = re.split(r"(?<=[.!?])\s+", p.get(k) or "")
            p[k] = " ".join(x for x in sents if not any(all(t in x for t in b) for b in bad))
    return p if not check(p, src) else post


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
        cand = drop_bad(tidy(dict(cand)), src)
        probs = check(cand, src)
        if not stale:
            probs += [p for p in r.get("problems", []) if p.startswith("not supported by the advert: ")
                      and _overlap(p[29:], src) < 0.8]        # the fixed checks were just run again; keep only the reader's flags
        if probs:
            continue
        r.update(hash=advert_hash(j), post=cand, draft=None, verified=True, failed=False, problems=[],
                 rules=RULES_VERSION, revalidated=time.strftime("%Y-%m-%d"))
        with open(os.path.join(POSTS, page_id(j["id"]) + ".json"), "w", encoding="utf-8") as f:
            json.dump(scrub(r), f, ensure_ascii=False, indent=1)
        kept += 1
    print(f"revalidated {kept} posts", file=sys.stderr)


def push_progress(branch):
    """Push what this runner has written so far to its own branch, so the posts can be read while the run goes on."""
    import subprocess
    cmd = (f'cd {OUT} && (git init -q 2>/dev/null; git checkout -q -B {branch}; git add -A; '
           f'git -c user.name=github-actions -c user.email=actions@github.com commit -qm progress; '
           f'git push -qf "https://x-access-token:$GITHUB_TOKEN@github.com/$GITHUB_REPOSITORY" {branch}) >/dev/null 2>&1')
    subprocess.run(cmd, shell=True)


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
    queue, recs = list(todo), {}
    while queue:                                   # a post that fails goes to the back and is written again while time is left
        j = queue.pop(0)
        if time.time() - start > MAX_SECONDS:
            print("time budget reached, the rest waits for the next run", file=sys.stderr)
            break
        t0 = time.time()
        rec = scrub(write_one(j, recs.get(j["id"]) or load(j["id"])))
        recs[j["id"]] = rec
        if rec["failed"]:
            queue.append(j)
        with open(os.path.join(OUT, page_id(j["id"]) + ".json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        done += 1
        failed += rec["failed"]
        if os.environ.get("PROGRESS_BRANCH") and done % 5 == 0:
            push_progress(os.environ["PROGRESS_BRANCH"])
        print(f'{j["id"]} {round(time.time() - t0)}s tries={rec["tries"]} {"FAILED " + "; ".join(rec["problems"]) if rec["failed"] else "ok"}',
              file=sys.stderr, flush=True)
    print(f"Shard {a.shard}/{a.shards}: {done} written, {failed} failed checks, {len(todo) - done} left.", file=sys.stderr)


if __name__ == "__main__":
    main()
