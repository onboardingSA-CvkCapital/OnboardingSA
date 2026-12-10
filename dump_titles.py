"""Save the raw PDF text of DPSA circulars and KZN Health adverts, plus the titles parsed from them."""
import os, json, sys
os.makedirs("probe22", exist_ok=True)
import scrape_dpsa, scrape_kznhealth
n = [0]
orig_d = scrape_dpsa.pdf_to_text
def dump_d(path):
    t = orig_d(path); n[0] += 1
    open(f"probe22/dpsa_{n[0]:03d}.txt", "w").write(t); return t
scrape_dpsa.pdf_to_text = dump_d
orig_k = scrape_kznhealth.pdf_to_text
def dump_k(data, force_ocr=False):
    t = orig_k(data, force_ocr); n[0] += 1
    open(f"probe22/kzn_{n[0]:03d}.txt", "w").write(t); return t
scrape_kznhealth.pdf_to_text = dump_k
rows = scrape_dpsa.scrape(3)
json.dump([[r["id"], r["job_title"]] for r in rows], open("probe22/dpsa_titles.json", "w"), indent=0)
rows = scrape_kznhealth.scrape()
json.dump([[r["id"], r["job_title"]] for r in rows], open("probe22/kzn_titles.json", "w"), indent=0)
