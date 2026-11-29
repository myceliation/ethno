"""Monthly observation counts (seasonality) for a region's tagged species.

Usage: ETHNO_REGION=us-nj python3 harvest_phenology.py [MAX_SPECIES]
Reads docs/data/<region>/entries.json (run compile first), picks tagged species with the
most observations, and asks iNaturalist for a month-of-year histogram of each.
Resumable: species already in data/regions/<region>/phenology.json are skipped.
The site fetches seasonality live for species not covered here.
"""
import json, os, sys
import region
from polite import fetch_json

REG = region.get()
out = os.path.join(REG["dir"], "phenology.json")
have = json.load(open(out)) if os.path.exists(out) else {}
ents = json.load(open(os.path.join(region.ROOT, "docs", "data", REG["id"], "entries.json")))
pick = sorted([e for e in ents if isinstance(e["id"], int) and e.get("t") and (e.get("o") or 0) >= 5],
              key=lambda e: -(e.get("o") or 0))[: int(sys.argv[1]) if len(sys.argv) > 1 else 800]
done = 0
for e in pick:
    if str(e["id"]) in have:
        continue
    try:
        d = fetch_json(f"https://api.inaturalist.org/v1/observations/histogram?taxon_id={e['id']}&place_id={REG['inat_place_id']}"
                       "&interval=month_of_year&verifiable=true")
        m = d["results"]["month_of_year"]
        have[str(e["id"])] = [m.get(str(i), 0) for i in range(1, 13)]
    except Exception as ex:
        print(e["n"], "error", ex)
        continue
    done += 1
    if done % 50 == 0:
        json.dump(have, open(out, "w"))
        print(done, "species", flush=True)
json.dump(have, open(out, "w"))
print(len(have), "species with seasonality in", REG["id"])
