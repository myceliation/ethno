"""Indigenous territories, languages and treaties that cover the region, from Native Land
Digital (native-land.ca). Samples a grid of points across the region's bounding box.

Usage: NATIVE_LAND_KEY=... ETHNO_REGION=us-nj python3 harvest_nativeland.py [STEP_DEGREES]
Writes data/regions/<id>/nativeland.json: names, links and the share of sample points each
covers. Only names and links are kept, not the map shapes. Native Land Digital says its
map is not an authoritative or legal source; the site repeats that wherever it shows these.
"""
import json, os, sys, time, urllib.parse, urllib.request
import region as _region

KEY = os.environ.get("NATIVE_LAND_KEY", "")

def main(step=0.25):
    if not KEY:
        sys.exit("Set NATIVE_LAND_KEY first.")
    reg = _region.get()
    w, s, e, n = reg["bbox"]
    step = float(step)
    found, pts = {}, 0
    lat = s + step / 2
    while lat < n:
        lng = w + step / 2
        while lng < e:
            url = "https://native-land.ca/api/index.php?" + urllib.parse.urlencode(
                {"maps": "territories,languages,treaties", "position": f"{lat:.3f},{lng:.3f}", "key": KEY})
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "EthnoHarvester/0.2"}), timeout=60) as r:
                    feats = json.load(r)
            except Exception as ex:
                print("skip", lat, lng, ex); feats = []
            if feats:
                pts += 1
            for f in feats:
                p = f.get("properties", {})
                link = p.get("description") or ""
                kind = "language" if "/languages/" in link else "treaty" if "/treaties/" in link else "territory"
                k = (kind, p.get("Name"))
                found.setdefault(k, {"kind": kind, "name": p.get("Name"), "url": link, "points": 0})["points"] += 1
            lng += step
            time.sleep(0.4)
        lat += step
    out = sorted(found.values(), key=lambda x: (x["kind"], -x["points"]))
    for x in out:
        x["share"] = round(x.pop("points") / max(pts, 1), 2)
    json.dump({"retrieved": time.strftime("%Y-%m-%d"), "step": step, "items": out},
              open(os.path.join(reg["dir"], "nativeland.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(out), "territories, languages and treaties")

if __name__ == "__main__":
    main(*sys.argv[1:])
