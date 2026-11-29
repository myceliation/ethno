"""Region settings shared by every harvester and the compiler.

A region is chosen with the ETHNO_REGION environment variable (default us-nj).
Its settings come from data/regions.json; its harvested files live in data/regions/<id>/.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def all_regions():
    return json.load(open(os.path.join(ROOT, "data", "regions.json")))

def get(region_id=None):
    rid = region_id or os.environ.get("ETHNO_REGION", "us-nj")
    for r in all_regions():
        if r["id"] == rid:
            r = dict(r)
            r["dir"] = os.path.join(ROOT, "data", "regions", rid)
            os.makedirs(r["dir"], exist_ok=True)
            return r
    raise SystemExit(f"Unknown region {rid}; add it to data/regions.json")
