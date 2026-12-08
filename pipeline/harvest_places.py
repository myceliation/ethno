"""Harvest places where species and materials are documented, kept or found.

Sources (all open, no key):
  USGS MRDS      mines, prospects and mineral occurrences (WFS)
  PBDB           fossil collections (Paleobiology Database API)
  GBIF GRSciColl herbaria, fungaria, museums and other natural history collections
  Wikidata       botanical gardens, arboreta, gardens, monasteries; minerals with an NJ type locality
Usage: ETHNO_REGION=us-nj python3 harvest_places.py OUT.json [sections]
"""
import json, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

UA = {"User-Agent": "ethno-harvester (myceliation.github.io/ethno)"}
import region as _region
REG = _region.get()
BBOX = tuple(REG["bbox"])  # west, south, east, north

BOX = {"w": BBOX[0], "s": BBOX[1], "e": BBOX[2], "n": BBOX[3]}

def get(url, accept=None, data=None, timeout=120):
    h = dict(UA)
    if accept:
        h["Accept"] = accept
    req = urllib.request.Request(url, headers=h, data=data)
    return urllib.request.urlopen(req, timeout=timeout).read()

# USGS commodity codes used in MRDS (subset that occurs in the region).
COMMOD = {"ZN": "zinc", "FE": "iron", "MN": "manganese", "CU": "copper", "PB": "lead", "AG": "silver", "AU": "gold",
          "MO": "molybdenum", "U": "uranium", "TI": "titanium", "STN": "stone", "SDG": "sand and gravel", "CLY": "clay",
          "LST": "limestone", "GRT": "garnet", "TLC": "talc", "PEAT": "peat", "GRN": "greensand", "GLC": "glauconite",
          "MRL": "marl", "SIL": "silica", "MCA": "mica", "FLD": "feldspar", "GRA": "graphite", "CR": "chromium",
          "NI": "nickel", "CO": "cobalt", "SN": "tin", "BA": "barite", "AS": "arsenic", "GEM": "gemstone",
          "ZEO": "zeolites", "TRP": "traprock", "QTZ": "quartz", "SLT": "slate", "DIM": "dimension stone"}

def mrds():
    url = ("https://mrdata.usgs.gov/services/wfs/mrds?service=WFS&version=1.0.0&request=GetFeature&typeName=mrds"
           f"&bbox={BBOX[0]},{BBOX[1]},{BBOX[2]},{BBOX[3]}")
    root = ET.fromstring(get(url, timeout=180))
    ns = {"ms": "http://mapserver.gis.umn.edu/mapserver", "gml": "http://www.opengis.net/gml"}
    out = []
    for f in root.iter("{http://mapserver.gis.umn.edu/mapserver}mrds"):
        g = lambda t: (f.findtext("ms:" + t, default="", namespaces=ns) or "").strip()
        fips = g("fips_code")
        if not fips.startswith("f" + REG["fips"]):
            continue  # this region's state only
        coords = f.findtext(".//gml:coordinates", default="", namespaces=ns)
        if not coords:
            continue
        a, b = map(float, re.findall(r"-?\d+\.?\d*", coords)[:2])
        lat, lng = (a, b) if a > 0 else (b, a)
        codes = g("code_list").split()
        out.append({"id": "mrds:" + g("dep_id"), "type": "mine-or-occurrence", "name": g("site_name") or "Unnamed site",
                    "lat": lat, "lng": lng, "status": g("dev_stat"), "commodities": [COMMOD.get(c, c.lower()) for c in codes],
                    "url": g("url"), "source": "usgs-mrds"})
    return out

def pbdb():
    d = json.loads(get("https://paleobiodb.org/data1.2/colls/list.json?state=" + urllib.parse.quote(REG["state"]) + "&show=loc,strat,time&limit=all"))
    out = []
    for r in d["records"]:
        if "lat" not in r:
            continue
        out.append({"id": "pbdb:" + r["oid"].split(":")[1], "type": "fossil-locality", "name": r.get("nam"),
                    "lat": r["lat"], "lng": r["lng"], "formation": r.get("sfm"), "age": r.get("oei"),
                    "ma": [r.get("eag"), r.get("lag")], "n_taxa": r.get("noc"),
                    "url": "https://paleobiodb.org/classic/basicCollectionSearch?collection_no=" + r["oid"].split(":")[1],
                    "source": "pbdb"})
    return out

def grscicoll():
    out = []
    for kind in ("institution", "collection"):
        off = 0
        while True:
            d = json.loads(get(f"https://api.gbif.org/v1/grscicoll/{kind}?country=US&limit=500&offset={off}"))
            for r in d["results"]:
                a = r.get("address") or r.get("mailingAddress") or {}
                if (a.get("province") or "").strip().lower() not in (REG["state"].lower(),):
                    continue
                lat, lng = r.get("latitude"), r.get("longitude")
                out.append({"id": f"grsc:{r['key']}", "type": "collection-" + kind, "name": r.get("name"),
                            "code": r.get("code"), "lat": lat, "lng": lng, "city": a.get("city"),
                            "kinds": r.get("types") or r.get("contentTypes") or [],
                            "url": f"https://www.gbif.org/grscicoll/{kind}/{r['key']}", "source": "gbif-grscicoll"})
            off += 500
            if d.get("endOfRecords") or off >= d.get("count", 0):
                break
            time.sleep(0.5)
    return out

SPARQL = "https://query.wikidata.org/sparql"
def wd(q):
    """Wikidata's query service often answers 429, 502 or 504 under load: wait and try again."""
    body = urllib.parse.urlencode({"query": q}).encode()
    for attempt in range(4):
        try:
            return json.loads(get(SPARQL, accept="application/sparql-results+json", data=body))["results"]["bindings"]
        except Exception:
            if attempt == 3:
                raise
            time.sleep(20 * (attempt + 1))

def gardens():
    q = """SELECT DISTINCT ?item ?itemLabel ?clsLabel ?coord ?web WHERE {
      VALUES ?lbl { "botanical garden"@en "arboretum"@en "garden"@en "monastery"@en "herbarium"@en "nature center"@en
                    "nature reserve"@en "farm"@en "orchard"@en "historic house museum"@en "plantation"@en }
      SERVICE wikibase:box { ?item wdt:P625 ?coord .
        bd:serviceParam wikibase:cornerSouthWest "Point(%(w)s %(s)s)"^^geo:wktLiteral ;
                        wikibase:cornerNorthEast "Point(%(e)s %(n)s)"^^geo:wktLiteral . }
      ?item wdt:P31 ?cls . ?cls rdfs:label ?lbl .
      OPTIONAL { ?item wdt:P856 ?web }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""
    out = []
    for b in wd(q % BOX):
        lng, lat = map(float, re.findall(r"[-\d.]+", b["coord"]["value"])[:2])
        cls = b["clsLabel"]["value"]
        t = {"botanical garden": "garden-botanical", "arboretum": "garden-arboretum", "garden": "garden",
             "monastery": "monastery", "herbarium": "collection-herbarium", "nature center": "nature-center",
             "nature reserve": "reserve", "farm": "farm", "orchard": "orchard", "historic house museum": "historic-estate",
             "plantation": "historic-estate"}.get(cls, cls)
        out.append({"id": "wd:" + b["item"]["value"].rsplit("/", 1)[1], "type": t, "name": b["itemLabel"]["value"],
                    "lat": lat, "lng": lng, "url": b.get("web", {}).get("value") or b["item"]["value"], "source": "wd"})
    return out

def minerals():
    q = """SELECT DISTINCT ?m ?mLabel ?locLabel ?mindat WHERE {
      ?p rdfs:label "type locality (geology)"@en ; wikibase:directClaim ?tl .
      SERVICE wikibase:box { ?loc wdt:P625 ?lc .
        bd:serviceParam wikibase:cornerSouthWest "Point(%(w)s %(s)s)"^^geo:wktLiteral ;
                        wikibase:cornerNorthEast "Point(%(e)s %(n)s)"^^geo:wktLiteral . }
      ?m ?tl ?loc .
      OPTIONAL { ?mp rdfs:label "Mindat mineral ID"@en ; wikibase:directClaim ?md . ?m ?md ?mindat . }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }"""
    q = q % BOX
    return [{"name": b["mLabel"]["value"], "qid": b["m"]["value"].rsplit("/", 1)[1], "type_locality": b["locLabel"]["value"],
             "mindat": b.get("mindat", {}).get("value")} for b in wd(q)]

# Wikidata places by class, inside the region's bounding box. Only places public on Wikidata.
WD_CLASSES = {
    "spring": ["spring"], "cave": ["cave"], "battlefield": ["battle", "battlefield"],
    "archaeological-site": ["archaeological site"], "mound-earthwork": ["mound", "burial mound", "platform mound", "earthwork", "tumulus"],
    "shipwreck": ["shipwreck"], "meteorite": ["meteorite"], "ghost-town": ["ghost town", "abandoned village", "deserted settlement"],
    "superfund": ["Superfund site"], "cemetery": ["cemetery"], "mill-or-furnace-site": ["watermill", "gristmill", "blast furnace", "ironworks", "mill"],
    "quarry": ["quarry"], "public-land": ["state park", "state forest", "wildlife management area", "national wildlife refuge", "state natural area", "national recreation area"],
}
PREV_WD = []
def wdplaces():
    out = []
    for typ, labels in WD_CLASSES.items():
        vals = " ".join(f'"{l}"@en' for l in labels)
        q = """SELECT DISTINCT ?item ?itemLabel ?coord ?article WHERE {
          VALUES ?lbl { %s } ?cls rdfs:label ?lbl . ?item wdt:P31 ?cls .
          SERVICE wikibase:box { ?item wdt:P625 ?coord .
            bd:serviceParam wikibase:cornerSouthWest "Point(%s %s)"^^geo:wktLiteral ;
                            wikibase:cornerNorthEast "Point(%s %s)"^^geo:wktLiteral . }
          OPTIONAL { ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }
          SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""" % (vals, BBOX[0], BBOX[1], BBOX[2], BBOX[3])
        try:
            rows = wd(q)
        except Exception as e:  # keep what the last run found for this class rather than losing it
            kept = [r for r in PREV_WD if r.get("type") == typ]
            out.extend(kept)
            print("  ", typ, "failed", e, "- kept", len(kept), "from the last run"); continue
        for b in rows:
            lng, lat = map(float, re.findall(r"[-\d.]+", b["coord"]["value"])[:2])
            out.append({"id": "wd:" + b["item"]["value"].rsplit("/", 1)[1], "type": typ, "name": b["itemLabel"]["value"],
                        "lat": lat, "lng": lng, "url": b.get("article", {}).get("value") or b["item"]["value"], "source": "wd"})
        print("  ", typ, len(rows))
        time.sleep(1)
    # National Register of Historic Places listings (Wikidata property P649)
    q = """SELECT DISTINCT ?item ?itemLabel ?coord ?nrhp WHERE {
      ?item wdt:P649 ?nrhp .
      SERVICE wikibase:box { ?item wdt:P625 ?coord .
        bd:serviceParam wikibase:cornerSouthWest "Point(%s %s)"^^geo:wktLiteral ;
                        wikibase:cornerNorthEast "Point(%s %s)"^^geo:wktLiteral . }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""" % (BBOX[0], BBOX[1], BBOX[2], BBOX[3])
    try:
        rows = wd(q)
        for b in rows:
            lng, lat = map(float, re.findall(r"[-\d.]+", b["coord"]["value"])[:2])
            out.append({"id": "wd:" + b["item"]["value"].rsplit("/", 1)[1], "type": "historic-place", "name": b["itemLabel"]["value"],
                        "lat": lat, "lng": lng, "nrhp": b["nrhp"]["value"], "url": b["item"]["value"], "source": "wd"})
        print("   historic-place", len(rows))
    except Exception as e:
        kept = [r for r in PREV_WD if r.get("type") == "historic-place"]
        out.extend(kept)
        print("   historic-place failed", e, "- kept", len(kept), "from the last run")
    return out

if __name__ == "__main__":
    res = {}
    import os
    prev = json.load(open(sys.argv[1], encoding="utf-8")) if os.path.exists(sys.argv[1]) else {}
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    res = prev
    PREV_WD = list(prev.get("wdplaces", []))
    for name, fn in [("mrds", mrds), ("pbdb", pbdb), ("grscicoll", grscicoll), ("gardens", gardens), ("minerals", minerals), ("wdplaces", wdplaces)]:
        if only and name not in only:
            continue
        try:
            res[name] = fn()
            print(name, len(res[name]))
        except Exception as e:
            print(name, "FAILED", e)
            res.setdefault(name, [])
        time.sleep(1)
    json.dump(res, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
