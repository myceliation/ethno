"""Candidate abandoned orchards and farms in New Jersey from NJ DEP land use/land cover.

Method: in each NJ DEP change layer (1995-2002, 2002-2007, 2007-2012, 2012-2015), find polygons
that were orchard (2200) or farmland (2100, 2140, 2300, 2400) in the earlier year and are old
field (4410-4411), brush (4420-4440) or forest (41xx-43xx) in the later year. Also every polygon
mapped in 2015 as "former agricultural wetland" (2150). Each candidate is the centroid of its
polygon, with acres, years and classes, so it can be checked on old aerial photos.

Usage: python3 harvest_landuse_nj.py OUT.json
Source: NJ DEP Land Use/Land Cover (public records, Modified Anderson classification).
"""
import json, sys, time, urllib.parse
from polite import fetch_json

BASE = "https://mapsdep.nj.gov/arcgis/rest/services/Features/Land_lu/MapServer"
ORCH = ("2200",)
FARM = ("2100", "2140", "2300", "2400")
WILD_CODES = ["4410", "4411", "4420", "4430", "4440", "4110", "4120", "4210", "4220", "4221", "4222", "4230", "4311", "4312", "4321", "4322"]

def inlist(codes, numeric):
    return "(" + ",".join(c if numeric else repr(c) for c in codes) + ")"
# layer id, old field, new field, old year, new year
LAYERS = [(11, "LU95", "LU02", 1995, 2002), (7, "LU02", "LU07", 2002, 2007), (0, "LU07", "LU12", 2007, 2012), (13, "LU12", "LU15", 2012, 2015)]

def centroid(geom):
    best = max(geom.get("rings", [[]]), key=len)
    if not best:
        return None
    xs = [p[0] for p in best]; ys = [p[1] for p in best]
    return round(sum(ys) / len(ys), 5), round(sum(xs) / len(xs), 5)

def query(layer, where, fields):
    out, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": where, "outFields": fields, "returnGeometry": "true", "outSR": 4326,
                                    "maxAllowableOffset": 0.0003, "resultOffset": offset, "resultRecordCount": 1000, "f": "json"})
        d = fetch_json(f"{BASE}/{layer}/query?{q}", timeout=120)
        feats = d.get("features", [])
        out += feats
        if not d.get("exceededTransferLimit") or not feats:
            return out
        offset += len(feats)

def main(path):
    res = []
    for layer, old, new, y0, y1 in LAYERS:
        meta = fetch_json(f"{BASE}/{layer}?f=json")
        names = {f["name"] for f in meta.get("fields", [])}
        numeric = any(f["name"] == old and f["type"] != "esriFieldTypeString" for f in meta.get("fields", []))
        if old not in names or new not in names:
            print(f"layer {layer}: fields {old}/{new} not found; skipping"); continue
        lab0, lab1 = "LABEL" + old[2:], "LABEL" + new[2:]
        for kind, codes in (("orchard-candidate", ORCH), ("farm-candidate", FARM)):
            where = f"{old} IN {inlist(codes, numeric)} AND {new} IN {inlist(WILD_CODES, numeric)}"
            feats = query(layer, where, f"OBJECTID,ACRES,{old},{new},{lab0 if lab0 in names else old},{lab1 if lab1 in names else new}")
            for f in feats:
                c = centroid(f.get("geometry") or {})
                a = f["attributes"]
                if not c or (a.get("ACRES") or 0) < 0.5:
                    continue
                res.append({"id": f"njlu:{layer}:{a['OBJECTID']}", "type": kind, "lat": c[0], "lng": c[1],
                            "name": f"{'Former orchard' if kind == 'orchard-candidate' else 'Former farmland'}, {round(a.get('ACRES') or 0, 1)} acres",
                            "basis": f"NJ DEP land use: {a.get(lab0, a.get(old))} in {y0}, {a.get(lab1, a.get(new))} in {y1}.",
                            "acres": round(a.get("ACRES") or 0, 1), "years": [y0, y1], "source": "njdep-lulc",
                            "url": "https://dep.nj.gov/gis/"})
            print(f"layer {layer} {y0}-{y1} {kind}: {len(feats)}", flush=True)
            time.sleep(1)
    m13 = fetch_json(f"{BASE}/13?f=json")
    num13 = any(f["name"] == "LU15" and f["type"] != "esriFieldTypeString" for f in m13.get("fields", []))
    feats = query(13, "LU15 = 2150" if num13 else "LU15 = '2150'", "OBJECTID,ACRES,LU15,LABEL15")
    for f in feats:
        c = centroid(f.get("geometry") or {}); a = f["attributes"]
        if c:
            res.append({"id": f"njlu:13:{a['OBJECTID']}", "type": "farm-candidate", "lat": c[0], "lng": c[1],
                        "name": f"Former agricultural wetland, {round(a.get('ACRES') or 0, 1)} acres",
                        "basis": "NJ DEP land use 2015: former agricultural wetland (farmed wetland now reverting).",
                        "acres": round(a.get("ACRES") or 0, 1), "years": [None, 2015], "source": "njdep-lulc", "url": "https://dep.nj.gov/gis/"})
    print("former agricultural wetland:", len(feats))
    json.dump(res, open(path, "w"))
    print(len(res), "candidates")

if __name__ == "__main__":
    main(sys.argv[1])
