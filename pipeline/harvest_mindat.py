"""Harvest New Jersey mineral localities and their minerals from the Mindat API.

Needs a free Mindat API key: sign in at mindat.org, then request a key from the
OpenMindat API page. Set it in the environment as MINDAT_KEY, or as a GitHub
Actions secret with the same name.

Usage: MINDAT_KEY=... python3 harvest_mindat.py OUT.json
Status: written against the OpenMindat v1 API documentation; not yet run,
because no key is available. Check field names on the first run.
"""
import json, os, sys, time, urllib.parse, urllib.request

KEY = os.environ.get("MINDAT_KEY")
BASE = "https://api.mindat.org/v1"

def get(path, **params):
    url = f"{BASE}/{path}/?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Token {KEY}", "User-Agent": "ethno-harvester"})
    return json.load(urllib.request.urlopen(req, timeout=60))

def main(out):
    if not KEY:
        sys.exit("Set MINDAT_KEY first.")
    locs, page = [], 1
    while True:
        d = get("localities", country="USA", txt="New Jersey", page=page, page_size=500)
        locs += d.get("results", [])
        if not d.get("next"):
            break
        page += 1
        time.sleep(1)
    json.dump({"localities": locs}, open(out, "w"))
    print(len(locs), "localities")

if __name__ == "__main__":
    main(sys.argv[1])
