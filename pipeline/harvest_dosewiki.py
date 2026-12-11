"""Build docs/data/dosewiki.json: which Ethno taxa and compounds have an article on dose.wiki.

dose.wiki (Josie Kins and contributors) has a public read-only API: https://dose.wiki/api/v1/openapi.json.
Only names and links are kept. No dosage or preparation text is stored or shown.
Usage: python pipeline/harvest_dosewiki.py
"""
import json, os, re, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://dose.wiki/api/v1"
UA = {"User-Agent": "ethno-site-build (static site; links only)"}
get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))

subs, cur = [], None
while True:
    d = get(f"{API}/substances?limit=100" + (f"&cursor={cur}" if cur else ""))
    subs += d["data"]; cur = d["pagination"].get("next_cursor")
    if not cur or not d["data"]: break
    time.sleep(1)

# Compounds with a clear psychoactive role; common ones that LOTUS lists for almost everything are left out.
COMPOUNDS = {"scopolamine", "nicotine", "ephedrine", "mescaline", "dmt", "5-meo-dmt", "psilocin", "psilocybin", "lsa",
             "glaucine", "huperzine-a", "ibogaine", "cathinone", "morphine", "codeine", "salvinorin a", "muscimol",
             "ibotenic acid", "harmine", "harmaline", "bufotenin", "atropine", "hyoscyamine", "thujone", "myristicin", "kavain"}
# Words that are also genus names but appear here as places or in passing (checked 11 Dec 2026).
STOP = {"Virginia", "Bulgaria", "Argentina", "Largus", "Mexico", "India", "China", "Africa", "America", "Europe"}
STOP_PAIR = {("Amanita", "lagochilus-inebrians")}
genera = {v[0] for v in json.load(open(f"{ROOT}/data/ancestors.json", encoding="utf-8")).values() if v[1] == "genus"}
NATURAL = re.compile(r"plant|mushroom|fung|tree|shrub|seed|root|bark|leaf|flower|herb|cactus|vine|toad|alkaloid|naturally", re.I)
out = {"t": {}, "sp": {}, "g": {}, "c": {}, "retrieved": time.strftime("%Y-%m-%d")}
for s in subs:
    slug, title = s["slug"], s["title"]
    if title.lower() in COMPOUNDS:
        out["c"][title.lower()] = slug; out["t"][slug] = title
    if not NATURAL.search(s.get("summary", "")):
        continue
    a = get(f"{API}/substances/{slug}")["data"]; time.sleep(1)
    text = json.dumps([a.get(k) for k in ("summary", "identification", "classification", "history_culture")], ensure_ascii=False)
    text = re.sub(r"[*_]", "", text)
    hit = False
    for g, sp in set(re.findall(r"\b([A-Z][a-z]+)(?:\s+([a-z]{3,}))?\b", text)):
        if g not in genera or g in STOP or (g, slug) in STOP_PAIR: continue
        hit = True
        out["g"].setdefault(g, []).append(slug)
        if sp: out["sp"].setdefault(f"{g} {sp}", []).append(slug)
    if hit: out["t"][slug] = title
for k in ("g", "sp"):
    out[k] = {n: sorted(set(v)) for n, v in out[k].items()}
json.dump(out, open(f"{ROOT}/docs/data/dosewiki.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(subs), "substances;", len(out["t"]), "linked;", len(out["g"]), "genera;", len(out["sp"]), "species names;", len(out["c"]), "compounds")
