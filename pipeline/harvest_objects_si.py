"""Harvest museum objects from the Smithsonian Open Access API as evidence for forms:
who made each kind of object, where and when, and from what.

Usage: SI_KEY=... python3 harvest_objects_si.py FORMS.json OUT.json [ROWS_PER_FORM]
Get a free key at api.data.gov (it works for all Smithsonian APIs). DEMO_KEY works
for a few test requests per hour.
Only catalog facts are kept: object type, culture, place, date and record link.
"""
import json, os, sys, urllib.parse
from polite import fetch_json, Refused

KEY = os.environ.get("SI_KEY", "")

def first(x):
    return x[0] if isinstance(x, list) and x else x

def main(forms_path, out, rows=50):
    if not KEY:
        sys.exit("Set SI_KEY first (free at api.data.gov).")
    forms = json.load(open(forms_path))
    res = json.load(open(out)) if os.path.exists(out) else {}
    for f in forms:
        if f["id"] in res:
            continue
        q = f'"{f["label"].split(" or ")[0].split(" (")[0].lower()}" AND unit_code:NMNHANTHRO'
        url = "https://api.si.edu/openaccess/api/v1.0/search?" + urllib.parse.urlencode({"q": q, "rows": rows, "api_key": KEY})
        try:
            d = fetch_json(url)
        except Refused as e:
            sys.exit(f"REFUSED: {e}")
        except Exception as e:
            print(f["id"], "error", e); break   # usually the hourly limit; run again later
        objs = []
        for r in d.get("response", {}).get("rows", []):
            c = r.get("content", {}); ix = c.get("indexedStructured", {})
            notes = " ".join(n.get("content", "") for n in c.get("freetext", {}).get("notes", []))
            objs.append({"title": r.get("title"), "culture": first(ix.get("culture")), "date": first(ix.get("date")),
                         "place": ", ".join((ix.get("place") or [])[:3]), "materials_note": notes[:200],
                         "url": c.get("descriptiveNonRepeating", {}).get("record_link")})
        res[f["id"]] = {"total": d.get("response", {}).get("rowCount", 0), "objects": objs}
        json.dump(res, open(out, "w"), ensure_ascii=False)
        print(f["id"], res[f["id"]]["total"], "objects")
    print(len(res), "forms done")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 50)
