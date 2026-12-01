"""Open-access papers about each species' uses, from CORE (core.ac.uk), which indexes
papers held by university repositories and open-access journals worldwide.

Usage: CORE_KEY=... python3 harvest_core.py [MAX_SPECIES]
Takes tagged species from every built region, most-observed first (default 600).
Writes data/core_papers.json: {binomial: [[title, year, doi, link], ...]}. Resumable.
Only bibliographic facts and links are kept, not abstracts or full text.
"""
import glob, json, os, sys, time, urllib.parse, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "core_papers.json")
KEY = os.environ.get("CORE_KEY", "")
USE = '(edible OR medicinal OR ethnobotany)'

def search(name):
    q = f'"{name}" AND {USE}'
    url = "https://api.core.ac.uk/v3/search/works/?" + urllib.parse.urlencode({"q": q, "limit": 8})
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {KEY}", "User-Agent": "EthnoHarvester/0.2 (https://myceliation.github.io/ethno)"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            time.sleep(15 if e.code == 429 else 5 * (attempt + 1))
        except Exception:
            time.sleep(5 * (attempt + 1))
    return None

def main(limit=600):
    if not KEY:
        sys.exit("Set CORE_KEY first (free at core.ac.uk/services/api).")
    ents = {}
    for f in glob.glob(os.path.join(ROOT, "docs", "data", "*", "entries.json")):
        for e in json.load(open(f, encoding="utf-8")):
            if isinstance(e["id"], int) and e.get("t") and " " in e["n"]:
                ents[e["n"]] = max(ents.get(e["n"], 0), e.get("o") or 0)
    names = sorted(ents, key=lambda n: -ents[n])[: int(limit)]
    out = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    todo = [n for n in names if n not in out]
    print(len(todo), "species to search", flush=True)
    for i, n in enumerate(todo, 1):
        d = search(n)
        if d is None:
            continue
        rows = []
        for r in d.get("results", []):
            title = (r.get("title") or "").strip()
            if not title or n.split()[0].lower() not in (title + " " + (r.get("abstract") or "")).lower():
                continue
            link = r.get("downloadUrl") or (f"https://doi.org/{r['doi']}" if r.get("doi") else f"https://core.ac.uk/works/{r.get('id')}")
            rows.append([title[:200], r.get("yearPublished"), r.get("doi"), link])
        out[n] = rows[:6]
        if i % 25 == 0:
            json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False); print(i, flush=True)
        time.sleep(1.2)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(sum(1 for v in out.values() if v), "species with papers")

if __name__ == "__main__":
    main(*sys.argv[1:])
