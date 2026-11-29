"""Parse saved web pages (from fetch_pages.py, a browser's "Save page", or the SingleFile
extension) into facts Ethno can use. Only facts and links are kept, never page text.

Usage: python3 import_saved_pages.py IN_FOLDER ENTRIES.json OUT.json
Parsers:
  mindat locality page  -> place with coordinates and its mineral list
  mindat mineral page   -> mineral name and Mindat ID
  naeb.brit.org use     -> plant, people, use category and subcategory
  any other page        -> title, address and every Ethno species it names
"""
import html as H, json, os, re, sys

def text_of(raw):
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    return H.unescape(re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", raw)))

def source_url(raw):
    for rx in (r"saved-from: (\S+)", r"saved from url=\(\d+\)(\S+)", r"url: (https?://\S+)",
               r'<link rel="canonical" href="([^"]+)"', r'<meta property="og:url" content="([^"]+)"'):
        m = re.search(rx, raw[:20000])
        if m:
            return m.group(1).strip(" -")
    return None

def dms(t):
    m = re.search(r"Latitude & Longitude \(decimal\):\s*(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)", t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"(\d+)°\s*(\d+)'\s*([\d.]+)''\s*(North|South)\s*,\s*(\d+)°\s*(\d+)'\s*([\d.]+)''\s*(East|West)", t)
    if m:
        lat = int(m[1]) + int(m[2]) / 60 + float(m[3]) / 3600
        lng = int(m[5]) + int(m[6]) / 60 + float(m[7]) / 3600
        return (lat if m[4] == "North" else -lat), (-lng if m[8] == "West" else lng)
    return None

def main(folder, entries_path, out):
    names = {e["n"]: e["id"] for e in json.load(open(entries_path, encoding="utf-8")) if isinstance(e["id"], int)}
    binom = re.compile(r"\b([A-Z][a-z]+ [a-z][a-z-]+)\b")
    res = {"places": [], "minerals": [], "uses": [], "mentions": []}
    files = [os.path.join(dp, f) for dp, _, fs in os.walk(folder) for f in fs if f.lower().endswith((".html", ".htm"))]
    for path in files:
        raw = open(path, encoding="utf-8", errors="replace").read()
        url = source_url(raw) or ""
        t = text_of(raw)
        title = H.unescape((re.search(r"(?is)<title>(.*?)</title>", raw) or [None, ""])[1]).strip()
        if "mindat.org/loc-" in url or re.search(r"mindat\.org/loc-\d+", raw[:3000]):
            mins = sorted({(int(i), H.unescape(n).strip()) for i, n in re.findall(r'href="[^"]*/min-(\d+)\.html"[^>]*>([^<]{2,60})</a>', raw)})
            ll = dms(t)
            res["places"].append({"id": "mindat-loc:" + (re.search(r"loc-(\d+)", url or raw) or ["", "?"])[1], "type": "mineral-locality",
                                  "name": re.sub(r"\s*-\s*Mindat.*$", "", title), "lat": ll[0] if ll else None, "lng": ll[1] if ll else None,
                                  "minerals": [n for _, n in mins], "mindat_ids": [i for i, _ in mins], "url": url, "source": "mindat-saved"})
        elif "mindat.org/min-" in url:
            res["minerals"].append({"name": re.sub(r"\s*:.*$", "", title), "mindat": (re.search(r"min-(\d+)", url) or ["", None])[1], "url": url})
        elif "naeb.brit.org" in url:
            def field(label):
                m = re.search(label + r"\s*:?\s*([^|]{2,80}?)\s{2,}", t)
                return m.group(1).strip() if m else None
            sp = next((n for n in binom.findall(t) if n in names), None)
            res["uses"].append({"species": sp, "people": field("Native American Group|Tribe"), "category": field("Use category|Category"),
                                "subcategory": field("Use sub-category|Subcategory"), "url": url})
        else:
            found = sorted({n for n in binom.findall(t) if n in names})
            if found:
                res["mentions"].append({"title": title or os.path.basename(path), "url": url, "species": found})
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(files)} files: {len(res['places'])} Mindat localities, {len(res['minerals'])} Mindat minerals, "
          f"{len(res['uses'])} NAEB uses, {len(res['mentions'])} other pages naming Ethno species")

if __name__ == "__main__":
    main(*sys.argv[1:4])
