"""Species interactions from Global Biotic Interactions (GloBI): what each species eats,
what eats it, what it parasitizes or is parasitized by, what it pollinates or visits,
and what it lives on. Open API, no key; records cite their source datasets.

Usage: python3 harvest_globi.py [MAX_SPECIES]
Reads the species with at least one tag from every built region (docs/data/*/entries.json).
Writes data/globi.json: {binomial: {interaction type: {partner: count}}}. Resumable.
"Interacts with" and "co-occurs with" records are dropped: they mostly come from photos
of two organisms together, not from an observed relationship.
"""
import concurrent.futures as cf, glob, json, os, sys, threading, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "globi.json")
API = "https://api.globalbioticinteractions.org/interaction?"
UA = {"User-Agent": "EthnoHarvester/0.2 (https://myceliation.github.io/ethno)"}
DROP = {"interactsWith", "coOccursWith", "adjacentTo", "relatedTo", "hasHabitat", "createsHabitatFor"}
# GloBI reports each relation from both sides; keep the source side and name the reverse.
REVERSE = {"eats": "eatenBy", "preysOn": "preyedUponBy", "parasiteOf": "hasParasite", "pollinates": "pollinatedBy",
           "visitsFlowersOf": "flowersVisitedBy", "pathogenOf": "hasPathogen", "hostOf": "hasHost",
           "endoparasiteOf": "hasEndoparasite", "ectoparasiteOf": "hasEctoparasite", "livesOn": "hasEpibiont",
           "livesInsideOf": "hasEndobiont", "symbiontOf": "symbiontOf", "mutualistOf": "mutualistOf",
           "kills": "killedBy", "dispersalVectorOf": "dispersedBy", "laysEggsOn": "hasEggsLaidOnBy"}
lock = threading.Lock()

def get(params):
    url = API + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.load(r)
        except Exception:
            time.sleep(4 * (attempt + 1))
    return None

def one(name):
    res = {}
    for side, key in (("sourceTaxon", "target_taxon_name"), ("targetTaxon", "source_taxon_name")):
        d = get({side: name, "fields": f"interaction_type,{key}", "limit": 2000, "exactNameMatchOnly": "true"})
        if d is None:
            return None
        for itype, partner in d.get("data", []):
            if not partner or itype in DROP or partner == name:
                continue
            if side == "targetTaxon":
                itype = REVERSE.get(itype, itype + " (reverse)")
            res.setdefault(itype, {})
            res[itype][partner] = res[itype].get(partner, 0) + 1
        time.sleep(0.3)
    return res

def main(limit=None):
    names = []
    for f in sorted(glob.glob(os.path.join(ROOT, "docs", "data", "*", "entries.json"))):
        for e in json.load(open(f, encoding="utf-8")):
            if isinstance(e["id"], int) and e.get("t") and " " in e["n"] and e["n"] not in names:
                names.append(e["n"])
    out = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    todo = [n for n in names if n not in out][: int(limit) if limit else None]
    print(len(names), "tagged species;", len(todo), "to fetch", flush=True)
    done = 0
    with cf.ThreadPoolExecutor(3) as ex:
        for name, res in zip(todo, ex.map(one, todo)):
            if res is None:
                continue
            with lock:
                out[name] = res
                done += 1
                if done % 200 == 0:
                    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
                    print(done, flush=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(len(out), "species with interaction records saved")

if __name__ == "__main__":
    main(*sys.argv[1:])
