"""Museum, library and archive records for each made-object form, from the Digital Public
Library of America (DPLA). DPLA gathers records from U.S. institutions; its metadata is CC0.

Usage: DPLA_KEY=... python3 harvest_objects_dpla.py FORMS.json OUT.json [ROWS_PER_FORM]
Free key: https://pro.dp.la/developers/policies#get-a-key (it arrives by email).
Only catalog facts are kept: title, holding institution, date, place and record link.
The key is read from the environment and is never written to the output.
"""
import json, os, sys, time, urllib.parse, urllib.request

KEY = os.environ.get("DPLA_KEY", "")
UA = {"User-Agent": "EthnoHarvester/0.2 (https://myceliation.github.io/ethno)"}

def first(x):
    return (x[0] if x else None) if isinstance(x, list) else x

def main(forms_path, out, rows=30):
    if not KEY:
        sys.exit("Set DPLA_KEY first.")
    forms = json.load(open(forms_path, encoding="utf-8"))
    res = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
    for f in forms:
        if f["id"] in res:
            continue
        term = f["label"].split(" or ")[0].split(" (")[0].lower()
        q = {"sourceResource.title": f'"{term}"', "sourceResource.type": "physical object", "page_size": rows, "api_key": KEY}
        url = "https://api.dp.la/v2/items?" + urllib.parse.urlencode(q)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                d = json.load(r)
        except Exception as e:
            print(f["id"], "error", e); time.sleep(5); continue
        objs = []
        for doc in d.get("docs", []):
            sr = doc.get("sourceResource", {})
            sp = sr.get("spatial") or []
            objs.append({"title": first(sr.get("title")), "holder": (doc.get("dataProvider") or {}).get("name") if isinstance(doc.get("dataProvider"), dict) else first(doc.get("dataProvider")),
                         "date": (first(sr.get("date")) or {}).get("displayDate") if isinstance(first(sr.get("date")), dict) else None,
                         "place": first(sp).get("name") if sp and isinstance(first(sp), dict) else None,
                         "url": doc.get("isShownAt")})
        res[f["id"]] = {"total": d.get("count", 0), "objects": objs}
        json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False)
        print(f["id"], d.get("count", 0), "records", flush=True)
        time.sleep(0.5)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], *(int(a) for a in sys.argv[3:]))
