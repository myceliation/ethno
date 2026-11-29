"""Chemistry for each species from the LOTUS natural-products dataset.

LOTUS links chemical structures to the organisms they were found in, with the peer-reviewed
paper behind each record and a chemical classification (NPClassifier pathway, superclass,
class). Source: Zenodo record 19360665 (frozen dataset union Wikidata, 2026-04-13), CC0.

Usage: python3 harvest_lotus.py
Writes data/lotus.json: per scientific name, compound counts by class, notable named
compounds and reference DOIs; plus an index of named compounds and classes.
Only organisms found in any built region (docs/data/*/entries.json) are kept.
"""
import csv, glob, gzip, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "lotus")
FILES = {"meta": "260413_frozen_metadata.csv.gz", "pairs": "260413_frozen.csv.gz"}
URL = "https://zenodo.org/records/19360665/files/{}?download=1"
csv.field_size_limit(10**8)

def path(key):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, FILES[key])
    if not os.path.exists(p):
        print("downloading", FILES[key], flush=True)
        urllib.request.urlretrieve(URL.format(FILES[key]), p)
    return p

def nice(name, maxlen=32):
    """A compound name people would recognise: short, no IUPAC brackets or stereo locants,
    and not a placeholder such as "CID 123" or "Npc4567"."""
    return (bool(name) and len(name) <= maxlen and not re.match(r"(CID \d|Npc\d|\d|s?chembl|zinc\d|mfcd|akos|nsc[- ]?\d|dtxsid|unii|bdbm|hy-)", name, re.I)
            and not re.search(r"[\[\]{}]|\d,\d|\([RSEZ]\)|-\d+-yl|-\d", name))

UA = {"User-Agent": "EthnoHarvester/0.2 (https://myceliation.github.io/ethno)", "Accept": "application/sparql-results+json"}

def wd_labels(qids):
    """English Wikidata labels for compound items. LOTUS's own names are often systematic
    (IUPAC) names; Wikidata labels give the names people use, such as psilocybin."""
    cp = os.path.join(CACHE, "labels.json")
    lab = json.load(open(cp, encoding="utf-8")) if os.path.exists(cp) else {}
    todo = [q for q in qids if q not in lab]
    print(len(todo), "compound labels to fetch from Wikidata", flush=True)
    # The Wikidata action API (wbgetentities, 50 items a call) is not under the query
    # service's rate limits, and labels are all we need.
    api = "https://www.wikidata.org/w/api.php?action=wbgetentities&props=labels&languages=en&format=json&ids="
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        ents = {}
        for attempt in range(4):
            try:
                req = urllib.request.Request(api + "|".join(chunk), headers={"User-Agent": UA["User-Agent"]})
                ents = json.load(urllib.request.urlopen(req, timeout=60)).get("entities", {})
                break
            except Exception as e:
                print("retry", e, flush=True); time.sleep(5 * (attempt + 1))
        for x in chunk:
            lab[x] = ents.get(x, {}).get("labels", {}).get("en", {}).get("value", lab.get(x, ""))
        if i % 5000 == 0:
            print(i, "of", len(todo), flush=True)
            json.dump(lab, open(cp, "w", encoding="utf-8"))
        time.sleep(0.25)
    json.dump(lab, open(cp, "w", encoding="utf-8"))
    return lab

def pubchem_titles(keys):
    """PubChem's common name ("Title") for each InChIKey; when several records share a
    key, the shortest name a person would recognise wins. Cached in data/lotus/pubchem.json."""
    cp = os.path.join(CACHE, "pubchem.json")
    out = json.load(open(cp, encoding="utf-8")) if os.path.exists(cp) else {}
    todo = [k for k in keys if k not in out]
    print(len(todo), "compound names to fetch from PubChem", flush=True)
    url = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/inchikey/property/Title,InChIKey/JSON"
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        props = []
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, data=("inchikey=" + ",".join(chunk)).encode(), headers={"User-Agent": UA["User-Agent"]})
                props = json.load(urllib.request.urlopen(req, timeout=90))["PropertyTable"]["Properties"]
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                print("retry", e, flush=True); time.sleep(5 * (attempt + 1))
            except Exception as e:
                print("retry", e, flush=True); time.sleep(5 * (attempt + 1))
        for k in chunk:
            out.setdefault(k, "")
        for pr in props:
            t, k = pr.get("Title", ""), pr.get("InChIKey")
            if k and t and (not out.get(k) or (nice(t, 40) and (not nice(out[k], 40) or len(t) < len(out[k])))):
                out[k] = t
        if i % 5000 == 0:
            print(i, "of", len(todo), flush=True); json.dump(out, open(cp, "w", encoding="utf-8"))
        time.sleep(0.3)
    json.dump(out, open(cp, "w", encoding="utf-8"))
    return out

def main():
    names = set()
    for f in glob.glob(os.path.join(ROOT, "docs", "data", "*", "entries.json")):
        names |= {e["n"] for e in json.load(open(f, encoding="utf-8")) if isinstance(e["id"], int)}
    print(len(names), "species names to look for", flush=True)
    refs = defaultdict(set)
    with gzip.open(path("pairs"), "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["organism_name"] in names and r.get("reference_doi"):
                refs[r["organism_name"]].add(r["reference_doi"])
    per = defaultdict(lambda: {"inchi": set(), "pw": Counter(), "sc": Counter(), "cl": Counter(), "named": Counter()})
    cindex = defaultdict(set)
    seen = set()
    with gzip.open(path("meta"), "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            org = r["organism_name"]
            if org not in names:
                continue
            key = (org, r["structure_inchikey"])
            if key in seen:
                continue
            seen.add(key)
            p = per[org]
            p["inchi"].add(r["structure_inchikey"])
            for f, k in (("structure_taxonomy_npclassifier_01pathway", "pw"), ("structure_taxonomy_npclassifier_02superclass", "sc"),
                         ("structure_taxonomy_npclassifier_03class", "cl")):
                for v in re.split(r"[|$]", r.get(f) or ""):
                    if v and v != "NA":
                        p[k][v.strip()] += 1
            p.setdefault("q", set()).add(r["structure_wikidata"].rsplit("/", 1)[-1])
            p.setdefault("ik", {})[r["structure_wikidata"].rsplit("/", 1)[-1]] = r["structure_inchikey"]
            p.setdefault("trad", {})[r["structure_wikidata"].rsplit("/", 1)[-1]] = (r.get("structure_nameTraditional") or "").strip()
    lab = {}
    lp = os.path.join(CACHE, "labels.json")      # Wikidata labels fetched on earlier runs
    if os.path.exists(lp):
        lab = {k: v for k, v in json.load(open(lp, encoding="utf-8")).items() if v}
    pc = pubchem_titles(sorted({k for p in per.values() for k in p.get("ik", {}).values()}))
    # How many organisms (worldwide in LOTUS terms, here: in our list) each compound is in;
    # rarer compounds are more characteristic, so they are listed first.
    freq = Counter(q for p in per.values() for q in p.get("q", ()))
    for org, p in per.items():
        for q in p.get("q", ()):
            nm = lab.get(q) or pc.get(p["ik"].get(q, ""), "") or p["trad"].get(q, "")
            if not nice(nm, 40) and nice(p["trad"].get(q, ""), 40):
                nm = p["trad"][q]
            if nice(nm, 40):
                p["named"][nm] = -freq[q]
            if nice(nm, 60):
                cindex[nm.lower()].add(org)
    out = {}
    for org, p in per.items():
        out[org] = {"n": len(p["inchi"]), "pw": dict(p["pw"].most_common()), "sc": dict(p["sc"].most_common(12)),
                    "cl": dict(p["cl"].most_common(20)), "named": [n for n, _ in p["named"].most_common(60)],
                    "refs": sorted(refs.get(org, []))[:40], "nrefs": len(refs.get(org, []))}
    comp = {c: sorted(orgs) for c, orgs in cindex.items()}
    json.dump({"organisms": out, "compounds": comp}, open(os.path.join(ROOT, "data", "lotus.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(len(out), "organisms with chemistry;", len(comp), "named compounds")

if __name__ == "__main__":
    main()
