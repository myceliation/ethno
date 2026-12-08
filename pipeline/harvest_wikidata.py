"""Join iNaturalist taxa to Wikidata and pull use-related statements.

Usage: python3 harvest_wikidata.py IN_INAT.json OUT.json
For each taxon with a Wikidata item (matched on P3151, iNaturalist taxon ID):
  P789  edibility (mostly fungi)
  P366  has use
  P703  reverse: chemical compounds recorded as "found in taxon" (largely LOTUS data)
"""
import os, json, sys, time, urllib.parse, urllib.request

EP = "https://query.wikidata.org/sparql"
UA = {"User-Agent": "ethno-harvester (myceliation.github.io/ethno)", "Accept": "application/sparql-results+json"}

Q = """
SELECT ?inat ?item
  (GROUP_CONCAT(DISTINCT ?edL; separator="|") AS ?edib)
  (GROUP_CONCAT(DISTINCT ?useL; separator="|") AS ?uses)
  (COUNT(DISTINCT ?c) AS ?ncomp)
  (GROUP_CONCAT(DISTINCT ?cL; separator="|") AS ?comps)
WHERE {
  VALUES ?inat { %s }
  ?item wdt:P3151 ?inat .
  OPTIONAL { ?item wdt:P789 ?ed . ?ed rdfs:label ?edL . FILTER(LANG(?edL)="en") }
  OPTIONAL { ?item wdt:P366 ?use . ?use rdfs:label ?useL . FILTER(LANG(?useL)="en") }
  OPTIONAL { ?c wdt:P703 ?item . OPTIONAL { ?c rdfs:label ?cL . FILTER(LANG(?cL)="en") } }
} GROUP BY ?inat ?item
"""

def run(ids):
    vals = " ".join(f'"{i}"' for i in ids)
    body = urllib.parse.urlencode({"query": Q % vals}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(EP, data=body, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=120))["results"]["bindings"]
        except Exception as e:
            print("retry", attempt, e, file=sys.stderr)
            time.sleep(10 * (attempt + 1))
    return []

def main(inp, out):
    taxa = json.load(open(inp))
    ids = [str(t["id"]) for t in taxa]
    res, B = {}, 200
    # ETHNO_WD_REUSE=1: copy answers for taxa another region has already asked about (most species are
    # shared between neighbouring states) and query only the rest. Leave unset for a full monthly refresh.
    if os.environ.get("ETHNO_WD_REUSE"):
        import glob
        known = {}
        for f in glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(out))), "*", "wikidata.json")):
            inat_f = os.path.join(os.path.dirname(f), "inat.json")
            if os.path.abspath(f) == os.path.abspath(out) or not os.path.exists(inat_f):
                continue
            try:
                got = json.load(open(f, encoding="utf-8"))
                asked = [str(t["id"]) for t in json.load(open(inat_f, encoding="utf-8"))]
            except Exception:
                continue
            for a in asked:
                known.setdefault(a, got.get(a))
        for i in ids:
            if known.get(i):
                res[i] = known[i]
        ids = [i for i in ids if i not in known]
        print(len(res), "reused;", len(ids), "to ask Wikidata", file=sys.stderr)
    for i in range(0, len(ids), B):
        for b in run(ids[i:i + B]):
            res[b["inat"]["value"]] = {
                "qid": b["item"]["value"].rsplit("/", 1)[1],
                "edibility": [x for x in b["edib"]["value"].split("|") if x],
                "uses": [x for x in b["uses"]["value"].split("|") if x],
                "n_compounds": int(b["ncomp"]["value"]),
                "compounds": [x for x in b["comps"]["value"].split("|") if x][:400],
            }
        time.sleep(1)
        if i % 2000 == 0:
            print(i, len(res), file=sys.stderr)
    json.dump(res, open(out, "w"))
    print(len(res), "matched")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
