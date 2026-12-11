"""Add a "meteorites" list to each region's places.json.

Source: NASA Open Data Portal "Meteorite Landings" (Meteoritical Society data,
public domain), saved as data/meteorites_nasa.csv. Its id is the Meteoritical
Bulletin code, so each row links to the Bulletin's record. Known "hammers"
(meteorites that struck a building or vehicle) come from data/meteorite_hammers.json.
Usage: python pipeline/harvest_meteorites.py [region ids...]
"""
import csv, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
regions = json.load(open(f"{D}/regions.json", encoding="utf-8"))
want = set(sys.argv[1:])
hammers = json.load(open(f"{D}/meteorite_hammers.json", encoding="utf-8"))
rows = [r for r in csv.DictReader(open(f"{D}/meteorites_nasa.csv", encoding="utf-8"))
        if r["lat"] not in ("", "NA") and r["long"] not in ("", "NA") and not (float(r["lat"]) == 0 and float(r["long"]) == 0)]
for reg in regions:
    if want and reg["id"] not in want:
        continue
    w, s, e, n = reg["bbox"]
    out = []
    for r in rows:
        lat, lng = float(r["lat"]), float(r["long"])
        if not (w <= lng <= e and s <= lat <= n):
            continue
        fell = r["fall"] == "Fell"
        pl = {"id": f"metbull:{r['id']}", "type": "meteorite-fall" if fell else "meteorite-find",
              "name": r["name"], "lat": lat, "lng": lng, "class": r["class"],
              "mass_g": float(r["mass"]) if r["mass"] not in ("", "NA") else None,
              "year": r["year"] if r["year"] not in ("", "NA") else None,
              "url": f"https://www.lpi.usra.edu/meteor/metbull.php?code={r['id']}", "source": "nasa-metlandings"}
        h = hammers.get(r["name"])
        if h:
            pl.update(type="meteorite-hammer", struck=h["struck"], hammer_src=h["src"])
        out.append(pl)
    p = os.path.join(D, "regions", reg["id"], "places.json")
    if not os.path.exists(p):
        continue
    d = json.load(open(p, encoding="utf-8"))
    d["meteorites"] = out
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    print(reg["id"], len(out), "meteorites")
