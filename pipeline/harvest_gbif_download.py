"""Ask GBIF for a bulk occurrence download for the chosen region, wait for it, and save it.

GBIF builds the file on its servers (minutes to hours) and gives it a DOI to cite.
Reading the GBIF API needs no key; bulk downloads need a free GBIF account, so set
GBIF_USER, GBIF_PASSWORD and GBIF_EMAIL (the workbench Keys tab does this).

Usage: ETHNO_REGION=us-nj python3 harvest_gbif_download.py [KINGDOM ...]
Writes data/regions/<id>/gbif_download.json (status, DOI, link) and the zip beside it.
Default kingdoms: Plantae Fungi Animalia (taxon keys 6, 5, 1).
"""
import base64, json, os, sys, time, urllib.request
import region as _region

KINGDOM = {"Animalia": "1", "Fungi": "5", "Plantae": "6", "Chromista": "4", "Protozoa": "7", "Bacteria": "3"}
API = "https://api.gbif.org/v1/occurrence/download"

def call(url, data=None, auth=None):
    h = {"User-Agent": "EthnoHarvester/0.2 (https://myceliation.github.io/ethno)", "Content-Type": "application/json"}
    if auth:
        h["Authorization"] = "Basic " + base64.b64encode(auth.encode()).decode()
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=h)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

def main(kingdoms):
    user, pw, mail = (os.environ.get(k, "") for k in ("GBIF_USER", "GBIF_PASSWORD", "GBIF_EMAIL"))
    if not (user and pw):
        sys.exit("Set GBIF_USER and GBIF_PASSWORD first (free account at gbif.org).")
    reg = _region.get()
    w, s, e, n = reg["bbox"]
    out = os.path.join(reg["dir"], "gbif_download.json")
    st = json.load(open(out)) if os.path.exists(out) else {}
    if not st.get("key"):
        pred = {"type": "and", "predicates": [
            {"type": "within", "geometry": f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"},
            {"type": "in", "key": "TAXON_KEY", "values": [KINGDOM[k] for k in kingdoms]},
            {"type": "equals", "key": "HAS_COORDINATE", "value": "true"},
            {"type": "equals", "key": "HAS_GEOSPATIAL_ISSUE", "value": "false"}]}
        if reg.get("state"):
            pred["predicates"].append({"type": "equals", "key": "STATE_PROVINCE", "value": reg["state"]})
        body = {"creator": user, "notificationAddresses": [mail] if mail else [], "sendNotification": bool(mail),
                "format": "SIMPLE_CSV", "predicate": pred}
        st = {"key": call(API + "/request", body, f"{user}:{pw}").decode().strip(), "requested": time.strftime("%Y-%m-%d")}
        json.dump(st, open(out, "w"), indent=1)
        print("requested download", st["key"])
    while True:
        meta = json.loads(call(f"{API}/{st['key']}"))
        st.update(status=meta["status"], doi=meta.get("doi"), link=meta.get("downloadLink"), records=meta.get("totalRecords"))
        json.dump(st, open(out, "w"), indent=1)
        print(meta["status"], meta.get("totalRecords") or "", flush=True)
        if meta["status"] in ("SUCCEEDED", "FAILED", "KILLED", "CANCELLED"):
            break
        time.sleep(60)
    if st["status"] == "SUCCEEDED":
        z = os.path.join(reg["dir"], f"gbif_{st['key']}.zip")
        urllib.request.urlretrieve(st["link"], z)
        print("saved", z, "cite as https://doi.org/" + (st["doi"] or ""))

if __name__ == "__main__":
    main(sys.argv[1:] or ["Plantae", "Fungi", "Animalia"])
