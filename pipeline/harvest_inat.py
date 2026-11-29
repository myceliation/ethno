"""Harvest every species with verifiable iNaturalist observations in a place.

Usage: python3 harvest_inat.py PLACE_ID OUT.json
Pages through /v1/observations/species_counts at one request per second,
which is within iNaturalist's published API guidance.
"""
import json, sys, time, urllib.request

API = "https://api.inaturalist.org/v1/observations/species_counts"
UA = {"User-Agent": "ethno-harvester (myceliation.github.io/ethno)"}

def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:  # retry with backoff on network or rate errors
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(url)

def main(place, out):
    rows, page = [], 1
    while True:
        d = get(f"{API}?place_id={place}&verifiable=true&per_page=500&page={page}")
        for r in d["results"]:
            t = r["taxon"]
            rows.append({
                "id": t["id"], "name": t["name"], "rank": t["rank"],
                "common": t.get("preferred_common_name"),
                "iconic": t.get("iconic_taxon_name"),
                "ancestry": t.get("ancestor_ids", []),
                "obs": r["count"],
                "threatened": t.get("threatened", False),
                "introduced": t.get("introduced"), "native": t.get("native"),
                "endemic": t.get("endemic"),
            })
        if page * 500 >= d["total_results"]:
            break
        page += 1
        time.sleep(1)
    # Establishment means in this place: species iNaturalist lists as introduced or native here.
    for flag in ("introduced", "native"):
        ids, page = set(), 1
        while True:
            d = get(f"{API}?place_id={place}&verifiable=true&{flag}=true&per_page=500&page={page}")
            ids |= {r["taxon"]["id"] for r in d["results"]}
            if page * 500 >= d["total_results"]:
                break
            page += 1
            time.sleep(1)
        for r in rows:
            if r["id"] in ids and not r.get("est"):
                r["est"] = flag
        time.sleep(1)
    json.dump(rows, open(out, "w"))
    print(len(rows), "taxa")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
