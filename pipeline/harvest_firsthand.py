"""Quotes about each species from public-domain first-hand and early ethnographic works.

Usage: python3 harvest_firsthand.py OUT.json
Downloads the full text of each work from the Internet Archive, finds sentences naming a
species that Ethno knows (by scientific name, or by a distinctive common name), and keeps up
to three short quotes per species per work, preferring sentences about use. All works listed
here were published before 1931 and are in the public domain in the United States.
"""
import glob, json, os, re, sys, urllib.parse
from polite import fetch, fetch_json

WORKS = [
    ("kalm1770-1", "travelsintonorth01kalm_1", "Kalm, Travels into North America, vol. 1 (1770)"),
    ("kalm1770-2", "travelsintonorth02kalmrich", "Kalm, Travels into North America, vol. 2 (1770)"),
    ("kalm1770-3", "McGillLibrary-rbsc_lc_kalms-travels_lande00482-v3-17251", "Kalm, Travels into North America, vol. 3 (1771)"),
    ("heckewelder1876", "historymannersa00heckgoog", "Heckewelder, History, Manners, and Customs of the Indian Nations (1876 ed.)"),
    ("zeisberger1910", "zeisbergerhistnaind00zeisrich", "Zeisberger, History of the Northern American Indians (written 1779-80; 1910)"),
    ("densmore1928", "usesofplantsbych00dens", "Densmore, Uses of Plants by the Chippewa Indians (1928)"),
    ("mason1894", "northamericanbo00masogoog", "Mason, North American Bows, Arrows, and Quivers (1894)"),
    ("rau1884", "prehistoricfishi00raucrich", "Rau, Prehistoric Fishing in Europe and North America (1884)"),
    ("mason1891", "aboriginalskindr00maso", "Mason, Aboriginal Skin-Dressing (1891)"),
]
USE = re.compile(r"\b(eat|eaten|food|boil|roast|bread|flour|meal|drink|tea|medicine|cure|remedy|wound|dye|colou?r|bark|wood|root|make|made|use[sd]?|Indians?|savages?|bows?|arrows?|baskets?|ropes?|thread|mats?|sugar|syrup|oil|poison)\b", re.I)
STOP = {"common", "eastern", "american", "northern", "southern", "western", "spring", "summer", "winter", "little", "yellow", "purple",
        "monarch", "cardinal", "viceroy", "admiral", "emperor", "queen", "sulphur", "skipper", "angel", "comma", "question",
        "hermit", "judge", "pilot", "sailor", "soldier", "mason", "general", "captain", "major", "bishop", "friar", "nun",
        "mourning", "virgin", "widow", "orange", "silver", "golden", "copper", "satyr", "nymph", "duke", "baron", "prince"}

def text_of(ident, cache):
    p = os.path.join(cache, ident + ".txt")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read()
    meta = fetch_json(f"https://archive.org/metadata/{ident}")
    name = next((f["name"] for f in meta.get("files", []) if f["name"].endswith("_djvu.txt")), None)
    if not name:
        return ""
    t = fetch(f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}", timeout=180).decode("utf-8", "replace")
    open(p, "w", encoding="utf-8").write(t)
    return t

def main(out):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cache = os.path.join(root, "data", "texts"); os.makedirs(cache, exist_ok=True)
    names = {}
    for f in glob.glob(os.path.join(root, "docs", "data", "*", "entries.json")):
        for e in json.load(open(f, encoding="utf-8")):
            if isinstance(e["id"], int) and e.get("t"):
                names[e["n"]] = e.get("c")
    commons = {}
    for sci, c in names.items():
        if c:
            commons.setdefault(c.lower(), []).append(sci)
    pats = [(re.compile(r"\b" + re.escape(s) + r"\b"), s, False) for s in names]
    for c, scis in commons.items():
        words = c.split()
        if len(scis) == 1 and (len(words) >= 2 or (len(c) >= 6 and c not in STOP)):
            pats.append((re.compile(r"\b" + re.escape(c).replace(r"\ ", r"[\s-]+") + r"s?\b", re.I), scis[0], True))
    res = {}
    for wid, ident, label in WORKS:
        t = text_of(ident, cache)
        if not t:
            print(wid, "no text"); continue
        t = re.sub(r"-\n(\w)", r"\1", t); t = re.sub(r"\s+", " ", t)
        sents = re.split(r"(?<=[.;!?])\s+(?=[A-Z])", t)
        hits = {}
        for s in sents:
            if len(s) < 40 or len(s) > 600:
                continue
            # Skip index entries, tables and scanning debris.
            if "_" in s or "---" in s or "~" in s or len(re.findall(r"\d+", s)) > 4 or sum(ch.isupper() for ch in s) > len(s) * 0.25:
                continue
            if re.search(r",\s*\d{1,3}\.?\s*$", s) or not USE.search(s):
                continue
            for rx, sci, by_common in pats:
                if rx.search(s):
                    genus = sci.split()[0]
                    # A common-name match is dropped when the sentence names a different species of the
                    # same genus (old authors sometimes used today's common names for other species).
                    if by_common and re.search(r"\b" + genus + r"\s+(?!" + re.escape(sci.split()[1]) + r"\b)[a-z]{3,}", s):
                        continue
                    if by_common and len(sci.split()) and " " not in rx.pattern and not USE.search(s):
                        continue
                    hits.setdefault(sci, []).append(s.strip())
        n = 0
        for sci, ss in hits.items():
            ss.sort(key=lambda s: (-len(USE.findall(s)), len(s)))
            for s in ss[:3]:
                q = s if len(s) <= 320 else s[:317].rsplit(" ", 1)[0] + "…"
                key = " ".join(re.findall(r"[A-Za-z]{4,}", q)[:6])
                res.setdefault(sci, []).append({"work": wid, "label": label, "quote": q,
                    "url": f"https://archive.org/details/{ident}?q=" + urllib.parse.quote('"' + key + '"')})
                n += 1
        print(f"{wid}: {len(hits)} species, {n} quotes", flush=True)
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(len(res), "species with first-hand quotes")

if __name__ == "__main__":
    main(sys.argv[1])
