"""Map old plant names (e.g. from Moerman 1998) to current names used by iNaturalist.

Usage: python3 resolve_synonyms.py NAMES.json INAT.json OUT.json
Asks the GBIF species-match API for the accepted name of every name that is not
already an iNaturalist name in the region. Only names whose accepted form is in
the regional iNaturalist list are kept.
"""
import json, sys, time, urllib.parse, urllib.request
names = list(json.load(open(sys.argv[1])))
inat = {r["name"] for r in json.load(open(sys.argv[2]))}
import os
state = json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else {"map": {}, "done": []}
out, done = state["map"], set(state["done"])
todo = [n for n in names if n not in inat and n not in done]
for i, n in enumerate(todo):
    u = "https://api.gbif.org/v1/species/match?kingdom=Plantae&name=" + urllib.parse.quote(n)
    try:
        d = json.load(urllib.request.urlopen(u, timeout=30))
    except Exception:
        time.sleep(2); continue
    acc = d.get("species") if d.get("matchType") in ("EXACT", "FUZZY") else None
    if acc and acc in inat and acc != n:
        out[n] = acc
    done.add(n)
    if i % 100 == 0:
        json.dump({"map": out, "done": sorted(done)}, open(sys.argv[3], "w"))
    time.sleep(0.1)
json.dump({"map": out, "done": sorted(done)}, open(sys.argv[3], "w"))
print(len(todo), "checked;", len(out), "mapped to current NJ names")
