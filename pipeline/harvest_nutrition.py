"""Nutrients per 100 g for species that USDA has analysed.

Source: USDA National Nutrient Database for Standard Reference, Release 28 (SR28, 2016),
the same data published as "SR Legacy" in FoodData Central. Public domain.
SR28 gives a scientific name for most plant and animal foods, so matches are by binomial,
not by common name. It includes a food group for American Indian and Alaska Native foods
and many game meats.

Usage: python3 harvest_nutrition.py   (reads data/usda/sr28.zip; downloads it if missing)
Writes data/nutrition.json: {binomial: [[fdc_id, description, {nutrient: value}], ...]}
"""
import csv, io, json, os, re, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
U = os.path.join(ROOT, "data", "usda")
URL = "https://www.ars.usda.gov/ARSUserFiles/80400525/Data/SR/SR28/dnload/sr28asc.zip"
# SR nutrient number -> short key
NUTR = {"208": "kcal", "255": "water", "203": "protein", "204": "fat", "205": "carb", "291": "fiber",
        "269": "sugar", "301": "Ca", "303": "Fe", "304": "Mg", "305": "P", "306": "K", "309": "Zn",
        "401": "vitC", "320": "vitA", "418": "B12", "435": "folate", "606": "satfat"}

def rows(z, name):
    for line in io.TextIOWrapper(z.open(name), encoding="latin-1"):
        yield [f.strip("~") for f in line.rstrip("\r\n").split("^")]

# Foods with no scientific name in SR28, matched by hand from the description.
CURATED = {"35179": "Prunus virginiana", "35204": "Prunus virginiana", "35196": "Chenopodium album",
           "35200": "Pediomelum esculentum", "35198": "genus:Opuntia", "35192": "genus:Agave",
           "35173": "Cervus canadensis", "35177": "Cervus canadensis", "35174": "Bison bison",
           "35025": "Rangifer tarandus", "35162": "Rangifer tarandus", "93600": "Chelonia mydas",
           "35153": "Oncorhynchus tshawytscha", "35150": "Oncorhynchus kisutch", "35151": "Oncorhynchus nerka",
           "35152": "Oncorhynchus keta", "15274": "Salvelinus fontinalis"}

def genus(sci):
    m = re.match(r"([A-Z][a-z]+)\s+(spp|sp)\.?", (sci or "").strip())
    return f"genus:{m.group(1)}" if m else None

def binomial(sci):
    sci = re.sub(r"\(.*?\)", "", sci).strip()
    m = re.match(r"([A-Z][a-z]+)\s+(x\s+)?([a-z][a-z-]+)", sci)
    if not m or m.group(3) in ("spp", "sp", "species"):
        return None
    return f"{m.group(1)} {m.group(3)}"

def main():
    os.makedirs(U, exist_ok=True)
    zp = os.path.join(U, "sr28.zip")
    if not os.path.exists(zp):
        urllib.request.urlretrieve(URL, zp)
    z = zipfile.ZipFile(zp)
    fdc = {}
    p = os.path.join(U, "sr_legacy_food.csv")
    if os.path.exists(p):
        fdc = {r["NDB_number"]: r["fdc_id"] for r in csv.DictReader(open(p, encoding="utf-8"))}
    foods = {}
    for r in rows(z, "FOOD_DES.txt"):
        ndb, grp, desc, sci = r[0], r[1], r[2], r[9]
        b = CURATED.get(ndb) or (binomial(sci) if sci else None) or genus(sci)
        if b:
            foods[ndb] = (b, desc, grp)
    vals = {}
    for r in rows(z, "NUT_DATA.txt"):
        if r[0] in foods and r[1] in NUTR and r[2]:
            vals.setdefault(r[0], {})[NUTR[r[1]]] = float(r[2])
    out = {}
    for ndb, (b, desc, grp) in foods.items():
        out.setdefault(b, []).append([fdc.get(ndb.lstrip("0"), fdc.get(ndb, "")), desc, vals.get(ndb, {}), ndb])
    def rank(f):
        d = f[1].lower()
        return (0 if "raw" in d else 1, 0 if not re.search(r"canned|frozen|cooked|boiled|roasted|dried|juice|baby|with salt", d) else 1, len(d))
    for b in out:
        out[b] = sorted(out[b], key=rank)[:4]
    json.dump(out, open(os.path.join(ROOT, "data", "nutrition.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print(len(foods), "foods with a scientific name;", len(out), "species")

if __name__ == "__main__":
    main()
