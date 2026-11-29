"""Find public-domain copies of bibliography works in the Biodiversity Heritage Library.

Usage: BHL_KEY=... python3 harvest_bhl.py BIBLIOGRAPHY.json OUT.json
Needs a free BHL API key (biodiversitylibrary.org, account page, "API key").
BHL's robots.txt allows search and reference use and forbids AI training;
this tool only looks up catalog records and stores links.
"""
import json, os, sys, urllib.parse
from polite import fetch_json, Refused

KEY = os.environ.get("BHL_KEY")

def main(inp, out):
    if not KEY:
        sys.exit("Set BHL_KEY first.")
    bib = json.load(open(inp))
    prev = json.load(open(out)) if os.path.exists(out) else {}
    for b in bib:
        if b["id"] in prev:
            continue
        q = urllib.parse.urlencode({"op": "PublicationSearch", "searchterm": b["title"], "searchtype": "C",
                                    "format": "json", "apikey": KEY})
        try:
            d = fetch_json("https://www.biodiversitylibrary.org/api3?" + q)
        except Refused as e:
            sys.exit(f"REFUSED: {e}")
        hits = []
        for r in (d.get("Result") or [])[:3]:
            url = r.get("TitleUrl") or r.get("ItemUrl") or r.get("PartUrl")
            if url:
                hits.append({"title": r.get("Title"), "year": r.get("PublicationDate") or r.get("Date"), "url": url})
        prev[b["id"]] = hits
        json.dump(prev, open(out, "w"), ensure_ascii=False, indent=1)
    found = sum(1 for v in prev.values() if v)
    print(f"{found} of {len(prev)} works have BHL matches (check each match by hand)")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
