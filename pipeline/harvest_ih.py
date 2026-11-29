"""Harvest herbaria and fungaria in New Jersey from Index Herbariorum (NYBG).

Usage: python3 harvest_ih.py OUT.json
Uses the public Index Herbariorum API. Field names follow its documentation;
missing fields are skipped rather than guessed.
"""
import json, sys, urllib.parse
from polite import fetch_json, Refused
import region as _region

def main(out):
    url = "https://sweetgum.nybg.org/science/api/v1/institutions/search?" + urllib.parse.urlencode({"state": _region.get()["state"]})
    try:
        d = fetch_json(url)
    except Refused as e:
        sys.exit(f"REFUSED: {e}")
    rows = []
    for r in d.get("data", []):
        loc = r.get("location") or {}
        addr = r.get("address") or {}
        rows.append({"id": "ih:" + str(r.get("code") or r.get("irn")), "type": "collection-herbarium",
                     "name": r.get("organization") or r.get("division") or r.get("code"),
                     "code": r.get("code"), "lat": loc.get("lat"), "lng": loc.get("lon"),
                     "city": addr.get("physicalCity"), "specimens": r.get("specimenTotal"),
                     "status": r.get("currentStatus"),
                     "url": f"https://sweetgum.nybg.org/science/ih/herbarium-details/?irn={r.get('irn')}" if r.get("irn") else None,
                     "source": "index-herbariorum"})
    json.dump(rows, open(out, "w"), ensure_ascii=False, indent=1)
    print(len(rows), "herbaria")

if __name__ == "__main__":
    main(sys.argv[1])
