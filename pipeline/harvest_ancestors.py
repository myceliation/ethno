"""Fetch name, rank and common name for every ancestor taxon (for subtree browsing).

Usage: python3 harvest_ancestors.py IN_INAT.json OUT.json
Resumable: already-fetched IDs in OUT.json are skipped.
"""
import json, os, sys, time, urllib.request

def main(inp, out):
    taxa = json.load(open(inp))
    want = sorted({a for t in taxa for a in t["ancestry"][:-1]})
    have = json.load(open(out)) if os.path.exists(out) else {}
    todo = [i for i in want if str(i) not in have]
    start = time.time()
    for i in range(0, len(todo), 30):
        if time.time() - start > 540:
            break
        ids = ",".join(map(str, todo[i:i + 30]))
        url = f"https://api.inaturalist.org/v1/taxa/{ids}?per_page=30"
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ethno-harvester"}), timeout=60))
        except Exception:
            time.sleep(10)
            continue
        for t in d["results"]:
            have[str(t["id"])] = [t["name"], t["rank"], t.get("preferred_common_name")]
        time.sleep(1)
    json.dump(have, open(out, "w"))
    print(len(have), "of", len(want))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
