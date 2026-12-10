"""Pilot: write job posts with a local open model (Qwen3 8B via Ollama) on the GitHub runner. No API key."""
import json, re, sys, time, urllib.request
MODEL = sys.argv[2] if len(sys.argv) > 2 else "qwen3:8b"
RULES = """You rewrite one South African job advert into a short, clear post for job seekers.
Rules:
- Use ONLY facts stated in the advert. Never add pay, dates, benefits, locations or requirements that are not in it.
- Plain South African English. Short sentences. No hype words (exciting, dynamic, amazing, opportunity awaits, passionate, thrilled).
- Never use the characters — or –.
- Write about the employer in the third person ("Heineken asks for...", "The advert says...").
Return JSON only, with these keys:
"intro": 2 sentences: who is hiring, for what post, where, and what the job is about.
"read_first": 1 or 2 sentences with the conditions that decide who can apply (qualification, years of experience, licence, registration, where you must live, age). If the advert contradicts itself, say so.
"duties": list of up to 10 short action lines, rewritten in plain words.
"requirements": list of up to 8 short lines, from the advert's requirements only.
"mistakes": list of 2 or 3 common application mistakes for THIS advert, based only on what it asks for."""

def advert(j):
    return "\n".join(f"{k}: {j.get(k) or ''}" for k in ("job_title", "employer", "location", "province", "employment_type", "salary", "closing_date")) + \
        "\n\nABOUT:\n" + (j.get("about_role") or "") + "\n\nDUTIES:\n" + (j.get("responsibilities") or "") + "\n\nREQUIREMENTS:\n" + (j.get("requirements") or "")

def ask(text):
    body = json.dumps({"model": MODEL, "stream": False, "think": False, "format": "json",
                       "options": {"temperature": 0.2, "num_ctx": 8192},
                       "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": "ADVERT:\n" + text}]}).encode()
    r = urllib.request.urlopen(urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"}), timeout=1800)
    return json.loads(r.read())

def check(post, src):
    """Every number and every all-caps acronym in the post must appear in the advert; no banned words or dashes."""
    txt = json.dumps(post, ensure_ascii=False)
    low = src.lower().replace(",", "").replace(" ", "")
    probs = []
    for n in set(re.findall(r"\d[\d,\s]*\d|\d", txt)):
        if n.replace(",", "").replace(" ", "") not in low:
            probs.append(f"number not in advert: {n}")
    for a in set(re.findall(r"\b[A-Z]{2,6}\b", txt)):
        if a not in src and a not in ("JSON",):
            probs.append(f"acronym not in advert: {a}")
    for w in ("exciting", "dynamic", "amazing", "opportunity awaits", "passionate", "thrilled", "—", "–"):
        if w in txt.lower():
            probs.append(f"banned: {w}")
    return probs

jobs = json.load(open(sys.argv[1]))
out = []
for j in jobs:
    src = advert(j); t0 = time.time()
    try:
        r = ask(src); post = json.loads(r["message"]["content"])
    except Exception as e:
        out.append({"id": j["id"], "error": str(e)[:300]}); continue
    out.append({"id": j["id"], "title": j["job_title"], "employer": j["employer"], "seconds": round(time.time() - t0),
                "in_tokens": r.get("prompt_eval_count"), "out_tokens": r.get("eval_count"), "post": post, "problems": check(post, src)})
    print(j["id"], out[-1]["seconds"], "s", len(out[-1]["problems"]), "problems", flush=True)
    json.dump(out, open("agent/out_" + MODEL.replace(":", "_").replace("/", "_") + ".json", "w"), ensure_ascii=False, indent=1)
